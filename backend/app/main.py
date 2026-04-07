import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from app.core.data_engine import DataEngine
from app.core.trader import Trader
from app.api.ws import websocket_endpoint, manager
from app.api.routes import market, portfolio

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger(__name__)

# Глобальные синглтоны (доступны через Depends)
engine: DataEngine = DataEngine()
trader: Trader = Trader(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting RP-TRD backend...")

    # Стартуем Data Engine
    await engine.start()

    # Подписываем WebSocket на события Data Engine и Trader
    engine.subscribe(manager.broadcast)
    trader.subscribe(manager.broadcast)

    # Запускаем торговый цикл в фоне
    trader_task = asyncio.create_task(trader.start())

    log.info("All systems go")
    yield

    log.info("Shutting down...")
    trader_task.cancel()
    await trader.stop()
    await engine.stop()


app = FastAPI(
    title="RP-TRD API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(market.router)
app.include_router(portfolio.router)


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket_endpoint(websocket)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/agent/logs")
async def agent_logs():
    """Последние 50 логов агента (из памяти)."""
    # TODO: подключить к БД
    return []
