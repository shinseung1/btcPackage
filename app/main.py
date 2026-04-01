"""비트코인 자동 매매 감지 프로그램 — 메인 진입점.

실행 흐름:
  1. 환경변수 로드 및 설정 초기화
  2. 로깅 설정
  3. 거래소 클라이언트 초기화
  4. DB 초기화
  5. 전략/리스크 매니저/주문 서비스 초기화
  6. 폴링 루프 시작
     └─ 캔들 조회 → 지표 계산 → 신호 감지 → 리스크 검증 → 처리 → 저장

종료:
  Ctrl+C 또는 SIGTERM 수신 시 안전하게 종료
"""
import logging

from app.config import get_settings, setup_logging
from app.enums import AppMode, ExchangeId
from app.exchanges.upbit import UpbitExchange
from app.exchanges.binance import BinanceExchange
from app.exchanges.base import BaseExchange
from app.marketdata.fetcher import fetch_candles_df
from app.notifier.logger_notifier import notify_signal, notify_error
from app.notifier.telegram_notifier import TelegramNotifier
from app.risk.manager import RiskManager, RiskConfig
from app.execution.paper_wallet import PaperWallet
from app.execution.order_service import OrderService
from app.scheduler.loop import run_loop
from app.storage.sqlite import init_db, get_session
from app.storage.repository import save_candles, save_signal, save_audit_log
from app.strategies.base import BaseStrategy, Signal
from app.strategies.ma_cross import MACrossStrategy
from app.strategies.rsi import RSIStrategy
from app.exchanges.base import Candle

logger = logging.getLogger(__name__)


def build_exchange(settings) -> BaseExchange:
    """설정에 따라 거래소 어댑터 생성"""
    if settings.exchange == ExchangeId.UPBIT:
        return UpbitExchange(
            access_key=settings.upbit_access_key,
            secret_key=settings.upbit_secret_key,
        )
    elif settings.exchange == ExchangeId.BINANCE:
        return BinanceExchange(
            api_key=settings.binance_api_key,
            api_secret=settings.binance_api_secret,
        )
    raise ValueError(f"Unsupported exchange: {settings.exchange}")


def main() -> None:
    # ── 1. 설정 및 로깅 초기화 ──────────────────────────────────────
    settings = get_settings()
    setup_logging(settings)

    logger.info("=" * 60)
    logger.info("BTC Trading Detector starting")
    logger.info("  exchange  : %s", settings.exchange.value)
    logger.info("  symbol    : %s", settings.symbol)
    logger.info("  timeframe : %s", settings.timeframe.value)
    logger.info("  mode      : %s", settings.app_mode.value)
    logger.info("  interval  : %ds", settings.poll_interval_sec)
    logger.info("=" * 60)

    if settings.app_mode == AppMode.LIVE_TRADE:
        logger.warning("⚠️  LIVE_TRADE mode is active — real orders will be placed!")

    # ── 2. 거래소 클라이언트 ────────────────────────────────────────
    exchange = build_exchange(settings)

    # ── 3. DB 초기화 ────────────────────────────────────────────────
    init_db()

    # ── 4. 전략 설정 ────────────────────────────────────────────────
    strategies: list[BaseStrategy] = [
        MACrossStrategy(short_period=5, long_period=20),
        RSIStrategy(period=14, oversold=30, overbought=70),
    ]

    # ── 5. 리스크 매니저 ────────────────────────────────────────────
    risk_manager = RiskManager(
        RiskConfig(
            max_buy_amount=settings.max_buy_amount,
            stop_loss_pct=settings.stop_loss_pct,
            take_profit_pct=settings.take_profit_pct,
            max_daily_loss=settings.max_daily_loss,
        )
    )

    # ── 6. 모의투자 지갑 (PAPER_TRADE 모드 전용) ────────────────────
    paper_wallet = PaperWallet(initial_cash=settings.initial_cash)

    # ── 7. Telegram 알림 (선택) ──────────────────────────────────────
    telegram: TelegramNotifier | None = None
    if settings.telegram_bot_token and settings.telegram_chat_id:
        telegram = TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id)
        logger.info("Telegram notifications enabled")

    # ── 8. 주문 서비스 ──────────────────────────────────────────────
    session = get_session()
    order_service = OrderService(
        mode=settings.app_mode,
        exchange=exchange,
        risk_manager=risk_manager,
        paper_wallet=paper_wallet,
        session=session,
    )

    # ── 9. 메인 루프 틱 함수 ────────────────────────────────────────
    def tick() -> None:
        """매 폴링 주기 실행 로직"""
        try:
            # 캔들 데이터 조회
            df = fetch_candles_df(
                exchange, settings.symbol, settings.timeframe, settings.lookback_candles
            )
            if df.empty:
                logger.warning("No candle data — skipping this tick")
                return

            current_price = float(df["close"].iloc[-1])
            logger.debug("Current price: %.0f KRW", current_price)

            # 캔들 DB 저장
            candles_to_save = [
                Candle(
                    exchange=exchange.exchange_id,
                    symbol=settings.symbol,
                    timeframe=settings.timeframe.value,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=float(row["volume"]),
                    candle_time=idx,
                )
                for idx, row in df.iterrows()
            ]
            saved_count = save_candles(session, candles_to_save)
            if saved_count > 0:
                logger.debug("Saved %d new candles", saved_count)

            # PAPER_TRADE: 손절/익절 체크
            if settings.app_mode == AppMode.PAPER_TRADE and paper_wallet.has_position:
                trigger = paper_wallet.check_stop_loss_take_profit(current_price)
                if trigger:
                    record = paper_wallet.sell(settings.symbol, current_price)
                    if record:
                        risk_manager.on_position_closed(record.realized_pnl)
                        summary = paper_wallet.summary(current_price)
                        logger.info(
                            "[PAPER] %s triggered — pnl=%.0f, portfolio=%.0f",
                            trigger.upper(), record.realized_pnl, summary["portfolio_value"],
                        )
                    return  # 이번 틱은 SL/TP로 처리 완료

            # 전략별 신호 감지
            for strategy in strategies:
                try:
                    signal: Signal = strategy.evaluate(df)

                    # 신호 DB 저장 (HOLD 제외)
                    if signal.is_actionable:
                        notify_signal(signal, exchange.exchange_id, settings.symbol)
                        save_signal(session, signal, exchange.exchange_id, settings.symbol)

                        if telegram:
                            telegram.notify_signal(signal, exchange.exchange_id, settings.symbol)

                        # 리스크 검증 → 주문 처리
                        available_cash = (
                            paper_wallet.cash
                            if settings.app_mode == AppMode.PAPER_TRADE
                            else settings.initial_cash
                        )
                        order_service.process_signal(signal, settings.symbol, available_cash)

                except Exception as e:
                    logger.error("Strategy %s failed: %s", strategy.name, e, exc_info=True)
                    notify_error(e, context=strategy.name)

            # PAPER_TRADE 포트폴리오 상태 출력
            if settings.app_mode == AppMode.PAPER_TRADE:
                summary = paper_wallet.summary(current_price)
                logger.info(
                    "[PAPER] portfolio=%.0f | cash=%.0f | pnl=%.0f | trades=%d",
                    summary["portfolio_value"],
                    summary["cash"],
                    summary["total_realized_pnl"],
                    summary["trade_count"],
                )

        except Exception as e:
            logger.error("Tick error: %s", e, exc_info=True)
            save_audit_log(session, "tick_error", str(e), "ERROR")

    # ── 10. 폴링 루프 시작 ──────────────────────────────────────────
    try:
        run_loop(tick, interval_sec=settings.poll_interval_sec)
    finally:
        logger.info("Cleaning up resources...")
        session.close()
        if hasattr(exchange, "close"):
            exchange.close()
        logger.info("BTC Trading Detector stopped")


if __name__ == "__main__":
    main()
