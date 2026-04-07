from dataclasses import dataclass
from typing import Optional
from enum import Enum


class OrderSide(str, Enum):
    LONG = "long"
    SHORT = "short"


class OrderStatus(str, Enum):
    OPEN = "open"
    FILLED = "filled"
    CANCELLED = "cancelled"
    PARTIAL = "partial"


@dataclass
class Candle:
    time: int       # unix ms
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class Ticker:
    exchange: str
    symbol: str
    bid: float
    ask: float
    last: float
    timestamp: int  # unix ms

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread_pct(self) -> float:
        return (self.ask - self.bid) / self.bid * 100


@dataclass
class Position:
    exchange: str
    symbol: str
    side: OrderSide
    size: float         # контракты
    size_usdt: float
    entry_price: float
    mark_price: float
    leverage: int
    unrealized_pnl: float
    sl_price: Optional[float] = None
    tp_price: Optional[float] = None
    order_id: Optional[str] = None


@dataclass
class Balance:
    exchange: str
    currency: str
    total: float
    available: float
    unrealized_pnl: float = 0.0


@dataclass
class OrderResult:
    order_id: str
    exchange: str
    symbol: str
    side: OrderSide
    status: OrderStatus
    entry_price: float
    size_usdt: float
    leverage: int


class BaseExchange:
    name: str = "base"

    async def get_balance(self) -> list[Balance]:
        raise NotImplementedError

    async def get_positions(self) -> list[Position]:
        raise NotImplementedError

    async def get_candles(self, symbol: str, interval: str, limit: int = 200) -> list[Candle]:
        raise NotImplementedError

    async def get_ticker(self, symbol: str) -> Ticker:
        raise NotImplementedError

    async def place_order(
        self,
        symbol: str,
        side: OrderSide,
        size_usdt: float,
        leverage: int,
        entry_price: Optional[float],
        sl_price: Optional[float],
        tp_price: Optional[float],
    ) -> OrderResult:
        raise NotImplementedError

    async def close_position(self, symbol: str, position: Position) -> bool:
        raise NotImplementedError
