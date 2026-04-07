from fastapi import APIRouter, Depends
from app.core.data_engine import DataEngine

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


def get_engine() -> DataEngine:
    from app.main import engine
    return engine


@router.get("/balances")
async def get_balances(engine: DataEngine = Depends(get_engine)):
    return await engine.get_balances()


@router.get("/positions")
async def get_positions(engine: DataEngine = Depends(get_engine)):
    raw = await engine.get_positions()
    result = {}
    for ex, positions in raw.items():
        result[ex] = [
            {
                "symbol": p.symbol,
                "side": p.side.value,
                "size": p.size,
                "size_usdt": p.size_usdt,
                "entry_price": p.entry_price,
                "mark_price": p.mark_price,
                "leverage": p.leverage,
                "unrealized_pnl": p.unrealized_pnl,
                "sl_price": p.sl_price,
                "tp_price": p.tp_price,
            }
            for p in positions
        ]
    return result


@router.get("/summary")
async def get_summary(engine: DataEngine = Depends(get_engine)):
    """Сводка по всем кошелькам для главной страницы."""
    balances = await engine.get_balances()
    positions = await engine.get_positions()

    total_balance = 0.0
    total_pnl = 0.0
    summary = {}

    for ex, coins in balances.items():
        ex_balance = sum(c["total"] for c in coins if c["currency"] == "USDT")
        ex_pnl = sum(c["pnl"] for c in coins if c["currency"] == "USDT")
        total_balance += ex_balance
        total_pnl += ex_pnl
        summary[ex] = {
            "balance_usdt": round(ex_balance, 2),
            "unrealized_pnl": round(ex_pnl, 2),
            "open_positions": len(positions.get(ex, [])),
        }

    summary["total"] = {
        "balance_usdt": round(total_balance, 2),
        "unrealized_pnl": round(total_pnl, 2),
        "open_positions": sum(len(p) for p in positions.values()),
    }

    return summary
