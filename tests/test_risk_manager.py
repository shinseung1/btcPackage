"""리스크 매니저 테스트"""
import pytest

from app.enums import SignalType
from app.risk.manager import RiskConfig, RiskManager
from app.strategies.base import Signal


def make_signal(signal_type: SignalType, price: float = 50000.0) -> Signal:
    return Signal(
        strategy_name="test",
        signal_type=signal_type,
        price=price,
        reason="test",
        signal_strength=0.5,
    )


class TestRiskManager:
    @pytest.fixture
    def manager(self) -> RiskManager:
        return RiskManager(
            RiskConfig(
                max_buy_amount=100_000.0,
                stop_loss_pct=0.02,
                take_profit_pct=0.03,
                max_daily_loss=50_000.0,
            )
        )

    def test_hold_signal_blocked(self, manager):
        signal = make_signal(SignalType.HOLD)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert not result.allowed

    def test_buy_allowed_with_cash(self, manager):
        signal = make_signal(SignalType.BUY)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert result.allowed
        assert result.adjusted_amount == 100_000.0  # max_buy_amount

    def test_buy_limited_by_cash(self, manager):
        signal = make_signal(SignalType.BUY)
        result = manager.check(signal, available_cash=50_000.0)
        assert result.allowed
        assert result.adjusted_amount == 50_000.0  # cash가 더 적음

    def test_buy_blocked_no_cash(self, manager):
        signal = make_signal(SignalType.BUY)
        result = manager.check(signal, available_cash=0.0)
        assert not result.allowed

    def test_sell_blocked_without_position(self, manager):
        signal = make_signal(SignalType.SELL)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert not result.allowed

    def test_sell_allowed_with_position(self, manager):
        manager.on_position_opened()
        signal = make_signal(SignalType.SELL)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert result.allowed

    def test_duplicate_buy_blocked(self, manager):
        """포지션 보유 중 추가 매수 차단 (allow_add_position=False)"""
        manager.on_position_opened()
        signal = make_signal(SignalType.BUY)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert not result.allowed

    def test_daily_loss_limit(self, manager):
        """일 최대 손실 초과 시 모든 신호 차단"""
        # 손실 누적
        manager.on_position_opened()
        manager.on_position_closed(realized_pnl=-60_000.0)
        signal = make_signal(SignalType.BUY)
        result = manager.check(signal, available_cash=1_000_000.0)
        assert not result.allowed

    def test_stop_loss_price(self, manager):
        sl = manager.stop_loss_price(50_000.0)
        assert sl == pytest.approx(50_000.0 * 0.98)

    def test_take_profit_price(self, manager):
        tp = manager.take_profit_price(50_000.0)
        assert tp == pytest.approx(50_000.0 * 1.03)


class TestPaperWallet:
    """PaperWallet 통합 테스트"""

    def test_buy_and_sell_cycle(self):
        from app.execution.paper_wallet import PaperWallet
        wallet = PaperWallet(initial_cash=1_000_000.0, fee_rate=0.0)
        assert not wallet.has_position

        wallet.buy("KRW-BTC", price=50_000_000.0, amount_krw=100_000.0)
        assert wallet.has_position
        assert wallet.cash == pytest.approx(900_000.0)

        record = wallet.sell("KRW-BTC", price=55_000_000.0)
        assert not wallet.has_position
        assert record is not None
        assert record.realized_pnl > 0

    def test_stop_loss_trigger(self):
        from app.execution.paper_wallet import PaperWallet
        wallet = PaperWallet(initial_cash=1_000_000.0, fee_rate=0.0)
        wallet.buy(
            "KRW-BTC",
            price=50_000_000.0,
            amount_krw=100_000.0,
            stop_loss_price=49_000_000.0,
        )
        trigger = wallet.check_stop_loss_take_profit(48_000_000.0)
        assert trigger == "stop_loss"

    def test_take_profit_trigger(self):
        from app.execution.paper_wallet import PaperWallet
        wallet = PaperWallet(initial_cash=1_000_000.0, fee_rate=0.0)
        wallet.buy(
            "KRW-BTC",
            price=50_000_000.0,
            amount_krw=100_000.0,
            take_profit_price=52_000_000.0,
        )
        trigger = wallet.check_stop_loss_take_profit(53_000_000.0)
        assert trigger == "take_profit"
