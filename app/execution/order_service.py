"""주문 실행 서비스.

AppMode에 따라 DETECT_ONLY / PAPER_TRADE / LIVE_TRADE 분기.
"""
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.enums import AppMode, OrderSide, OrderStatus, OrderType, SignalType
from app.exchanges.base import BaseExchange, OrderRequest
from app.execution.paper_wallet import PaperWallet
from app.risk.manager import RiskCheckResult, RiskManager
from app.storage.models import OrderModel
from app.strategies.base import Signal

logger = logging.getLogger(__name__)


class OrderService:
    """모드별 주문 처리 통합 서비스"""

    def __init__(
        self,
        mode: AppMode,
        exchange: BaseExchange,
        risk_manager: RiskManager,
        paper_wallet: PaperWallet | None = None,
        session: Session | None = None,
    ) -> None:
        self._mode = mode
        self._exchange = exchange
        self._risk = risk_manager
        self._wallet = paper_wallet
        self._session = session

    def process_signal(
        self, signal: Signal, symbol: str, available_cash: float
    ) -> None:
        """신호를 받아 모드에 따라 처리"""
        if signal.signal_type == SignalType.HOLD:
            return

        risk_result = self._risk.check(signal, available_cash)
        if not risk_result.allowed:
            logger.debug("[OrderService] Risk blocked: %s", risk_result.reason)
            return

        if self._mode == AppMode.DETECT_ONLY:
            self._handle_detect_only(signal, symbol)
        elif self._mode == AppMode.PAPER_TRADE:
            self._handle_paper_trade(signal, symbol, risk_result)
        elif self._mode == AppMode.LIVE_TRADE:
            self._handle_live_trade(signal, symbol, risk_result)

    def _handle_detect_only(self, signal: Signal, symbol: str) -> None:
        logger.info(
            "[DETECT_ONLY] %s signal @ %.0f — %s (strength=%.2f)",
            signal.signal_type.value, signal.price, signal.reason, signal.signal_strength,
        )
        self._save_order_log(signal, symbol, OrderStatus.PENDING, "DETECT_ONLY mode")

    def _handle_paper_trade(
        self, signal: Signal, symbol: str, risk: RiskCheckResult
    ) -> None:
        if self._wallet is None:
            logger.error("[OrderService] PaperWallet not configured")
            return

        if signal.signal_type == SignalType.BUY:
            sl = self._risk.stop_loss_price(signal.price)
            tp = self._risk.take_profit_price(signal.price)
            record = self._wallet.buy(
                symbol, signal.price, risk.adjusted_amount, sl, tp
            )
            if record:
                self._risk.on_position_opened()
                self._save_order_log(signal, symbol, OrderStatus.FILLED, "Paper trade BUY")

        elif signal.signal_type == SignalType.SELL:
            record = self._wallet.sell(symbol, signal.price)
            if record:
                self._risk.on_position_closed(record.realized_pnl)
                self._save_order_log(signal, symbol, OrderStatus.FILLED, "Paper trade SELL")

    def _handle_live_trade(
        self, signal: Signal, symbol: str, risk: RiskCheckResult
    ) -> None:
        """실거래 주문 — 반드시 LIVE_TRADE 모드에서만 호출됨"""
        logger.warning("[OrderService] LIVE_TRADE mode — placing real order!")
        side = OrderSide.BUY if signal.signal_type == SignalType.BUY else OrderSide.SELL
        request = OrderRequest(
            symbol=symbol,
            side=side,
            order_type=OrderType.MARKET,
            quantity=risk.adjusted_amount,
        )
        try:
            result = self._exchange.place_order(request)
            logger.info("[LIVE_TRADE] Order placed: %s", result.exchange_order_id)
            self._save_order_log(signal, symbol, OrderStatus.FILLED, f"Live order: {result.exchange_order_id}")
        except Exception as e:
            logger.error("[LIVE_TRADE] Order failed: %s", e)
            self._save_order_log(signal, symbol, OrderStatus.FAILED, str(e))

    def _save_order_log(
        self,
        signal: Signal,
        symbol: str,
        status: OrderStatus,
        note: str,
    ) -> None:
        if self._session is None:
            return
        model = OrderModel(
            exchange=self._exchange.exchange_id,
            symbol=symbol,
            mode=self._mode.value,
            side=signal.signal_type.value,
            order_type=OrderType.MARKET.value,
            quantity=0.0,
            price=signal.price,
            status=status.value,
            error_message=note,
        )
        self._session.add(model)
        self._session.commit()
