"""
Spread Detector — сравнивает цены между биржами и генерирует арбитражные сигналы.
"""
import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Callable, Optional
from app.exchanges.base import Ticker
from app.config import settings

log = logging.getLogger(__name__)


@dataclass
class SpreadAlert:
    symbol: str
    exchange_a: str
    exchange_b: str
    price_a: float
    price_b: float
    spread_pct: float
    direction: str      # "buy_a_sell_b" | "buy_b_sell_a"
    urgent: bool        # True если > arb threshold
    timestamp: int = field(default_factory=lambda: int(time.time() * 1000))

    @property
    def label(self) -> str:
        cheaper = self.exchange_a if self.price_a < self.price_b else self.exchange_b
        pricier = self.exchange_b if self.price_a < self.price_b else self.exchange_a
        return f"Купить на {cheaper}, продать на {pricier}. Спред: {self.spread_pct:.3f}%"


class SpreadDetector:
    def __init__(self, on_alert: Optional[Callable] = None):
        self._tickers: dict[str, dict[str, Ticker]] = {}   # symbol → {exchange → Ticker}
        self._on_alert = on_alert
        self._last_alert: dict[str, float] = {}            # symbol → timestamp (debounce)
        self._alert_cooldown = 60                           # секунд между алертами

    def update_ticker(self, ticker: Ticker):
        symbol = ticker.symbol
        if symbol not in self._tickers:
            self._tickers[symbol] = {}
        self._tickers[symbol][ticker.exchange] = ticker

    def get_spreads(self, symbol: str) -> list[SpreadAlert]:
        """Посчитать текущие спреды по всем парам бирж."""
        tickers = self._tickers.get(symbol, {})
        if len(tickers) < 2:
            return []

        exchanges = list(tickers.keys())
        alerts = []

        for i in range(len(exchanges)):
            for j in range(i + 1, len(exchanges)):
                ex_a = exchanges[i]
                ex_b = exchanges[j]
                t_a = tickers[ex_a]
                t_b = tickers[ex_b]

                # Используем mid price для расчёта спреда
                price_a = t_a.mid
                price_b = t_b.mid
                spread_pct = abs(price_a - price_b) / min(price_a, price_b) * 100

                if spread_pct < 0.05:  # Слишком мало — шум
                    continue

                direction = "buy_a_sell_b" if price_a < price_b else "buy_b_sell_a"
                urgent = spread_pct >= settings.spread_arb_pct

                alerts.append(SpreadAlert(
                    symbol=symbol,
                    exchange_a=ex_a,
                    exchange_b=ex_b,
                    price_a=price_a,
                    price_b=price_b,
                    spread_pct=spread_pct,
                    direction=direction,
                    urgent=urgent,
                ))

        return sorted(alerts, key=lambda x: x.spread_pct, reverse=True)

    def check_and_notify(self, symbol: str):
        """Проверить спреды и вызвать callback при превышении порога."""
        spreads = self.get_spreads(symbol)
        now = time.time()

        for alert in spreads:
            if alert.spread_pct < settings.spread_alert_pct:
                continue

            key = f"{symbol}:{alert.exchange_a}:{alert.exchange_b}"
            last = self._last_alert.get(key, 0)

            if now - last < self._alert_cooldown:
                continue  # debounce

            self._last_alert[key] = now
            log.info(f"SPREAD ALERT: {symbol} {alert.label}")

            if self._on_alert:
                asyncio.create_task(self._on_alert(alert))

    def get_all_spreads(self) -> dict[str, list[SpreadAlert]]:
        result = {}
        for symbol in self._tickers:
            alerts = self.get_spreads(symbol)
            if alerts:
                result[symbol] = alerts
        return result

    def snapshot(self) -> dict:
        """Текущий снимок цен для дашборда."""
        snap = {}
        for symbol, exchanges in self._tickers.items():
            snap[symbol] = {
                ex: {
                    "bid": t.bid,
                    "ask": t.ask,
                    "mid": t.mid,
                    "spread_pct": t.spread_pct,
                    "ts": t.timestamp,
                }
                for ex, t in exchanges.items()
            }
        return snap
