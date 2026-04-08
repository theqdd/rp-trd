"""
Telegram бот — уведомления о сигналах, открытых сделках, алертах.
"""
import logging
import httpx
from typing import Optional
from app.config import settings
from app.strategy.signals import SetupResult
from app.core.spread_detector import SpreadAlert

log = logging.getLogger(__name__)

TG_API = "https://api.telegram.org"


class TelegramNotifier:
    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None
        self._enabled = bool(settings.tg_bot_token and settings.tg_chat_id)
        if not self._enabled:
            log.info("Telegram notifier disabled (no token/chat_id)")

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    async def _send(self, text: str, parse_mode: str = "HTML"):
        if not self._enabled:
            return
        try:
            r = await self.client.post(
                f"{TG_API}/bot{settings.tg_bot_token}/sendMessage",
                json={
                    "chat_id": settings.tg_chat_id,
                    "text": text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True,
                },
            )
            r.raise_for_status()
        except Exception as e:
            log.warning(f"Telegram send failed: {e}")

    async def trade_opened_bybit(self, symbol: str, side: str, entry: float, sl: float, tp: float, size: float, leverage: int, strategy: str, order_id: str):
        emoji = "🟢" if side == "long" else "🔴"
        direction = "LONG" if side == "long" else "SHORT"
        text = (
            f"{emoji} <b>BYBIT AUTO</b> — {direction}\n"
            f"<b>{symbol.replace('USDT', '')}/USDT</b> · {strategy}\n\n"
            f"Entry:  <code>{entry:.4f}</code>\n"
            f"SL:     <code>{sl:.4f}</code>\n"
            f"TP:     <code>{tp:.4f}</code>\n"
            f"Размер: <code>${size:.1f} × {leverage}x</code>\n"
            f"ID: <code>{order_id[:12]}...</code>"
        )
        await self._send(text)

    async def signal_manual(self, exchange: str, setup: SetupResult, size: float, leverage: int):
        """Сигнал для ручного открытия на MEXC / TG Wallet."""
        emoji = "🟢" if setup.side.value == "long" else "🔴"
        direction = setup.side.value.upper()
        rr_str = f"1:{setup.rr_ratio:.1f}"
        text = (
            f"⚡ <b>СИГНАЛ {exchange.upper()}</b> — {direction}\n"
            f"<b>{setup.symbol.replace('USDT', '')}/USDT</b> · {setup.strategy}\n\n"
            f"Entry:  <code>{setup.entry_price:.4f}</code>\n"
            f"SL:     <code>{setup.sl_price:.4f}</code>\n"
            f"TP:     <code>{setup.tp_price:.4f}</code>\n"
            f"R:R:    <code>{rr_str}</code>\n"
            f"Размер: <code>${size:.1f} × {leverage}x</code>\n\n"
            f"<i>{setup.reasoning[:120]}...</i>"
        )
        await self._send(text)

    async def trade_closed(self, symbol: str, side: str, pnl: float, pnl_pct: float, strategy: str):
        emoji = "✅" if pnl >= 0 else "❌"
        sign = "+" if pnl >= 0 else ""
        text = (
            f"{emoji} <b>ЗАКРЫТО</b> — {symbol.replace('USDT', '')}/USDT\n"
            f"{side.upper()} · {strategy}\n\n"
            f"P&L: <code>{sign}${pnl:.2f}</code>  <code>{sign}{pnl_pct:.2f}%</code>"
        )
        await self._send(text)

    async def daily_goal_reached(self, pnl: float, pct: float):
        text = (
            f"🎯 <b>ДНЕВНАЯ ЦЕЛЬ ДОСТИГНУТА!</b>\n\n"
            f"P&L: <code>+${pnl:.2f}</code>  <code>+{pct:.1f}%</code>\n\n"
            f"Агент остановлен до завтра. Отличная работа!"
        )
        await self._send(text)

    async def daily_stop_loss(self, loss: float, pct: float):
        text = (
            f"🛑 <b>ДНЕВНОЙ СТОП-ЛОСС</b>\n\n"
            f"Убыток: <code>-${abs(loss):.2f}</code>  <code>-{abs(pct):.1f}%</code>\n\n"
            f"Агент остановлен до завтра."
        )
        await self._send(text)

    async def spread_alert(self, alert: SpreadAlert):
        emoji = "🔥" if alert.urgent else "⚠️"
        text = (
            f"{emoji} <b>СПРЕД {alert.symbol.replace('USDT', '')}</b>\n\n"
            f"{alert.exchange_a.upper()} ↔ {alert.exchange_b.upper()}\n"
            f"Спред: <code>{alert.spread_pct:.3f}%</code>\n\n"
            f"{alert.label}"
        )
        await self._send(text)

    async def error(self, msg: str):
        await self._send(f"⚠️ <b>ОШИБКА</b>\n<code>{msg[:200]}</code>")

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
