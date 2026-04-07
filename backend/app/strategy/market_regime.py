"""
Market Regime Detector — определяет текущий режим рынка.
Возвращает: RANGE | SQUEEZE | TREND | VOLATILE
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional
import numpy as np
from app.exchanges.base import Candle


class Regime(str, Enum):
    RANGE = "RANGE"
    SQUEEZE = "SQUEEZE"
    TREND = "TREND"
    VOLATILE = "VOLATILE"


@dataclass
class RegimeResult:
    regime: Regime
    confidence: float           # 0-1
    atr: float
    atr_pct: float              # ATR / price %
    adx: float
    bb_width_pct: float
    range_high: Optional[float]
    range_low: Optional[float]
    ema9: float
    ema21: float
    ema50: float
    trend_direction: int        # +1 up, -1 down, 0 flat
    description: str


def _ema(values: np.ndarray, period: int) -> np.ndarray:
    k = 2 / (period + 1)
    result = np.zeros_like(values)
    result[0] = values[0]
    for i in range(1, len(values)):
        result[i] = values[i] * k + result[i - 1] * (1 - k)
    return result


def _atr(highs, lows, closes, period=14) -> np.ndarray:
    tr = np.maximum(
        highs[1:] - lows[1:],
        np.maximum(
            np.abs(highs[1:] - closes[:-1]),
            np.abs(lows[1:] - closes[:-1]),
        )
    )
    atr = np.zeros(len(tr))
    atr[0] = tr[0]
    for i in range(1, len(tr)):
        atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period
    return atr


def _adx(highs, lows, closes, period=14) -> float:
    """Simplified ADX calculation."""
    if len(closes) < period * 2:
        return 0.0
    atr = _atr(highs, lows, closes, period)
    dm_plus = np.where(
        (highs[1:] - highs[:-1]) > (lows[:-1] - lows[1:]),
        np.maximum(highs[1:] - highs[:-1], 0), 0
    )
    dm_minus = np.where(
        (lows[:-1] - lows[1:]) > (highs[1:] - highs[:-1]),
        np.maximum(lows[:-1] - lows[1:], 0), 0
    )
    n = period
    di_plus = np.zeros(len(atr))
    di_minus = np.zeros(len(atr))
    di_plus[0] = dm_plus[0] / max(atr[0], 1e-10) * 100
    di_minus[0] = dm_minus[0] / max(atr[0], 1e-10) * 100
    for i in range(1, len(atr)):
        di_plus[i] = (di_plus[i-1] * (n-1) + dm_plus[min(i, len(dm_plus)-1)] / max(atr[i], 1e-10) * 100) / n
        di_minus[i] = (di_minus[i-1] * (n-1) + dm_minus[min(i, len(dm_minus)-1)] / max(atr[i], 1e-10) * 100) / n
    dx = np.abs(di_plus - di_minus) / np.maximum(di_plus + di_minus, 1e-10) * 100
    adx = np.zeros(len(dx))
    adx[0] = dx[0]
    for i in range(1, len(dx)):
        adx[i] = (adx[i-1] * (n-1) + dx[i]) / n
    return float(adx[-1])


def _bollinger(closes: np.ndarray, period=20, std_mult=2.0):
    if len(closes) < period:
        mid = closes[-1]
        return mid, mid, mid, 0.0
    window = closes[-period:]
    mid = float(np.mean(window))
    std = float(np.std(window))
    upper = mid + std_mult * std
    lower = mid - std_mult * std
    width_pct = (upper - lower) / mid * 100
    return upper, mid, lower, width_pct


def _keltner(highs, lows, closes, period=20, mult=1.5):
    atr = _atr(highs, lows, closes, period)
    ema = _ema(closes, period)
    upper = ema[-1] + mult * atr[-1]
    lower = ema[-1] - mult * atr[-1]
    return upper, lower


def detect_regime(candles: list[Candle], period: int = 50) -> RegimeResult:
    if len(candles) < period + 20:
        # Недостаточно данных
        last = candles[-1].close if candles else 1.0
        return RegimeResult(
            regime=Regime.RANGE, confidence=0.3, atr=0, atr_pct=0,
            adx=0, bb_width_pct=0, range_high=None, range_low=None,
            ema9=last, ema21=last, ema50=last, trend_direction=0,
            description="Недостаточно данных"
        )

    highs = np.array([c.high for c in candles])
    lows = np.array([c.low for c in candles])
    closes = np.array([c.close for c in candles])
    price = closes[-1]

    # ATR
    atr_arr = _atr(highs, lows, closes, 14)
    atr = float(atr_arr[-1])
    atr_pct = atr / price * 100

    # ADX
    adx = _adx(highs, lows, closes, 14)

    # Bollinger Bands
    bb_upper, bb_mid, bb_lower, bb_width = _bollinger(closes, 20)

    # Keltner Channel (для squeeze detection)
    kc_upper, kc_lower = _keltner(highs, lows, closes, 20, 1.5)
    squeeze = (bb_upper < kc_upper) and (bb_lower > kc_lower)

    # EMAs
    ema9 = float(_ema(closes, 9)[-1])
    ema21 = float(_ema(closes, 21)[-1])
    ema50 = float(_ema(closes, 50)[-1])

    # Тренд
    if ema9 > ema21 > ema50 and adx > 22:
        trend_direction = 1
    elif ema9 < ema21 < ema50 and adx > 22:
        trend_direction = -1
    else:
        trend_direction = 0

    # Диапазон за последние period свечей
    recent_high = float(np.max(highs[-period:]))
    recent_low = float(np.min(lows[-period:]))
    range_width_pct = (recent_high - recent_low) / price * 100

    # ATR falling (сжатие)
    atr_falling = all(atr_arr[-i] < atr_arr[-i-1] for i in range(1, 6)) if len(atr_arr) >= 6 else False

    # ── Классификация ───────────────────────────────────────────────────────
    if squeeze and atr_falling:
        regime = Regime.SQUEEZE
        confidence = 0.85
        desc = f"BB Squeeze + ATR падает. Ожидаем пробой. BB width={bb_width:.2f}%"

    elif adx > 25 and trend_direction != 0:
        regime = Regime.TREND
        confidence = min(0.5 + (adx - 25) / 50, 0.95)
        direction = "восходящий" if trend_direction == 1 else "нисходящий"
        desc = f"Тренд {direction}. ADX={adx:.1f}, EMA9>{'' if trend_direction==1 else '<'}EMA21>{'' if trend_direction==1 else '<'}EMA50"

    elif atr_pct > 0.8:
        regime = Regime.VOLATILE
        confidence = min(0.4 + atr_pct / 2, 0.9)
        desc = f"Высокая волатильность. ATR={atr_pct:.2f}% от цены"

    elif range_width_pct < 1.5 and adx < 22:
        regime = Regime.RANGE
        confidence = max(0.5, 1.0 - range_width_pct / 2)
        desc = f"Боковик [{recent_low:.2f}–{recent_high:.2f}]. Ширина {range_width_pct:.2f}%"

    else:
        # По умолчанию — RANGE с низкой уверенностью
        regime = Regime.RANGE
        confidence = 0.4
        desc = f"Неопределённый режим. ADX={adx:.1f}, ATR={atr_pct:.2f}%"

    return RegimeResult(
        regime=regime,
        confidence=confidence,
        atr=atr,
        atr_pct=atr_pct,
        adx=adx,
        bb_width_pct=bb_width,
        range_high=recent_high if regime == Regime.RANGE else None,
        range_low=recent_low if regime == Regime.RANGE else None,
        ema9=ema9,
        ema21=ema21,
        ema50=ema50,
        trend_direction=trend_direction,
        description=desc,
    )
