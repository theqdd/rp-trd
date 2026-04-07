"""
Trader — главный цикл агента. Каждые N секунд анализирует рынок и открывает сделки.
"""
import asyncio
import logging
from datetime import datetime, date
from typing import Optional
from app.config import settings
from app.core.data_engine import DataEngine
from app.core.ai_agent import HydraAgent
from app.core.risk_manager import RiskManager
from app.strategy.market_regime import detect_regime
from app.strategy.signals import find_setup, SetupResult
from app.exchanges.bybit import BybitExchange
from app.exchanges.base import OrderSide

log = logging.getLogger(__name__)


class Trader:
    def __init__(self, data_engine: DataEngine):
        self.data = data_engine
        self.agent = HydraAgent()
        self.risk = RiskManager()
        self._running = False
        self._daily_pnl: float = 0.0
        self._daily_trades: int = 0
        self._consecutive_losses: int = 0
        self._open_positions_count: int = 0
        self._pause_until: Optional[datetime] = None
        self._signal_callbacks: list = []

    def subscribe(self, callback):
        self._signal_callbacks.append(callback)

    async def _broadcast_signal(self, event: dict):
        for cb in self._signal_callbacks[:]:
            try:
                await cb(event)
            except Exception:
                self._signal_callbacks.remove(cb)

    async def _get_balance(self) -> float:
        try:
            balances = await self.data.bybit.get_balance()
            for b in balances:
                if b.currency == "USDT":
                    return b.total
        except Exception as e:
            log.warning(f"Balance fetch error: {e}")
        return 100.0  # fallback

    async def _sync_positions(self):
        try:
            positions = await self.data.bybit.get_positions()
            self._open_positions_count = len(positions)
        except Exception:
            pass

    async def _analyze_symbol(self, symbol: str, balance: float):
        """Полный цикл анализа одного символа."""
        candles_5m = self.data.get_candles("bybit", symbol, "5m")
        candles_1m = self.data.get_candles("bybit", symbol, "1m")

        if len(candles_5m) < 60:
            log.debug(f"{symbol}: недостаточно свечей 5m ({len(candles_5m)})")
            return

        # Определить режим рынка (на 5m)
        regime = detect_regime(candles_5m, period=50)
        log.info(f"{symbol} | {regime.regime.value} ({regime.confidence:.0%}) | {regime.description}")

        # Найти сетап
        setup = find_setup(symbol, candles_5m, regime)
        if not setup:
            log.debug(f"{symbol}: сетапа нет для режима {regime.regime.value}")
            await self._broadcast_signal({
                "type": "agent_log",
                "symbol": symbol,
                "regime": regime.regime.value,
                "action": "SKIP",
                "reasoning": f"Нет сетапа в режиме {regime.regime.value}. {regime.description}",
            })
            return

        log.info(f"{symbol}: найден сетап {setup.strategy} {setup.side.value.upper()} R:R={setup.rr_ratio}")

        # Risk check
        risk = self.risk.check(
            symbol=symbol,
            balance_usdt=balance,
            open_positions_count=self._open_positions_count,
            daily_pnl_usdt=self._daily_pnl,
            daily_trades_count=self._daily_trades,
            consecutive_losses=self._consecutive_losses,
        )
        if not risk.ok:
            log.info(f"{symbol}: risk check FAIL — {risk.reason}")
            await self._broadcast_signal({
                "type": "agent_log",
                "symbol": symbol,
                "regime": regime.regime.value,
                "action": "SKIP",
                "reasoning": f"Risk manager: {risk.reason}",
            })
            return

        setup.confidence = min(setup.confidence, 0.95)

        # AI агент подтверждает
        decision = await self.agent.confirm_setup(
            setup=setup,
            regime=regime,
            daily_pnl_pct=self._daily_pnl / max(balance, 1),
            open_positions_count=self._open_positions_count,
            balance_usdt=balance,
        )

        log.info(f"{symbol}: агент → {decision.action} | {decision.reasoning[:80]}")

        await self._broadcast_signal({
            "type": "agent_log",
            "symbol": symbol,
            "regime": regime.regime.value,
            "action": decision.action,
            "reasoning": f"[{setup.strategy}] {decision.reasoning}",
            "setup": {
                "side": setup.side.value,
                "entry": setup.entry_price,
                "sl": setup.sl_price,
                "tp": setup.tp_price,
                "rr": setup.rr_ratio,
                "size_usdt": risk.size_usdt,
            }
        })

        if decision.action != "CONFIRM":
            return

        # Скорректированные уровни от агента
        sl = decision.modified_sl or setup.sl_price
        tp = decision.modified_tp or setup.tp_price

        # Исполнить на Bybit автоматически
        try:
            order = await self.data.bybit.place_order(
                symbol=symbol,
                side=setup.side,
                size_usdt=risk.size_usdt,
                leverage=settings.default_leverage,
                entry_price=setup.entry_price,
                sl_price=sl,
                tp_price=tp,
            )
            self._open_positions_count += 1
            self._daily_trades += 1

            log.info(f"ORDER PLACED: {order.order_id} | {symbol} {setup.side.value.upper()} ${risk.size_usdt}")

            await self._broadcast_signal({
                "type": "trade_opened",
                "exchange": "bybit",
                "symbol": symbol,
                "side": setup.side.value,
                "strategy": setup.strategy,
                "entry_price": order.entry_price,
                "sl_price": sl,
                "tp_price": tp,
                "size_usdt": risk.size_usdt,
                "leverage": settings.default_leverage,
                "order_id": order.order_id,
                "reasoning": decision.reasoning,
            })

        except Exception as e:
            log.error(f"Order placement failed: {e}")
            await self._broadcast_signal({
                "type": "error",
                "symbol": symbol,
                "message": f"Ошибка открытия ордера: {e}",
            })

    async def _cycle(self):
        """Один цикл агента по всем парам."""
        # Пауза после серии убытков
        if self._pause_until and datetime.utcnow() < self._pause_until:
            remaining = (self._pause_until - datetime.utcnow()).seconds
            log.info(f"Пауза: осталось {remaining}s")
            return

        await self._sync_positions()
        balance = await self._get_balance()

        for symbol in settings.trading_pairs:
            try:
                await self._analyze_symbol(symbol, balance)
                await asyncio.sleep(2)  # небольшая пауза между символами
            except Exception as e:
                log.error(f"Error analyzing {symbol}: {e}")

    async def start(self):
        log.info("Trader starting...")
        self._running = True
        while self._running:
            try:
                await self._cycle()
            except Exception as e:
                log.error(f"Trader cycle error: {e}")
            await asyncio.sleep(settings.agent_cycle_seconds)

    async def stop(self):
        self._running = False
        await self.agent.close()
