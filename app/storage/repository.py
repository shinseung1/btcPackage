"""데이터 저장소(Repository).

저장소 패턴으로 DB 접근을 캡슐화.
"""
import logging
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exchanges.base import Candle
from app.strategies.base import Signal
from app.storage.models import AuditLogModel, CandleModel, SignalModel

logger = logging.getLogger(__name__)


def save_candles(session: Session, candles: list[Candle]) -> int:
    """캔들 저장 (중복은 무시). 저장된 건수 반환."""
    saved = 0
    for c in candles:
        model = CandleModel(
            exchange=c.exchange,
            symbol=c.symbol,
            timeframe=c.timeframe,
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
            candle_time=c.candle_time,
        )
        try:
            session.add(model)
            session.flush()
            saved += 1
        except IntegrityError:
            # UniqueConstraint 위반 → 이미 존재하는 캔들
            session.rollback()
    session.commit()
    return saved


def save_signal(session: Session, signal: Signal, exchange: str, symbol: str) -> SignalModel:
    """신호 저장"""
    model = SignalModel(
        exchange=exchange,
        symbol=symbol,
        strategy_name=signal.strategy_name,
        signal_type=signal.signal_type.value,
        signal_strength=signal.signal_strength,
        price=signal.price,
        reason=signal.reason,
    )
    session.add(model)
    session.commit()
    return model


def save_audit_log(
    session: Session, run_type: str, message: str, level: str = "INFO"
) -> AuditLogModel:
    """감사 로그 저장"""
    model = AuditLogModel(run_type=run_type, message=message, level=level)
    session.add(model)
    session.commit()
    return model
