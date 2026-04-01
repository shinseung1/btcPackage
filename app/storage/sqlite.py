"""SQLite 데이터베이스 연결 관리.

SQLAlchemy 2.x 동기 엔진 사용.
"""
import logging
from pathlib import Path

from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session

from app.storage.models import Base

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionFactory: sessionmaker | None = None


def init_db(db_path: str = "data/btc_trader.db") -> Engine:
    """DB 초기화 및 테이블 생성"""
    global _engine, _SessionFactory

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    Base.metadata.create_all(_engine)
    _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False)
    logger.info("SQLite DB initialized: %s", db_path)
    return _engine


def get_session() -> Session:
    """새 DB 세션 반환 (호출자가 close() 책임)"""
    if _SessionFactory is None:
        raise RuntimeError("DB not initialized — call init_db() first")
    return _SessionFactory()
