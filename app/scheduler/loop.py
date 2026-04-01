"""폴링 루프 스케줄러.

지정된 간격으로 시세 조회 → 신호 감지 → 결과 기록을 반복.
"""
import logging
import signal as sys_signal
import time
from typing import Callable

logger = logging.getLogger(__name__)

_shutdown_requested = False


def _handle_shutdown(signum, frame) -> None:
    global _shutdown_requested
    logger.info("Shutdown signal received (%s) — finishing current cycle...", signum)
    _shutdown_requested = True


def setup_signal_handlers() -> None:
    """SIGINT / SIGTERM 핸들러 등록"""
    sys_signal.signal(sys_signal.SIGINT, _handle_shutdown)
    sys_signal.signal(sys_signal.SIGTERM, _handle_shutdown)


def run_loop(tick_fn: Callable[[], None], interval_sec: int = 10) -> None:
    """tick_fn을 interval_sec마다 반복 실행.

    Args:
        tick_fn: 매 사이클마다 실행할 함수 (예외 발생 시 로그 후 계속)
        interval_sec: 폴링 간격(초)
    """
    global _shutdown_requested
    _shutdown_requested = False
    setup_signal_handlers()

    logger.info("Starting polling loop (interval=%ds)", interval_sec)
    while not _shutdown_requested:
        start = time.monotonic()
        try:
            tick_fn()
        except Exception as e:
            logger.error("Error in tick: %s", e, exc_info=True)

        elapsed = time.monotonic() - start
        sleep_time = max(0.0, interval_sec - elapsed)
        if sleep_time > 0 and not _shutdown_requested:
            time.sleep(sleep_time)

    logger.info("Polling loop stopped gracefully")
