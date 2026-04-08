import hashlib
import hmac
import time
import httpx
import logging
from typing import Optional
from app.exchanges.base import (
    BaseExchange, Balance, Position, Candle, Ticker,
    OrderSide, OrderStatus, OrderResult
)
from app.config import settings

log = logging.getLogger(__name__)

MEXC_BASE = "https://contract.mexc.com"


def _mexc_sym(symbol: str) -> str:
    """ETHUSDT → ETH_USDT (MEXC futures format)."""
    return settings.mexc_symbol_map.get(symbol, symbol)

INTERVAL_MAP = {
    "1m": "Min1", "5m": "Min5", "15m": "Min15",
    "1h": "Hour1", "4h": "Hour4", "1d": "Day1"
}


class MexcExchange(BaseExchange):
    name = "mexc"

    def __init__(self):
        self._key = settings.mexc_api_key
        self._secret = settings.mexc_api_secret
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=MEXC_BASE,
                timeout=10.0,
                headers={"Content-Type": "application/json"},
            )
        return self._client

    def _sign(self, params: str) -> tuple[str, str]:
        ts = str(int(time.time() * 1000))
        payload = self._key + ts + params
        sig = hmac.new(self._secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return ts, sig

    def _auth_headers(self, params: str = "") -> dict:
        ts, sig = self._sign(params)
        return {
            "ApiKey": self._key,
            "Request-Time": ts,
            "Signature": sig,
        }

    async def _get(self, path: str, params: dict = None, auth: bool = False) -> dict:
        qs = "&".join(f"{k}={v}" for k, v in (params or {}).items())
        headers = self._auth_headers(qs) if auth else {}
        url = f"{path}?{qs}" if qs else path
        r = await self.client.get(url, headers=headers)
        r.raise_for_status()
        data = r.json()
        if not data.get("success", True):
            raise RuntimeError(f"MEXC error: {data.get('message')}")
        return data.get("data", data)

    async def _post(self, path: str, body: dict) -> dict:
        import json
        payload = json.dumps(body, separators=(",", ":"))
        headers = self._auth_headers(payload)
        r = await self.client.post(path, content=payload, headers=headers)
        r.raise_for_status()
        data = r.json()
        if not data.get("success", True):
            raise RuntimeError(f"MEXC error: {data.get('message')}")
        return data.get("data", data)

    # ── Public ────────────────────────────────────────────────────────────────

    async def get_candles(self, symbol: str, interval: str = "5m", limit: int = 200) -> list[Candle]:
        iv = INTERVAL_MAP.get(interval, "Min5")
        data = await self._get("/api/v1/contract/kline/" + _mexc_sym(symbol), {
            "interval": iv, "limit": limit
        })
        candles = []
        times = data.get("time", [])
        opens = data.get("open", [])
        highs = data.get("high", [])
        lows = data.get("low", [])
        closes = data.get("close", [])
        vols = data.get("vol", [])
        for i in range(len(times)):
            candles.append(Candle(
                time=int(times[i]) * 1000,
                open=float(opens[i]),
                high=float(highs[i]),
                low=float(lows[i]),
                close=float(closes[i]),
                volume=float(vols[i]),
            ))
        return candles

    async def get_ticker(self, symbol: str) -> Ticker:
        data = await self._get(f"/api/v1/contract/ticker", {"symbol": _mexc_sym(symbol)})
        return Ticker(
            exchange="mexc",
            symbol=symbol,
            bid=float(data["bid1"]),
            ask=float(data["ask1"]),
            last=float(data["lastPrice"]),
            timestamp=int(time.time() * 1000),
        )

    # ── Private ───────────────────────────────────────────────────────────────

    async def get_balance(self) -> list[Balance]:
        data = await self._get("/api/v1/private/account/assets", auth=True)
        balances = []
        for asset in (data if isinstance(data, list) else []):
            if float(asset.get("equity", 0)) > 0:
                balances.append(Balance(
                    exchange="mexc",
                    currency=asset["currency"],
                    total=float(asset["equity"]),
                    available=float(asset["availableBalance"]),
                    unrealized_pnl=float(asset.get("unrealized", 0)),
                ))
        return balances

    async def get_positions(self) -> list[Position]:
        data = await self._get("/api/v1/private/position/open_positions", auth=True)
        positions = []
        for p in (data if isinstance(data, list) else []):
            size = float(p.get("vol", 0))
            if size == 0:
                continue
            positions.append(Position(
                exchange="mexc",
                symbol=p["symbol"],
                side=OrderSide.LONG if p["positionType"] == 1 else OrderSide.SHORT,
                size=size,
                size_usdt=float(p.get("value", 0)),
                entry_price=float(p["openAvgPrice"]),
                mark_price=float(p.get("markPrice", p["openAvgPrice"])),
                leverage=int(p["leverage"]),
                unrealized_pnl=float(p.get("unrealisedPnl", 0)),
            ))
        return positions

    async def place_order(
        self,
        symbol: str,
        side: OrderSide,
        size_usdt: float,
        leverage: int,
        entry_price: Optional[float] = None,
        sl_price: Optional[float] = None,
        tp_price: Optional[float] = None,
    ) -> OrderResult:
        ticker = await self.get_ticker(symbol)
        price = entry_price or ticker.last
        qty_usd = size_usdt * leverage
        vol = max(1, int(qty_usd / price))

        # 1=open long, 2=close short, 3=open short, 4=close long
        open_type = 1 if side == OrderSide.LONG else 3
        order_type = 1 if entry_price else 5  # 1=limit, 5=market

        body: dict = {
            "symbol": symbol,
            "side": open_type,
            "orderType": order_type,
            "vol": vol,
            "leverage": leverage,
            "openType": 1,  # isolated
        }
        if entry_price:
            body["price"] = round(entry_price, 4)
        if sl_price:
            body["stopLossPrice"] = round(sl_price, 4)
        if tp_price:
            body["takeProfitPrice"] = round(tp_price, 4)

        result = await self._post("/api/v1/private/order/submit", body)
        log.info(f"MEXC order placed: {result}")

        return OrderResult(
            order_id=str(result.get("orderId", "")),
            exchange="mexc",
            symbol=symbol,
            side=side,
            status=OrderStatus.OPEN,
            entry_price=price,
            size_usdt=size_usdt,
            leverage=leverage,
        )

    async def close_position(self, symbol: str, position: Position) -> bool:
        close_type = 4 if position.side == OrderSide.LONG else 2
        await self._post("/api/v1/private/order/submit", {
            "symbol": symbol,
            "side": close_type,
            "orderType": 5,   # market
            "vol": int(position.size),
            "leverage": position.leverage,
            "openType": 1,
        })
        return True

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
