"""
Data Engine — собирает данные с бирж, хранит в кеше и TimescaleDB.
Запускается как фоновый сервис.
"""
import asyncio
import logging
import time
from typing import Optional
import redis.asyncio as aioredis
import json
from app.config import settings
from app.exchanges.base import Candle, Ticker
from app.exchanges.bybit import BybitExchange
from app.exchanges.mexc import MexcExchange
from app.core.spread_detector import SpreadDetector, SpreadAlert

log = logging.getLogger(__name__)

# Интервалы сбора свечей
CANDLE_INTERVALS = ["1m", "5m", "15m", "1h"]
TICKER_INTERVAL = 5       # секунд — обновление тикеров
CANDLE_INTERVAL_S = 60    # секунд — обновление 1m свечей


class DataEngine:
    def __init__(self):
        self.bybit = BybitExchange()
        self.mexc = MexcExchange()
        self._redis: Optional[aioredis.Redis] = None
        self._candle_cache: dict[str, list[Candle]] = {}   # key → candles
        self._ticker_cache: dict[str, Ticker] = {}          # key → ticker
        self._running = False
        self.spread_detector = SpreadDetector(on_alert=self._on_spread_alert)
        self._ws_callbacks: list = []

    @property
    def redis(self) -> aioredis.Redis:
        if self._redis is None:
            self._redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        return self._redis

    def subscribe(self, callback):
        """Подписаться на обновления данных (для WebSocket клиентов)."""
        self._ws_callbacks.append(callback)

    def unsubscribe(self, callback):
        self._ws_callbacks = [c for c in self._ws_callbacks if c != callback]

    async def _broadcast(self, event: dict):
        for cb in self._ws_callbacks[:]:
            try:
                await cb(event)
            except Exception:
                self._ws_callbacks.remove(cb)

    # ── Candles ───────────────────────────────────────────────────────────────

    def candle_key(self, exchange: str, symbol: str, interval: str) -> str:
        return f"candles:{exchange}:{symbol}:{interval}"

    async def fetch_candles(self, exchange_name: str, symbol: str, interval: str) -> list[Candle]:
        try:
            if exchange_name == "bybit":
                candles = await self.bybit.get_candles(symbol, interval, limit=200)
            elif exchange_name == "mexc":
                candles = await self.mexc.get_candles(symbol, interval, limit=200)
            else:
                return []

            key = self.candle_key(exchange_name, symbol, interval)
            self._candle_cache[key] = candles

            # Сохранить последние значения в Redis (для агента)
            if candles:
                last = candles[-1]
                await self.redis.setex(
                    f"last_candle:{exchange_name}:{symbol}:{interval}",
                    300,
                    json.dumps({"o": last.open, "h": last.high, "l": last.low, "c": last.close, "v": last.volume, "t": last.time})
                )

            return candles

        except Exception as e:
            log.warning(f"fetch_candles {exchange_name}/{symbol}/{interval}: {e}")
            return self._candle_cache.get(self.candle_key(exchange_name, symbol, interval), [])

    def get_candles(self, exchange: str, symbol: str, interval: str) -> list[Candle]:
        return self._candle_cache.get(self.candle_key(exchange, symbol, interval), [])

    # ── Tickers ───────────────────────────────────────────────────────────────

    async def fetch_ticker(self, exchange_name: str, symbol: str) -> Optional[Ticker]:
        try:
            if exchange_name == "bybit":
                ticker = await self.bybit.get_ticker(symbol)
            elif exchange_name == "mexc":
                ticker = await self.mexc.get_ticker(symbol)
            else:
                return None

            key = f"{exchange_name}:{symbol}"
            self._ticker_cache[key] = ticker
            self.spread_detector.update_ticker(ticker)
            self.spread_detector.check_and_notify(symbol)

            return ticker

        except Exception as e:
            log.warning(f"fetch_ticker {exchange_name}/{symbol}: {e}")
            return None

    def get_ticker(self, exchange: str, symbol: str) -> Optional[Ticker]:
        return self._ticker_cache.get(f"{exchange}:{symbol}")

    def get_all_tickers(self) -> dict[str, Ticker]:
        return dict(self._ticker_cache)

    # ── Balances & Positions ──────────────────────────────────────────────────

    async def get_balances(self) -> dict:
        results = {}
        try:
            results["bybit"] = [
                {"currency": b.currency, "total": b.total, "available": b.available, "pnl": b.unrealized_pnl}
                for b in await self.bybit.get_balance()
            ]
        except Exception as e:
            log.warning(f"Bybit balance error: {e}")
            results["bybit"] = []

        try:
            results["mexc"] = [
                {"currency": b.currency, "total": b.total, "available": b.available, "pnl": b.unrealized_pnl}
                for b in await self.mexc.get_balance()
            ]
        except Exception as e:
            log.warning(f"MEXC balance error: {e}")
            results["mexc"] = []

        return results

    async def get_positions(self) -> dict:
        results = {}
        try:
            results["bybit"] = await self.bybit.get_positions()
        except Exception as e:
            log.warning(f"Bybit positions error: {e}")
            results["bybit"] = []

        try:
            results["mexc"] = await self.mexc.get_positions()
        except Exception as e:
            log.warning(f"MEXC positions error: {e}")
            results["mexc"] = []

        return results

    # ── Spread callback ───────────────────────────────────────────────────────

    async def _on_spread_alert(self, alert: SpreadAlert):
        log.info(f"SPREAD ALERT: {alert.label}")
        await self._broadcast({
            "type": "spread_alert",
            "symbol": alert.symbol,
            "exchange_a": alert.exchange_a,
            "exchange_b": alert.exchange_b,
            "price_a": alert.price_a,
            "price_b": alert.price_b,
            "spread_pct": alert.spread_pct,
            "urgent": alert.urgent,
            "label": alert.label,
        })

    # ── Background loops ──────────────────────────────────────────────────────

    # Какие биржи собирать для каждого символа
    SYMBOL_EXCHANGES = {
        "ETHUSDT": ["bybit", "mexc"],
        "TONUSDT": ["bybit"],          # MEXC не торгует TON futures
    }

    async def _ticker_loop(self):
        while self._running:
            for symbol in settings.trading_pairs:
                for ex in self.SYMBOL_EXCHANGES.get(symbol, ["bybit"]):
                    ticker = await self.fetch_ticker(ex, symbol)
                    if ticker:
                        await self._broadcast({
                            "type": "ticker",
                            "exchange": ex,
                            "symbol": symbol,
                            "bid": ticker.bid,
                            "ask": ticker.ask,
                            "last": ticker.last,
                        })
            await asyncio.sleep(TICKER_INTERVAL)

    async def _candle_loop(self):
        while self._running:
            for symbol in settings.trading_pairs:
                for ex in self.SYMBOL_EXCHANGES.get(symbol, ["bybit"]):
                    for interval in CANDLE_INTERVALS:
                        await self.fetch_candles(ex, symbol, interval)
                        await asyncio.sleep(0.2)
            await asyncio.sleep(CANDLE_INTERVAL_S)

    async def start(self):
        log.info("DataEngine starting...")
        self._running = True

        # Начальная загрузка
        for symbol in settings.trading_pairs:
            for ex in self.SYMBOL_EXCHANGES.get(symbol, ["bybit"]):
                for interval in ["5m", "1m"]:
                    await self.fetch_candles(ex, symbol, interval)

        asyncio.create_task(self._ticker_loop())
        asyncio.create_task(self._candle_loop())
        log.info("DataEngine started")

    async def stop(self):
        self._running = False
        await self.bybit.close()
        await self.mexc.close()
        if self._redis:
            await self._redis.aclose()
