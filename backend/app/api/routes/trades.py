from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from datetime import datetime, date, timedelta
from app.models.db import get_db, Trade, Signal, AgentLog

router = APIRouter(prefix="/api/trades", tags=["trades"])


@router.get("/")
async def list_trades(
    limit: int = Query(50, le=200),
    offset: int = 0,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Trade).order_by(desc(Trade.created_at)).offset(offset).limit(limit)
    if status:
        q = q.where(Trade.status == status)
    result = await db.execute(q)
    trades = result.scalars().all()
    return [_trade_dict(t) for t in trades]


@router.get("/stats/daily")
async def daily_stats(db: AsyncSession = Depends(get_db)):
    today = date.today()
    start = datetime.combine(today, datetime.min.time())

    # Trades today
    q = select(Trade).where(Trade.created_at >= start)
    result = await db.execute(q)
    trades = result.scalars().all()

    closed = [t for t in trades if t.status == "closed" and t.pnl_usdt is not None]
    wins = [t for t in closed if t.pnl_usdt > 0]
    losses = [t for t in closed if t.pnl_usdt <= 0]

    total_pnl = sum(t.pnl_usdt for t in closed)
    winrate = len(wins) / len(closed) * 100 if closed else 0

    # Consecutive losses
    sorted_closed = sorted(closed, key=lambda x: x.closed_at or x.created_at, reverse=True)
    consecutive_losses = 0
    for t in sorted_closed:
        if t.pnl_usdt <= 0:
            consecutive_losses += 1
        else:
            break

    return {
        "date": today.isoformat(),
        "trades_total": len(trades),
        "trades_closed": len(closed),
        "trades_open": len([t for t in trades if t.status == "open"]),
        "wins": len(wins),
        "losses": len(losses),
        "winrate_pct": round(winrate, 1),
        "pnl_usdt": round(total_pnl, 2),
        "avg_pnl_usdt": round(total_pnl / len(closed), 2) if closed else 0,
        "consecutive_losses": consecutive_losses,
        "best_trade": max((t.pnl_usdt for t in closed), default=0),
        "worst_trade": min((t.pnl_usdt for t in closed), default=0),
    }


@router.get("/stats/overview")
async def overview_stats(days: int = 7, db: AsyncSession = Depends(get_db)):
    since = datetime.utcnow() - timedelta(days=days)
    q = select(Trade).where(Trade.created_at >= since, Trade.status == "closed")
    result = await db.execute(q)
    trades = result.scalars().all()

    if not trades:
        return {"days": days, "total": 0, "winrate": 0, "pnl": 0}

    wins = [t for t in trades if (t.pnl_usdt or 0) > 0]
    total_pnl = sum((t.pnl_usdt or 0) for t in trades)

    # Group by strategy
    by_strategy: dict[str, dict] = {}
    for t in trades:
        s = t.strategy
        if s not in by_strategy:
            by_strategy[s] = {"count": 0, "pnl": 0, "wins": 0}
        by_strategy[s]["count"] += 1
        by_strategy[s]["pnl"] += t.pnl_usdt or 0
        if (t.pnl_usdt or 0) > 0:
            by_strategy[s]["wins"] += 1

    return {
        "days": days,
        "total": len(trades),
        "wins": len(wins),
        "winrate_pct": round(len(wins) / len(trades) * 100, 1),
        "pnl_usdt": round(total_pnl, 2),
        "avg_pnl": round(total_pnl / len(trades), 2),
        "by_strategy": {
            k: {
                "count": v["count"],
                "pnl": round(v["pnl"], 2),
                "winrate": round(v["wins"] / v["count"] * 100, 1),
            }
            for k, v in by_strategy.items()
        },
    }


@router.get("/agent-logs")
async def agent_logs(
    limit: int = Query(50, le=200),
    symbol: str | None = None,
    action: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(AgentLog).order_by(desc(AgentLog.created_at)).limit(limit)
    if symbol:
        q = q.where(AgentLog.symbol == symbol)
    if action:
        q = q.where(AgentLog.action == action)
    result = await db.execute(q)
    logs = result.scalars().all()
    return [
        {
            "id": l.id,
            "ts": l.created_at.isoformat(),
            "symbol": l.symbol,
            "regime": l.regime,
            "action": l.action,
            "reasoning": l.reasoning,
            "signal_id": l.signal_id,
        }
        for l in logs
    ]


@router.get("/signals")
async def list_signals(
    limit: int = Query(30, le=100),
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    q = select(Signal).order_by(desc(Signal.created_at)).limit(limit)
    if status:
        q = q.where(Signal.status == status)
    result = await db.execute(q)
    signals = result.scalars().all()
    return [
        {
            "id": s.id,
            "ts": s.created_at.isoformat(),
            "exchange": s.exchange,
            "symbol": s.symbol,
            "side": s.side,
            "strategy": s.strategy,
            "regime": s.regime,
            "entry": s.entry_price,
            "sl": s.sl_price,
            "tp": s.tp_price,
            "rr": s.rr_ratio,
            "size_usdt": s.size_usdt,
            "confidence": s.confidence,
            "status": s.status,
            "reasoning": s.agent_reasoning,
            "trade_id": s.trade_id,
        }
        for s in signals
    ]


def _trade_dict(t: Trade) -> dict:
    return {
        "id": t.id,
        "created_at": t.created_at.isoformat(),
        "closed_at": t.closed_at.isoformat() if t.closed_at else None,
        "exchange": t.exchange,
        "symbol": t.symbol,
        "side": t.side,
        "status": t.status,
        "strategy": t.strategy,
        "entry_price": t.entry_price,
        "exit_price": t.exit_price,
        "sl_price": t.sl_price,
        "tp_price": t.tp_price,
        "size_usdt": t.size_usdt,
        "leverage": t.leverage,
        "pnl_usdt": t.pnl_usdt,
        "pnl_pct": t.pnl_pct,
        "order_id": t.exchange_order_id,
        "auto_executed": t.auto_executed,
        "reasoning": t.agent_reasoning,
    }
