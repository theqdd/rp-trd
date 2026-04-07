"""WebSocket endpoint — стримит живые данные на фронтенд."""
import asyncio
import json
import logging
from fastapi import WebSocket, WebSocketDisconnect

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._connections.append(ws)
        log.info(f"WS connected. Total: {len(self._connections)}")

    def disconnect(self, ws: WebSocket):
        self._connections = [c for c in self._connections if c != ws]
        log.info(f"WS disconnected. Total: {len(self._connections)}")

    async def broadcast(self, event: dict):
        if not self._connections:
            return
        msg = json.dumps(event, default=str)
        dead = []
        for ws in self._connections[:]:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Держим соединение живым, принимаем ping
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                if data == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except asyncio.TimeoutError:
                await websocket.send_text(json.dumps({"type": "heartbeat"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket)
