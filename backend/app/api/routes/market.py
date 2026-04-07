from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from app.core.data_engine import DataEngine

router = APIRouter(prefix="/api/market", tags=["market"])


def get_engine() -> DataEngine:
    from app.main import engine
    return engine


@router.get("/tickers")
async def get_tickers(engine: DataEngine = Depends(get_engine)):
    tickers = engine.get_all_tickers()
    return {
        k: {"exchange": t.exchange, "symbol": t.symbol, "bid": t.bid, "ask": t.ask, "last": t.last}
        for k, t in tickers.items()
    }


@router.get("/candles/{exchange}/{symbol}/{interval}")
async def get_candles(
    exchange: str,
    symbol: str,
    interval: str,
    limit: int = 100,
    engine: DataEngine = Depends(get_engine),
):
    candles = engine.get_candles(exchange, symbol, interval)
    if not candles:
        raise HTTPException(404, "No candles available")
    data = candles[-limit:]
    return [
        {"time": c.time, "open": c.open, "high": c.high, "low": c.low, "close": c.close, "volume": c.volume}
        for c in data
    ]


@router.get("/spreads")
async def get_spreads(engine: DataEngine = Depends(get_engine)):
    return engine.spread_detector.snapshot()


@router.get("/spreads/alerts")
async def get_spread_alerts(engine: DataEngine = Depends(get_engine)):
    all_alerts = engine.spread_detector.get_all_spreads()
    result = {}
    for symbol, alerts in all_alerts.items():
        result[symbol] = [
            {
                "exchange_a": a.exchange_a,
                "exchange_b": a.exchange_b,
                "price_a": a.price_a,
                "price_b": a.price_b,
                "spread_pct": a.spread_pct,
                "urgent": a.urgent,
                "label": a.label,
            }
            for a in alerts
        ]
    return result


@router.get("/regime/{symbol}")
async def get_regime(symbol: str, engine: DataEngine = Depends(get_engine)):
    from app.strategy.market_regime import detect_regime
    candles = engine.get_candles("bybit", symbol, "5m")
    if len(candles) < 70:
        raise HTTPException(503, "Not enough candle data yet")
    regime = detect_regime(candles)
    return {
        "regime": regime.regime.value,
        "confidence": regime.confidence,
        "description": regime.description,
        "atr_pct": regime.atr_pct,
        "adx": regime.adx,
        "bb_width_pct": regime.bb_width_pct,
        "range_high": regime.range_high,
        "range_low": regime.range_low,
        "ema9": regime.ema9,
        "ema21": regime.ema21,
        "ema50": regime.ema50,
        "trend_direction": regime.trend_direction,
    }
