"""
Поиск торговых сетапов по каждому режиму рынка.
Возвращает SetupResult или None если сетапа нет.
"""
from dataclasses import dataclass
from typing import Optional
import numpy as np
from app.exchanges.base import Candle, OrderSide
from app.strategy.market_regime import RegimeResult, Regime


@dataclass
class SetupResult:
    symbol: str
    side: OrderSide
    strategy: str               # range_scalp | breakout | trend | volatility_micro
    entry_price: float
    sl_price: float
    tp_price: float
    rr_ratio: float
    confidence: float           # 0-1
    reasoning: str              # текст для агента и UI


def _rsi(closes: np.ndarray, period: int = 7) -> float:
    if len(closes) < period + 1:
        return 50.0
    deltas = np.diff(closes[-(period+1):])
    gains = deltas[deltas > 0]
    losses = -deltas[deltas < 0]
    avg_gain = np.mean(gains) if len(gains) else 0.0
    avg_loss = np.mean(losses) if len(losses) else 1e-10
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def _volume_ratio(candles: list[Candle], lookback: int = 20) -> float:
    if len(candles) < lookback + 1:
        return 1.0
    avg_vol = np.mean([c.volume for c in candles[-lookback-1:-1]])
    return candles[-1].volume / max(avg_vol, 1e-10)


def _is_bearish_candle(c: Candle) -> bool:
    return c.close < c.open


def _is_bullish_candle(c: Candle) -> bool:
    return c.close > c.open


def _is_doji(c: Candle) -> bool:
    body = abs(c.close - c.open)
    range_ = c.high - c.low
    return range_ > 0 and body / range_ < 0.3


# ── Стратегия 1: Range Scalping ──────────────────────────────────────────────

def find_range_setup(symbol: str, candles: list[Candle], regime: RegimeResult) -> Optional[SetupResult]:
    if regime.range_high is None or regime.range_low is None:
        return None

    closes = np.array([c.close for c in candles])
    price = closes[-1]
    rsi = _rsi(closes, 7)
    vol_ratio = _volume_ratio(candles, 20)
    last = candles[-1]
    prev = candles[-2] if len(candles) > 1 else last

    r_high = regime.range_high
    r_low = regime.range_low
    r_width = r_high - r_low
    zone = r_width * 0.03   # 3% от ширины диапазона — зона входа

    # SHORT у верха
    if price >= r_high - zone and rsi > 65 and vol_ratio > 1.1:
        if _is_bearish_candle(last) or _is_doji(last):
            entry = price * 0.9997        # чуть ниже рынка (Limit)
            sl = r_high + regime.atr * 0.35
            tp = price - r_width * 0.60
            risk = sl - entry
            reward = entry - tp
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.5:
                return None
            conf = min(0.5 + (rsi - 65) / 40 + (vol_ratio - 1) * 0.2, 0.92)
            return SetupResult(
                symbol=symbol, side=OrderSide.SHORT, strategy="range_scalp",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
                rr_ratio=rr, confidence=round(conf, 2),
                reasoning=(
                    f"RANGE SCALP SHORT: цена {price:.4f} у верха диапазона {r_high:.4f}. "
                    f"RSI={rsi:.1f} (перекуп), Volume×{vol_ratio:.1f}. "
                    f"Свеча: {'медвежья' if _is_bearish_candle(last) else 'дожи'}. "
                    f"SL={sl:.4f} TP={tp:.4f} R:R={rr}"
                )
            )

    # LONG у низа
    if price <= r_low + zone and rsi < 35 and vol_ratio > 1.1:
        if _is_bullish_candle(last) or _is_doji(last):
            entry = price * 1.0003
            sl = r_low - regime.atr * 0.35
            tp = price + r_width * 0.60
            risk = entry - sl
            reward = tp - entry
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.5:
                return None
            conf = min(0.5 + (35 - rsi) / 40 + (vol_ratio - 1) * 0.2, 0.92)
            return SetupResult(
                symbol=symbol, side=OrderSide.LONG, strategy="range_scalp",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
                rr_ratio=rr, confidence=round(conf, 2),
                reasoning=(
                    f"RANGE SCALP LONG: цена {price:.4f} у низа диапазона {r_low:.4f}. "
                    f"RSI={rsi:.1f} (перепродан), Volume×{vol_ratio:.1f}. "
                    f"Свеча: {'бычья' if _is_bullish_candle(last) else 'дожи'}. "
                    f"SL={sl:.4f} TP={tp:.4f} R:R={rr}"
                )
            )

    return None


# ── Стратегия 2: Breakout Hunter ─────────────────────────────────────────────

def find_breakout_setup(symbol: str, candles: list[Candle], regime: RegimeResult) -> Optional[SetupResult]:
    if len(candles) < 30:
        return None

    closes = np.array([c.close for c in candles])
    price = closes[-1]
    prev_close = closes[-2]
    vol_ratio = _volume_ratio(candles, 20)

    # Ширина сжатия (последние 20 свечей)
    squeeze_highs = [c.high for c in candles[-20:]]
    squeeze_lows = [c.low for c in candles[-20:]]
    squeeze_top = max(squeeze_highs[:-2])   # без последних 2 свечей
    squeeze_bot = min(squeeze_lows[:-2])

    last = candles[-1]
    atr = regime.atr

    # Пробой вверх
    if price > squeeze_top and prev_close <= squeeze_top and vol_ratio > 1.8:
        if _is_bullish_candle(last):
            entry = price * 1.0002   # Market-like limit
            sl = (squeeze_top + squeeze_bot) / 2   # середина сжатия
            tp1 = entry + atr * 2
            risk = entry - sl
            reward = tp1 - entry
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.3:
                return None
            return SetupResult(
                symbol=symbol, side=OrderSide.LONG, strategy="breakout",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp1, 6),
                rr_ratio=rr, confidence=min(0.7 + (vol_ratio - 1.8) * 0.1, 0.92),
                reasoning=(
                    f"BREAKOUT LONG: пробой сжатия вверх. Цена {price:.4f} > {squeeze_top:.4f}. "
                    f"Volume×{vol_ratio:.1f} (подтверждение). ATR={atr:.4f}. "
                    f"SL={sl:.4f} (середина сжатия) TP={tp1:.4f} R:R={rr}"
                )
            )

    # Пробой вниз
    if price < squeeze_bot and prev_close >= squeeze_bot and vol_ratio > 1.8:
        if _is_bearish_candle(last):
            entry = price * 0.9998
            sl = (squeeze_top + squeeze_bot) / 2
            tp1 = entry - atr * 2
            risk = sl - entry
            reward = entry - tp1
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.3:
                return None
            return SetupResult(
                symbol=symbol, side=OrderSide.SHORT, strategy="breakout",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp1, 6),
                rr_ratio=rr, confidence=min(0.7 + (vol_ratio - 1.8) * 0.1, 0.92),
                reasoning=(
                    f"BREAKOUT SHORT: пробой сжатия вниз. Цена {price:.4f} < {squeeze_bot:.4f}. "
                    f"Volume×{vol_ratio:.1f} (подтверждение). ATR={atr:.4f}. "
                    f"SL={sl:.4f} (середина сжатия) TP={tp1:.4f} R:R={rr}"
                )
            )

    return None


# ── Стратегия 3: Trend Pullback ──────────────────────────────────────────────

def find_trend_setup(symbol: str, candles: list[Candle], regime: RegimeResult) -> Optional[SetupResult]:
    if regime.trend_direction == 0:
        return None

    closes = np.array([c.close for c in candles])
    price = closes[-1]
    rsi = _rsi(closes, 14)
    last = candles[-1]
    atr = regime.atr

    ema21 = regime.ema21
    ema50 = regime.ema50

    # Восходящий тренд — откат к EMA21
    if regime.trend_direction == 1:
        near_ema21 = abs(price - ema21) / ema21 < 0.003  # в 0.3% от EMA21
        rsi_ok = 38 < rsi < 55
        if near_ema21 and rsi_ok and (_is_bullish_candle(last) or _is_doji(last)):
            entry = price * 1.0002
            sl = ema50 - atr * 0.3
            tp = price + (price - sl) * 2.0
            risk = entry - sl
            reward = tp - entry
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.5:
                return None
            return SetupResult(
                symbol=symbol, side=OrderSide.LONG, strategy="trend_pullback",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
                rr_ratio=rr, confidence=0.72,
                reasoning=(
                    f"TREND PULLBACK LONG: восходящий тренд (ADX={regime.adx:.1f}). "
                    f"Откат к EMA21={ema21:.4f}. RSI={rsi:.1f}. "
                    f"SL={sl:.4f} (за EMA50) TP={tp:.4f} R:R={rr}"
                )
            )

    # Нисходящий тренд — откат к EMA21 снизу
    if regime.trend_direction == -1:
        near_ema21 = abs(price - ema21) / ema21 < 0.003
        rsi_ok = 45 < rsi < 62
        if near_ema21 and rsi_ok and (_is_bearish_candle(last) or _is_doji(last)):
            entry = price * 0.9998
            sl = ema50 + atr * 0.3
            tp = price - (sl - price) * 2.0
            risk = sl - entry
            reward = entry - tp
            if risk <= 0 or reward <= 0:
                return None
            rr = round(reward / risk, 2)
            if rr < 1.5:
                return None
            return SetupResult(
                symbol=symbol, side=OrderSide.SHORT, strategy="trend_pullback",
                entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
                rr_ratio=rr, confidence=0.72,
                reasoning=(
                    f"TREND PULLBACK SHORT: нисходящий тренд (ADX={regime.adx:.1f}). "
                    f"Откат к EMA21={ema21:.4f}. RSI={rsi:.1f}. "
                    f"SL={sl:.4f} (за EMA50) TP={tp:.4f} R:R={rr}"
                )
            )

    return None


# ── Стратегия 4: Volatility Micro ────────────────────────────────────────────

def find_volatility_setup(symbol: str, candles: list[Candle], regime: RegimeResult) -> Optional[SetupResult]:
    """Торговля от экстремальных уровней при высокой волатильности."""
    if len(candles) < 5:
        return None

    closes = np.array([c.close for c in candles])
    price = closes[-1]
    rsi = _rsi(closes, 7)
    atr = regime.atr
    last = candles[-1]

    # Резкое падение → ищем отскок
    drop_pct = (closes[-5] - price) / closes[-5] * 100
    rise_pct = (price - closes[-5]) / closes[-5] * 100

    if drop_pct > 0.8 and rsi < 25 and _is_bullish_candle(last):
        entry = price * 1.0003
        sl = price - atr * 0.4
        tp = price + atr * 0.8
        risk = entry - sl
        reward = tp - entry
        if risk <= 0 or reward <= 0 or reward / risk < 1.3:
            return None
        rr = round(reward / risk, 2)
        return SetupResult(
            symbol=symbol, side=OrderSide.LONG, strategy="volatility_micro",
            entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
            rr_ratio=rr, confidence=0.55,
            reasoning=(
                f"VOLATILITY MICRO LONG: резкое падение {drop_pct:.2f}% за 5 свечей. "
                f"RSI={rsi:.1f} (экстремальная перепроданность). Объём: малый. "
                f"SL={sl:.4f} TP={tp:.4f} R:R={rr}"
            )
        )

    if rise_pct > 0.8 and rsi > 75 and _is_bearish_candle(last):
        entry = price * 0.9997
        sl = price + atr * 0.4
        tp = price - atr * 0.8
        risk = sl - entry
        reward = entry - tp
        if risk <= 0 or reward <= 0 or reward / risk < 1.3:
            return None
        rr = round(reward / risk, 2)
        return SetupResult(
            symbol=symbol, side=OrderSide.SHORT, strategy="volatility_micro",
            entry_price=round(entry, 6), sl_price=round(sl, 6), tp_price=round(tp, 6),
            rr_ratio=rr, confidence=0.55,
            reasoning=(
                f"VOLATILITY MICRO SHORT: резкий рост {rise_pct:.2f}% за 5 свечей. "
                f"RSI={rsi:.1f} (экстремальный перекуп). "
                f"SL={sl:.4f} TP={tp:.4f} R:R={rr}"
            )
        )

    return None


# ── Диспетчер ────────────────────────────────────────────────────────────────

def find_setup(symbol: str, candles: list[Candle], regime: RegimeResult) -> Optional[SetupResult]:
    """Выбирает подходящую стратегию по режиму рынка."""
    if regime.regime == Regime.SQUEEZE:
        return find_breakout_setup(symbol, candles, regime)

    if regime.regime == Regime.TREND:
        return find_trend_setup(symbol, candles, regime)

    if regime.regime == Regime.RANGE:
        return find_range_setup(symbol, candles, regime)

    if regime.regime == Regime.VOLATILE:
        return find_volatility_setup(symbol, candles, regime)

    return None
