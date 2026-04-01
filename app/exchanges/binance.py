"""바이낸스 거래소 어댑터 (Phase 3 확장 예정).

현재는 구조만 정의. 실제 구현은 Phase 3에서 추가.
"""
import logging
from datetime import datetime, timezone

import httpx

from app.enums import OrderSide, OrderType, Timeframe
from app.exchanges.base import BaseExchange, Candle, OrderRequest, OrderResult, Ticker
from app.utils.retry import with_retry

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.binance.com"

# 바이낸스 타임프레임 매핑
_TIMEFRAME_MAP = {
    "1m": "1m",
    "5m": "5m",
    "15m": "15m",
    "1h": "1h",
    "4h": "4h",
    "1d": "1d",
}


class BinanceExchange(BaseExchange):
    """바이낸스 현물 거래소 어댑터 (REST API)"""

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        timeout: float = 10.0,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._client = httpx.Client(
            base_url=_BASE_URL,
            timeout=timeout,
            headers={"X-MBX-APIKEY": api_key} if api_key else {},
        )

    @property
    def exchange_id(self) -> str:
        return "binance"

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=5.0, exceptions=(httpx.HTTPError,))
    def get_ticker(self, symbol: str) -> Ticker:
        # 바이낸스 심볼: BTC/USDT → BTCUSDT
        bsymbol = symbol.replace("/", "")
        resp = self._client.get("/api/v3/ticker/24hr", params={"symbol": bsymbol})
        resp.raise_for_status()
        data = resp.json()
        return Ticker(
            exchange=self.exchange_id,
            symbol=symbol,
            price=float(data["lastPrice"]),
            volume_24h=float(data["volume"]),
            timestamp=datetime.now(tz=timezone.utc),
        )

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=5.0, exceptions=(httpx.HTTPError,))
    def get_candles(
        self, symbol: str, timeframe: Timeframe, count: int = 200
    ) -> list[Candle]:
        tf_str = timeframe.value if isinstance(timeframe, Timeframe) else timeframe
        bsymbol = symbol.replace("/", "")
        resp = self._client.get(
            "/api/v3/klines",
            params={"symbol": bsymbol, "interval": tf_str, "limit": min(count, 1000)},
        )
        resp.raise_for_status()
        raw = resp.json()
        return [
            Candle(
                exchange=self.exchange_id,
                symbol=symbol,
                timeframe=tf_str,
                open=float(c[1]),
                high=float(c[2]),
                low=float(c[3]),
                close=float(c[4]),
                volume=float(c[5]),
                candle_time=datetime.fromtimestamp(c[0] / 1000, tz=timezone.utc),
            )
            for c in raw
        ]

    def place_order(self, request: OrderRequest) -> OrderResult:
        raise NotImplementedError("Binance order execution — Phase 3")

    def get_balance(self) -> dict[str, float]:
        raise NotImplementedError("Binance balance query — Phase 3")

    def close(self) -> None:
        self._client.close()
