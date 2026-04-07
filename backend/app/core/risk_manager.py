"""
Risk Manager — проверяет все условия перед открытием сделки.
Возвращает (ok: bool, reason: str, size_usdt: float)
"""
import logging
from dataclasses import dataclass
from datetime import date
from typing import Optional
from app.config import settings

log = logging.getLogger(__name__)


@dataclass
class RiskCheck:
    ok: bool
    reason: str
    size_usdt: float        # скорректированный размер позиции


@dataclass
class DayStats:
    date: date
    trades_count: int
    pnl_usdt: float
    pnl_pct: float          # от стартового баланса
    start_balance: float
    consecutive_losses: int


class RiskManager:
    def __init__(self):
        self._day_stats: dict[str, DayStats] = {}  # symbol → DayStats
        self._global_stats: Optional[DayStats] = None

    def _get_global_stats(self, balance: float) -> DayStats:
        today = date.today()
        if self._global_stats is None or self._global_stats.date != today:
            self._global_stats = DayStats(
                date=today,
                trades_count=0,
                pnl_usdt=0.0,
                pnl_pct=0.0,
                start_balance=balance,
                consecutive_losses=0,
            )
        return self._global_stats

    def check(
        self,
        symbol: str,
        balance_usdt: float,
        open_positions_count: int,
        daily_pnl_usdt: float,
        daily_trades_count: int,
        consecutive_losses: int,
    ) -> RiskCheck:
        """Проверка всех лимитов перед открытием сделки."""
        if balance_usdt <= 0:
            return RiskCheck(ok=False, reason="Нулевой баланс", size_usdt=0)

        # 1. Лимит открытых позиций
        if open_positions_count >= settings.max_open_positions:
            return RiskCheck(
                ok=False,
                reason=f"Достигнут лимит открытых позиций ({settings.max_open_positions})",
                size_usdt=0,
            )

        # 2. Лимит сделок за день
        if daily_trades_count >= settings.daily_trade_limit:
            return RiskCheck(
                ok=False,
                reason=f"Достигнут дневной лимит сделок ({settings.daily_trade_limit})",
                size_usdt=0,
            )

        # 3. Дневной лимит убытка
        daily_loss_pct = -daily_pnl_usdt / balance_usdt if daily_pnl_usdt < 0 else 0
        if daily_loss_pct >= settings.max_daily_loss_pct:
            return RiskCheck(
                ok=False,
                reason=f"Дневной лимит убытка достигнут ({daily_loss_pct:.1%}). Стоп до завтра.",
                size_usdt=0,
            )

        # 4. Серия убытков → пауза
        if consecutive_losses >= 3:
            return RiskCheck(
                ok=False,
                reason=f"3 убытка подряд — пауза 30 минут",
                size_usdt=0,
            )

        # 5. Дневная цель достигнута → стоп
        daily_profit_pct = daily_pnl_usdt / balance_usdt if daily_pnl_usdt > 0 else 0
        if daily_profit_pct >= 0.15:  # 15% — жёсткий стоп
            return RiskCheck(
                ok=False,
                reason=f"Дневная цель 15% достигнута ({daily_profit_pct:.1%}). Отличная работа!",
                size_usdt=0,
            )

        # 6. Расчёт размера позиции
        base_size = min(
            balance_usdt * settings.max_position_pct,
            settings.max_position_usdt,
        )

        # Уменьшить размер если приближаемся к цели
        if daily_profit_pct >= 0.10:
            base_size *= 0.3     # 10%+ за день — торгуем минимально
        elif daily_profit_pct >= 0.05:
            base_size *= 0.5     # 5%+ за день — осторожнее

        base_size = round(base_size, 2)

        if base_size < 5.0:
            return RiskCheck(ok=False, reason=f"Размер позиции слишком мал ({base_size} USDT)", size_usdt=0)

        return RiskCheck(ok=True, reason="OK", size_usdt=base_size)

    def record_trade(self, pnl_usdt: float, balance: float):
        """Обновить дневную статистику после закрытия сделки."""
        stats = self._get_global_stats(balance)
        stats.trades_count += 1
        stats.pnl_usdt += pnl_usdt
        stats.pnl_pct = stats.pnl_usdt / stats.start_balance

        if pnl_usdt < 0:
            stats.consecutive_losses += 1
        else:
            stats.consecutive_losses = 0

        log.info(
            f"Trade recorded: PnL={pnl_usdt:+.2f} USDT | "
            f"Day total: {stats.pnl_usdt:+.2f} USDT ({stats.pnl_pct:+.1%}) | "
            f"Consecutive losses: {stats.consecutive_losses}"
        )
