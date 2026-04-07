"""
AI Agent — отправляет сетап в Hydra AI (claude-sonnet-4.6) на подтверждение.
Агент решает: CONFIRM или REJECT, объясняет почему.
"""
import httpx
import json
import logging
from dataclasses import dataclass
from typing import Optional
from app.config import settings
from app.strategy.signals import SetupResult
from app.strategy.market_regime import RegimeResult

log = logging.getLogger(__name__)


@dataclass
class AgentDecision:
    action: str             # CONFIRM | REJECT | SKIP
    reasoning: str          # объяснение агента
    confidence: float       # скорректированная уверенность
    modified_sl: Optional[float] = None    # агент может скорректировать уровни
    modified_tp: Optional[float] = None


SYSTEM_PROMPT = """Ты — профессиональный трейдер-алгоритмист. Ты получаешь предложенный торговый сетап
от алгоритмической системы и должен принять окончательное решение: открывать сделку или нет.

Твои задачи:
1. Оценить качество сетапа критически
2. Проверить соответствие риск-менеджменту (R:R >= 1.5, размер позиции корректный)
3. Учесть текущий контекст рынка
4. Проверить, не противоречит ли сделка дневным лимитам

Ответь СТРОГО в JSON формате:
{
  "action": "CONFIRM" или "REJECT",
  "reasoning": "краткое объяснение на русском (2-3 предложения)",
  "confidence": 0.0-1.0,
  "modified_sl": null или скорректированный SL,
  "modified_tp": null или скорректированный TP
}

Критерии REJECT:
- R:R < 1.3
- Уверенность алгоритма < 0.4
- Противоречие режиму рынка
- Дневная цель уже достигнута (>= 15%)
- Открыто максимальное количество позиций

Будь честен и конкретен. Не открывай сомнительные сделки."""


def _build_prompt(
    setup: SetupResult,
    regime: RegimeResult,
    daily_pnl_pct: float,
    open_positions_count: int,
    balance_usdt: float,
) -> str:
    return f"""Предложенный сетап:
Символ: {setup.symbol}
Направление: {setup.side.value.upper()}
Стратегия: {setup.strategy}
Режим рынка: {regime.regime.value} (уверенность: {regime.confidence:.0%})
Описание режима: {regime.description}

Параметры входа:
  Entry:  {setup.entry_price}
  SL:     {setup.sl_price}
  TP:     {setup.tp_price}
  R:R:    {setup.rr_ratio}
  Уверенность алгоритма: {setup.confidence:.0%}

Обоснование алгоритма:
{setup.reasoning}

Текущий контекст:
  Баланс: ${balance_usdt:.2f} USDT
  Дневной P&L: {daily_pnl_pct:+.1%}
  Открытых позиций: {open_positions_count}
  ATR: {regime.atr:.4f} ({regime.atr_pct:.2f}% от цены)
  ADX: {regime.adx:.1f}

Прими решение."""


class HydraAgent:
    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=settings.hydra_base_url,
                timeout=20.0,
                headers={
                    "Authorization": f"Bearer {settings.hydra_api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def confirm_setup(
        self,
        setup: SetupResult,
        regime: RegimeResult,
        daily_pnl_pct: float = 0.0,
        open_positions_count: int = 0,
        balance_usdt: float = 100.0,
    ) -> AgentDecision:
        prompt = _build_prompt(setup, regime, daily_pnl_pct, open_positions_count, balance_usdt)

        try:
            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": settings.hydra_model,
                    "max_tokens": 512,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"].strip()

            # Парсим JSON из ответа
            clean = content.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(clean)

            return AgentDecision(
                action=parsed.get("action", "REJECT"),
                reasoning=parsed.get("reasoning", ""),
                confidence=float(parsed.get("confidence", 0.5)),
                modified_sl=parsed.get("modified_sl"),
                modified_tp=parsed.get("modified_tp"),
            )

        except json.JSONDecodeError as e:
            log.error(f"Agent JSON parse error: {e}. Content: {content[:200]}")
            return AgentDecision(
                action="REJECT",
                reasoning=f"Ошибка парсинга ответа агента: {e}",
                confidence=0.0,
            )
        except Exception as e:
            log.error(f"Agent call failed: {e}")
            return AgentDecision(
                action="REJECT",
                reasoning=f"Ошибка связи с агентом: {e}",
                confidence=0.0,
            )

    async def analyze_market(self, symbol: str, regime: RegimeResult) -> str:
        """Свободный анализ рынка — для отображения в UI."""
        try:
            prompt = f"""Дай краткий анализ рынка {symbol} (1-2 предложения):
Режим: {regime.regime.value}
{regime.description}
ADX={regime.adx:.1f}, ATR={regime.atr_pct:.2f}%, BB width={regime.bb_width_pct:.2f}%
EMA9={regime.ema9:.4f}, EMA21={regime.ema21:.4f}, EMA50={regime.ema50:.4f}"""

            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": settings.hydra_model,
                    "max_tokens": 150,
                    "temperature": 0.3,
                    "messages": [
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            log.error(f"Market analysis failed: {e}")
            return f"Режим: {regime.regime.value}. {regime.description}"

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
