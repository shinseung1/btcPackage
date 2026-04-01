"""WebSocket 실시간 스트림 클라이언트 (Phase 2/3 구현 예정).

업비트 WebSocket: wss://api.upbit.com/websocket/v1
바이낸스 WebSocket: wss://stream.binance.com:9443/ws
"""
import asyncio
import json
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class UpbitWebSocketClient:
    """업비트 WebSocket 실시간 시세 수신 (Phase 2 구현 예정)"""

    def __init__(
        self,
        symbols: list[str],
        on_ticker: Optional[Callable] = None,
    ) -> None:
        self._symbols = symbols
        self._on_ticker = on_ticker
        self._running = False

    async def start(self) -> None:
        """WebSocket 연결 시작 — Phase 2에서 구현"""
        logger.info("WebSocket client not yet implemented (Phase 2)")
        raise NotImplementedError("WebSocket client — Phase 2")

    async def stop(self) -> None:
        self._running = False
