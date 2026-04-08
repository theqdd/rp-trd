import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.core.data_engine import DataEngine
from app.core.trader import Trader
from app.api.ws import websocket_endpoint, manager
from app.api.routes import market, portfolio, trades

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

engine: DataEngine = DataEngine()
trader: Trader = Trader(engine)
_trader_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _trader_task
    log.info("Starting RP-TRD backend...")

    await engine.start()
    engine.subscribe(manager.broadcast)
    trader.subscribe(manager.broadcast)
    _trader_task = asyncio.create_task(trader.start())

    # Spread alerts → Telegram
    async def _on_spread(alert):
        await trader.notifier.spread_alert(alert)
    engine.spread_detector._on_alert = _on_spread

    log.info("All systems go ✓")
    yield

    log.info("Shutting down...")
    if _trader_task:
        _trader_task.cancel()
    await trader.stop()
    await engine.stop()


app = FastAPI(title="RP-TRD API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(market.router)
app.include_router(portfolio.router)
app.include_router(trades.router)


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket_endpoint(websocket)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": "1.0.0",
        "trader_running": trader._running,
        "pairs": engine.bybit.name,
    }


@app.post("/api/control/stop")
async def emergency_stop():
    """Аварийный стоп — закрыть все позиции и остановить агента."""
    trader._running = False
    try:
        positions = await engine.bybit.get_positions()
        closed = 0
        for pos in positions:
            await engine.bybit.close_position(pos.symbol, pos)
            closed += 1
        await trader.notifier._send(f"🛑 <b>АВАРИЙНЫЙ СТОП</b>\nЗакрыто позиций: {closed}")
        return {"ok": True, "closed_positions": closed}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/control/resume")
async def resume_trader():
    """Возобновить работу агента."""
    global _trader_task
    if not trader._running:
        trader._running = True
        _trader_task = asyncio.create_task(trader.start())
    return {"ok": True}
