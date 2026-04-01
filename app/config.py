import logging
import os
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.enums import AppMode, ExchangeId, Timeframe


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── 앱 기본 ──────────────────────────────────────────────
    app_env: str = "local"
    app_mode: AppMode = AppMode.DETECT_ONLY

    # ── 거래소 ───────────────────────────────────────────────
    exchange: ExchangeId = ExchangeId.UPBIT
    symbol: str = "KRW-BTC"
    timeframe: Timeframe = Timeframe.M1

    # ── 수집 ─────────────────────────────────────────────────
    poll_interval_sec: int = 10
    lookback_candles: int = 200

    # ── 모의투자 ──────────────────────────────────────────────
    initial_cash: float = 1_000_000.0

    # ── 리스크 관리 ───────────────────────────────────────────
    max_buy_amount: float = 100_000.0
    stop_loss_pct: float = 0.02
    take_profit_pct: float = 0.03
    max_daily_loss: float = 50_000.0

    # ── API 키 ────────────────────────────────────────────────
    upbit_access_key: str = ""
    upbit_secret_key: str = ""
    binance_api_key: str = ""
    binance_api_secret: str = ""

    # ── 알림 ─────────────────────────────────────────────────
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # ── 로그 ─────────────────────────────────────────────────
    log_level: str = "INFO"
    log_file: str = "logs/btc_trader.log"

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        valid = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid:
            raise ValueError(f"log_level must be one of {valid}")
        return upper

    @property
    def is_live(self) -> bool:
        return self.app_mode == AppMode.LIVE_TRADE

    @property
    def numeric_log_level(self) -> int:
        return getattr(logging, self.log_level)


def get_settings() -> Settings:
    return Settings()


def setup_logging(settings: Settings) -> None:
    """콘솔 + 파일 핸들러 설정"""
    log_dir = Path(settings.log_file).parent
    log_dir.mkdir(parents=True, exist_ok=True)

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=settings.numeric_log_level,
        format=fmt,
        datefmt=datefmt,
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(settings.log_file, encoding="utf-8"),
        ],
    )
