"""
Trader — главный цикл агента. Каждые N секунд анализирует рынок и открывает сделки.
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.data_engine import DataEngine
from app.core.ai_agent import HydraAgent
from app.core.risk_manager import RiskManager
from app.core.notifier import TelegramNotifier
from app.models.db import AsyncSessionLocal, Trade, Signal, AgentLog
from app.strategy.market_regime import detect_regime
from app.strategy.signals import find_setup
from app.exchanges.base import OrderSide

log = logging.getLogger(__name__)


class Trader:
    def __init__(self, data_engine: DataEngine):
        self.data = data_engine
        self.agent = HydraAgent()
        self.risk = RiskManager()
        self.notifier = TelegramNotifier()
        self._running = False
        self._daily_pnl: float = 0.0
        self._daily_trades: int = 0
        self._consecutive_losses: int = 0
        self._open_positions_count: int = 0
        self._pause_until: Optional[datetime] = None
        self._ws_callbacks: list = []

    def subscribe(self, callback):
        self._ws_callbacks.append(callback)

    async def _broadcast(self, event: dict):
        for cb in self._ws_callbacks[:]:
            try:
                await cb(event)
            except Exception:
                self._ws_callbacks.remove(cb)

    async def _get_balance(self) -> float:
        try:
            for b in await self.data.bybit.get_balance():
                if b.currency == "USDT":
                    return b.total
        except Exception as e:
            log.warning(f"Balance fetch error: {e}")
        return 100.0

    async def _sync_positions(self):
        try:
            self._open_positions_count = len(await self.data.bybit.get_positions())
        except Exception:
            pass

    async def _save_signal(self, setup, regime, size_usdt: float, status: str, reasoning: str) -> int:
        async with AsyncSessionLocal() as db:
            sig = Signal(
                exchange="bybit",
                symbol=setup.symbol,
                side=setup.side.value,
                strategy=setup.strategy,
                regime=regime.regime.value,
                entry_price=setup.entry_price,
                sl_price=setup.sl_price,
                tp_price=setup.tp_price,
                size_usdt=size_usdt,
                leverage=settings.default_leverage,
                rr_ratio=setup.rr_ratio,
                confidence=setup.confidence,
                status=status,
                agent_reasoning=reasoning,
            )
            db.add(sig)
            await db.commit()
            await db.refresh(sig)
            return sig.id

    async def _save_agent_log(self, symbol: str, regime_val: str, action: str, reasoning: str, signal_id: Optional[int] = None):
        async with AsyncSessionLocal() as db:
            log_entry = AgentLog(
                symbol=symbol,
                regime=regime_val,
                action=action,
                reasoning=reasoning,
                signal_id=signal_id,
            )
            db.add(log_entry)
            await db.commit()

    async def _save_trade(self, setup, order, size_usdt: float, signal_id: int, reasoning: str) -> int:
        async with AsyncSessionLocal() as db:
            trade = Trade(
                exchange="bybit",
                symbol=setup.symbol,
                side=setup.side.value,
                status="open",
                strategy=setup.strategy,
                entry_price=order.entry_price,
                sl_price=setup.sl_price,
                tp_price=setup.tp_price,
                size_usdt=size_usdt,
                leverage=settings.default_leverage,
                exchange_order_id=order.order_id,
                auto_executed=True,
                agent_reasoning=reasoning,
            )
            db.add(trade)
            await db.commit()
            await db.refresh(trade)
            # Update signal with trade_id
            sig = await db.get(Signal, signal_id)
            if sig:
                sig.status = "executed"
                sig.trade_id = trade.id
            await db.commit()
            return trade.id

    # ─────────────────────────────────────────────────────────────────────────

    async def _analyze_symbol(self, symbol: str, balance: float):
        candles_5m = self.data.get_candles("bybit", symbol, "5m")
        if len(candles_5m) < 60:
            log.debug(f"{symbol}: недостаточно свечей 5m ({len(candles_5m)})")
            return

        regime = detect_regime(candles_5m, period=50)
        log.info(f"{symbol} | {regime.regime.value} ({regime.confidence:.0%}) | {regime.description}")

        setup = find_setup(symbol, candles_5m, regime)
        if not setup:
            reasoning = f"Нет сетапа в режиме {regime.regime.value}. {regime.description}"
            await self._broadcast({"type": "agent_log", "symbol": symbol, "regime": regime.regime.value, "action": "SKIP", "reasoning": reasoning})
            await self._save_agent_log(symbol, regime.regime.value, "SKIP", reasoning)
            return

        log.info(f"{symbol}: сетап {setup.strategy} {setup.side.value.upper()} R:R={setup.rr_ratio}")

        risk = self.risk.check(
            symbol=symbol,
            balance_usdt=balance,
            open_positions_count=self._open_positions_count,
            daily_pnl_usdt=self._daily_pnl,
            daily_trades_count=self._daily_trades,
            consecutive_losses=self._consecutive_losses,
        )
        if not risk.ok:
            reasoning = f"Risk: {risk.reason}"
            await self._broadcast({"type": "agent_log", "symbol": symbol, "regime": regime.regime.value, "action": "SKIP", "reasoning": reasoning})
            await self._save_agent_log(symbol, regime.regime.value, "SKIP", reasoning)
            return

        decision = await self.agent.confirm_setup(
            setup=setup,
            regime=regime,
            daily_pnl_pct=self._daily_pnl / max(balance, 1),
            open_positions_count=self._open_positions_count,
            balance_usdt=balance,
        )

        log.info(f"{symbol}: агент → {decision.action} | {decision.reasoning[:80]}")

        # Broadcast to frontend
        await self._broadcast({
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
            } if decision.action == "CONFIRM" else None,
        })

        signal_id = await self._save_signal(
            setup, regime, risk.size_usdt,
            status="confirmed" if decision.action == "CONFIRM" else "rejected",
            reasoning=decision.reasoning,
        )
        await self._save_agent_log(symbol, regime.regime.value, decision.action, decision.reasoning, signal_id)

        if decision.action != "CONFIRM":
            return

        sl = decision.modified_sl or setup.sl_price
        tp = decision.modified_tp or setup.tp_price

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

            trade_id = await self._save_trade(setup, order, risk.size_usdt, signal_id, decision.reasoning)
            log.info(f"TRADE #{trade_id} opened: {order.order_id} | {symbol} {setup.side.value.upper()} ${risk.size_usdt}")

            # Telegram
            await self.notifier.trade_opened_bybit(
                symbol=symbol,
                side=setup.side.value,
                entry=order.entry_price,
                sl=sl,
                tp=tp,
                size=risk.size_usdt,
                leverage=settings.default_leverage,
                strategy=setup.strategy,
                order_id=order.order_id,
            )

            # Broadcast trade
            await self._broadcast({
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
                "trade_id": trade_id,
                "reasoning": decision.reasoning,
            })

            # Check daily goal
            if self._daily_pnl / max(balance, 1) >= 0.15:
                await self.notifier.daily_goal_reached(self._daily_pnl, self._daily_pnl / balance * 100)

        except Exception as e:
            log.error(f"Order placement failed: {e}")
            await self.notifier.error(f"Ошибка открытия {symbol}: {e}")
            await self._broadcast({"type": "error", "symbol": symbol, "message": f"Ошибка открытия ордера: {e}"})

    async def _cycle(self):
        if self._pause_until and datetime.utcnow() < self._pause_until:
            remaining = int((self._pause_until - datetime.utcnow()).total_seconds())
            log.info(f"Пауза: осталось {remaining}s")
            return

        await self._sync_positions()
        balance = await self._get_balance()

        for symbol in settings.trading_pairs:
            try:
                await self._analyze_symbol(symbol, balance)
                await asyncio.sleep(2)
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
        await self.notifier.close()
