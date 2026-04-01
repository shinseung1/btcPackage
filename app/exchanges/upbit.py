"""업비트 거래소 어댑터.

공식 API: https://docs.upbit.com/kr
- Quotation API: 인증 불필요
- Exchange API: JWT 인증 필요 (주문/잔고)
"""
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx
import jwt

from app.enums import OrderSide, OrderType, Timeframe
from app.exchanges.base import BaseExchange, Candle, OrderRequest, OrderResult, Ticker
from app.utils.retry import with_retry

logger = logging.getLogger(__name__)

# 업비트 타임프레임 → API 경로/단위 매핑
_TIMEFRAME_MAP: dict[str, tuple[str, Optional[int]]] = {
    "1m":  ("minutes", 1),
    "5m":  ("minutes", 5),
    "15m": ("minutes", 15),
    "30m": ("minutes", 30),
    "1h":  ("minutes", 60),
    "4h":  ("minutes", 240),
    "1d":  ("days", None),
    "1w":  ("weeks", None),
}

_BASE_URL = "https://api.upbit.com/v1"


class UpbitExchange(BaseExchange):
    """업비트 거래소 어댑터 (REST API)"""

    def __init__(
        self,
        access_key: str = "",
        secret_key: str = "",
        timeout: float = 10.0,
    ) -> None:
        self._access_key = access_key
        self._secret_key = secret_key
        self._client = httpx.Client(
            base_url=_BASE_URL,
            timeout=timeout,
            headers={"Accept": "application/json"},
        )

    @property
    def exchange_id(self) -> str:
        return "upbit"

    def _auth_header(self, query_params: Optional[dict] = None) -> dict:
        """JWT 인증 헤더 생성 (Exchange API 전용)"""
        payload = {
            "access_key": self._access_key,
            "nonce": str(uuid.uuid4()),
        }
        if query_params:
            query_string = urlencode(query_params).encode()
            m = hashlib.sha512()
            m.update(query_string)
            payload["query_hash"] = m.hexdigest()
            payload["query_hash_alg"] = "SHA512"

        token = jwt.encode(payload, self._secret_key, algorithm="HS256")
        return {"Authorization": f"Bearer {token}"}

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=5.0, exceptions=(httpx.HTTPError,))
    def get_ticker(self, symbol: str) -> Ticker:
        """현재가 조회 (Quotation API — 인증 불필요)"""
        resp = self._client.get("/ticker", params={"markets": symbol})
        resp.raise_for_status()
        data = resp.json()[0]

        return Ticker(
            exchange=self.exchange_id,
            symbol=symbol,
            price=float(data["trade_price"]),
            volume_24h=float(data["acc_trade_volume_24h"]),
            timestamp=datetime.now(tz=timezone.utc),
        )

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=5.0, exceptions=(httpx.HTTPError,))
    def get_candles(
        self, symbol: str, timeframe: Timeframe, count: int = 200
    ) -> list[Candle]:
        """캔들 조회. 최신 → 과거 순서로 반환 후 시간 오름차순 정렬."""
        tf_str = timeframe.value if isinstance(timeframe, Timeframe) else timeframe
        if tf_str not in _TIMEFRAME_MAP:
            raise ValueError(f"Unsupported timeframe: {tf_str}")

        unit_type, unit_val = _TIMEFRAME_MAP[tf_str]
        if unit_type == "minutes":
            endpoint = f"/candles/minutes/{unit_val}"
        elif unit_type == "days":
            endpoint = "/candles/days"
        else:
            endpoint = "/candles/weeks"

        # 업비트 최대 200개 제한 — 필요 시 페이징 확장 가능
        params = {"market": symbol, "count": min(count, 200)}
        resp = self._client.get(endpoint, params=params)
        resp.raise_for_status()
        raw_candles = resp.json()

        candles = [
            Candle(
                exchange=self.exchange_id,
                symbol=symbol,
                timeframe=tf_str,
                open=float(c["opening_price"]),
                high=float(c["high_price"]),
                low=float(c["low_price"]),
                close=float(c["trade_price"]),
                volume=float(c["candle_acc_trade_volume"]),
                candle_time=datetime.fromisoformat(
                    c["candle_date_time_utc"].replace("T", " ")
                ).replace(tzinfo=timezone.utc),
            )
            for c in raw_candles
        ]
        # API는 최신 → 과거 순 반환 → 시간 오름차순으로 뒤집기
        candles.reverse()
        return candles

    @with_retry(max_attempts=3, min_wait=1.0, max_wait=5.0, exceptions=(httpx.HTTPError,))
    def get_balance(self) -> dict[str, float]:
        """잔고 조회 (Exchange API — 인증 필요)"""
        if not self._access_key:
            raise RuntimeError("Upbit API key is not configured")
        resp = self._client.get(
            "/accounts", headers=self._auth_header()
        )
        resp.raise_for_status()
        return {
            item["currency"]: float(item["balance"])
            for item in resp.json()
        }

    @with_retry(max_attempts=2, min_wait=1.0, max_wait=3.0, exceptions=(httpx.HTTPError,))
    def place_order(self, request: OrderRequest) -> OrderResult:
        """주문 실행 (Exchange API — 인증 필요)"""
        if not self._access_key:
            raise RuntimeError("Upbit API key is not configured")

        params: dict = {
            "market": request.symbol,
            "side": "bid" if request.side == OrderSide.BUY else "ask",
            "ord_type": "market" if request.order_type == OrderType.MARKET else "limit",
        }
        if request.order_type == OrderType.MARKET and request.side == OrderSide.BUY:
            # 업비트 시장가 매수 → price(KRW 금액) 사용
            params["price"] = str(request.quantity)
        else:
            params["volume"] = str(request.quantity)
            if request.price:
                params["price"] = str(request.price)

        resp = self._client.post(
            "/orders",
            json=params,
            headers=self._auth_header(params),
        )
        resp.raise_for_status()
        data = resp.json()

        return OrderResult(
            exchange_order_id=data["uuid"],
            symbol=request.symbol,
            side=request.side,
            order_type=request.order_type,
            quantity=float(data.get("volume") or request.quantity),
            price=float(data.get("price") or 0),
            status=data.get("state", "unknown"),
            raw=data,
        )

    def close(self) -> None:
        self._client.close()
