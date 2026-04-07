from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import String, Numeric, Boolean, Integer, Text, DateTime, ForeignKey
from datetime import datetime
from typing import Optional
from app.config import settings

engine = create_async_engine(settings.postgres_url, echo=False, pool_size=10)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exchange: Mapped[str] = mapped_column(String(20))
    symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[str] = mapped_column(String(10))       # long | short
    status: Mapped[str] = mapped_column(String(20), default="open")
    strategy: Mapped[str] = mapped_column(String(30))
    entry_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    exit_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    sl_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    tp_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    size_usdt: Mapped[Optional[float]] = mapped_column(Numeric(16, 4))
    leverage: Mapped[Optional[int]] = mapped_column(Integer)
    pnl_usdt: Mapped[Optional[float]] = mapped_column(Numeric(16, 4))
    pnl_pct: Mapped[Optional[float]] = mapped_column(Numeric(8, 4))
    exchange_order_id: Mapped[Optional[str]] = mapped_column(String(100))
    auto_executed: Mapped[bool] = mapped_column(Boolean, default=False)
    agent_reasoning: Mapped[Optional[str]] = mapped_column(Text)


class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    exchange: Mapped[str] = mapped_column(String(20))
    symbol: Mapped[str] = mapped_column(String(20))
    side: Mapped[str] = mapped_column(String(10))
    strategy: Mapped[str] = mapped_column(String(30))
    regime: Mapped[str] = mapped_column(String(20))
    entry_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    sl_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    tp_price: Mapped[Optional[float]] = mapped_column(Numeric(20, 8))
    size_usdt: Mapped[Optional[float]] = mapped_column(Numeric(16, 4))
    leverage: Mapped[Optional[int]] = mapped_column(Integer)
    rr_ratio: Mapped[Optional[float]] = mapped_column(Numeric(6, 2))
    confidence: Mapped[Optional[float]] = mapped_column(Numeric(4, 2))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    agent_reasoning: Mapped[Optional[str]] = mapped_column(Text)
    trade_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("trades.id"))


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    symbol: Mapped[str] = mapped_column(String(20))
    regime: Mapped[Optional[str]] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(20))   # SIGNAL | SKIP | ERROR | CONFIRM | REJECT
    reasoning: Mapped[Optional[str]] = mapped_column(Text)
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("signals.id"))


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
