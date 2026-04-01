"""콘솔/파일 로그 알림 (Python logging 기반)"""
import logging

from app.strategies.base import Signal

logger = logging.getLogger("notifier")


def notify_signal(signal: Signal, exchange: str, symbol: str) -> None:
    """신호 발생 시 로그 출력"""
    msg = (
        f"[SIGNAL] {signal.signal_type.value} | {exchange}:{symbol} | "
        f"price={signal.price:.0f} | strategy={signal.strategy_name} | "
        f"strength={signal.signal_strength:.2f} | reason={signal.reason}"
    )
    if signal.signal_type.value in ("BUY", "SELL"):
        logger.info(msg)
    else:
        logger.debug(msg)


def notify_error(error: Exception, context: str = "") -> None:
    """에러 발생 시 로그 출력"""
    logger.error("[ERROR] %s — %s: %s", context, type(error).__name__, error)
