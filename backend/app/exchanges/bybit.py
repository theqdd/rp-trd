import hashlib
import hmac
import time
import httpx
import asyncio
import logging
from typing import Optional
from app.exchanges.base import (
    BaseExchange, Balance, Position, Candle, Ticker,
    OrderSide, OrderStatus, OrderResult
)
from app.config import settings

log = logging.getLogger(__name__)

BYBIT_MAIN = "https://api.bybit.com"
BYBIT_TEST = "https://api-testnet.bybit.com"

INTERVAL_MAP = {
    "1m": "1", "5m": "5", "15m": "15", "1h": "60", "4h": "240", "1d": "D"
}


class BybitExchange(BaseExchange):
    name = "bybit"

    def __init__(self):
        self._base = BYBIT_TEST if settings.bybit_testnet else BYBIT_MAIN
        # Public market data всегда с mainnet (testnet не имеет всех пар и истории)
        self._public_base = BYBIT_MAIN
        self._key = settings.bybit_api_key
        self._secret = settings.bybit_api_secret
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self._base,
                timeout=10.0,
                headers={"Content-Type": "application/json"},
            )
        return self._client

    @property
    def public_client(self) -> httpx.AsyncClient:
        """Отдельный клиент для публичных запросов (mainnet, без аутентификации)."""
        if not hasattr(self, "_pub_client") or self._pub_client.is_closed:  # type: ignore
            self._pub_client = httpx.AsyncClient(
                base_url=self._public_base,
                timeout=10.0,
            )
        return self._pub_client

    def _sign(self, params: str, ts: str) -> str:
        payload = ts + self._key + "5000" + params
        return hmac.new(self._secret.encode(), payload.encode(), hashlib.sha256).hexdigest()

    def _auth_headers(self, params: str = "") -> dict:
        ts = str(int(time.time() * 1000))
        return {
            "X-BAPI-API-KEY": self._key,
            "X-BAPI-TIMESTAMP": ts,
            "X-BAPI-RECV-WINDOW": "5000",
            "X-BAPI-SIGN": self._sign(params, ts),
        }

    async def _get(self, path: str, params: dict = None, auth: bool = False) -> dict:
        qs = "&".join(f"{k}={v}" for k, v in (params or {}).items())
        headers = self._auth_headers(qs) if auth else {}
        url = f"{path}?{qs}" if qs else path
        r = await self.client.get(url, headers=headers)
        r.raise_for_status()
        data = r.json()
        if data.get("retCode", 0) != 0:
            raise RuntimeError(f"Bybit error {data['retCode']}: {data.get('retMsg')}")
        return data["result"]

    async def _post(self, path: str, body: dict) -> dict:
        import json
        payload = json.dumps(body, separators=(",", ":"))
        headers = self._auth_headers(payload)
        r = await self.client.post(path, content=payload, headers=headers)
        r.raise_for_status()
        data = r.json()
        if data.get("retCode", 0) != 0:
            raise RuntimeError(f"Bybit error {data['retCode']}: {data.get('retMsg')}")
        return data["result"]

    # ── Public ────────────────────────────────────────────────────────────────

    async def get_candles(self, symbol: str, interval: str = "5m", limit: int = 200) -> list[Candle]:
        iv = INTERVAL_MAP.get(interval, "5")
        qs = f"category=linear&symbol={symbol}&interval={iv}&limit={limit}"
        # Всегда mainnet для публичных данных
        r = await self.public_client.get(f"/v5/market/kline?{qs}")
        r.raise_for_status()
        data = r.json()
        if data.get("retCode", 0) != 0:
            raise RuntimeError(f"Bybit candles error: {data.get('retMsg')}")
        result = data["result"]
        candles = []
        for row in reversed(result["list"]):
            candles.append(Candle(
                time=int(row[0]),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
            ))
        return candles

    async def get_ticker(self, symbol: str) -> Ticker:
        qs = f"category=linear&symbol={symbol}"
        r = await self.public_client.get(f"/v5/market/tickers?{qs}")
        r.raise_for_status()
        data = r.json()
        result = data["result"]
        t = result["list"][0]
        return Ticker(
            exchange="bybit",
            symbol=symbol,
            bid=float(t["bid1Price"]),
            ask=float(t["ask1Price"]),
            last=float(t["lastPrice"]),
            timestamp=int(time.time() * 1000),
        )

    # ── Private ───────────────────────────────────────────────────────────────

    async def get_balance(self) -> list[Balance]:
        result = await self._get("/v5/account/wallet-balance",
                                 {"accountType": "UNIFIED"}, auth=True)
        balances = []
        for acc in result.get("list", []):
            for coin in acc.get("coin", []):
                if float(coin.get("walletBalance", 0)) > 0:
                    balances.append(Balance(
                        exchange="bybit",
                        currency=coin["coin"],
                        total=float(coin["walletBalance"]),
                        available=float(coin["availableToWithdraw"]),
                        unrealized_pnl=float(coin.get("unrealisedPnl", 0)),
                    ))
        return balances

    async def get_positions(self) -> list[Position]:
        result = await self._get("/v5/position/list",
                                 {"category": "linear", "settleCoin": "USDT"}, auth=True)
        positions = []
        for p in result.get("list", []):
            size = float(p.get("size", 0))
            if size == 0:
                continue
            positions.append(Position(
                exchange="bybit",
                symbol=p["symbol"],
                side=OrderSide.LONG if p["side"] == "Buy" else OrderSide.SHORT,
                size=size,
                size_usdt=float(p.get("positionValue", 0)),
                entry_price=float(p["avgPrice"]),
                mark_price=float(p["markPrice"]),
                leverage=int(p["leverage"]),
                unrealized_pnl=float(p["unrealisedPnl"]),
                sl_price=float(p["stopLoss"]) if p.get("stopLoss") else None,
                tp_price=float(p["takeProfit"]) if p.get("takeProfit") else None,
                order_id=p.get("orderId"),
            ))
        return positions

    async def set_leverage(self, symbol: str, leverage: int):
        await self._post("/v5/position/set-leverage", {
            "category": "linear",
            "symbol": symbol,
            "buyLeverage": str(leverage),
            "sellLeverage": str(leverage),
        })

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
        # Получить текущую цену для расчёта размера
        ticker = await self.get_ticker(symbol)
        price = entry_price or ticker.last

        # Установить плечо
        try:
            await self.set_leverage(symbol, leverage)
        except Exception as e:
            log.warning(f"set_leverage warning: {e}")

        # Рассчитать qty (в контрактах)
        qty_usd = size_usdt * leverage
        qty = round(qty_usd / price, 3)

        bybit_side = "Buy" if side == OrderSide.LONG else "Sell"
        order_type = "Limit" if entry_price else "Market"

        body: dict = {
            "category": "linear",
            "symbol": symbol,
            "side": bybit_side,
            "orderType": order_type,
            "qty": str(qty),
            "timeInForce": "GTC",
            "positionIdx": 0,  # one-way mode
        }
        if entry_price:
            body["price"] = str(round(entry_price, 4))
        if sl_price:
            body["stopLoss"] = str(round(sl_price, 4))
        if tp_price:
            body["takeProfit"] = str(round(tp_price, 4))

        result = await self._post("/v5/order/create", body)
        log.info(f"Bybit order placed: {result}")

        return OrderResult(
            order_id=result["orderId"],
            exchange="bybit",
            symbol=symbol,
            side=side,
            status=OrderStatus.OPEN,
            entry_price=price,
            size_usdt=size_usdt,
            leverage=leverage,
        )

    async def close_position(self, symbol: str, position: Position) -> bool:
        close_side = "Sell" if position.side == OrderSide.LONG else "Buy"
        await self._post("/v5/order/create", {
            "category": "linear",
            "symbol": symbol,
            "side": close_side,
            "orderType": "Market",
            "qty": str(position.size),
            "timeInForce": "IOC",
            "reduceOnly": True,
            "positionIdx": 0,
        })
        return True

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
