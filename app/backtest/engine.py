"""백테스트 엔진 (Phase 2 구현 예정).

과거 캔들 데이터로 전략 성과를 시뮬레이션.
"""
import logging
from dataclasses import dataclass, field

import pandas as pd

from app.strategies.base import BaseStrategy
from app.execution.paper_wallet import PaperWallet
from app.risk.manager import RiskManager, RiskConfig

logger = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    strategy_name: str
    total_return_pct: float
    win_rate: float
    trade_count: int
    max_drawdown_pct: float
    final_portfolio_value: float
    trades: list = field(default_factory=list)


class BacktestEngine:
    """과거 데이터 기반 백테스트 엔진 (Phase 2 구현 예정)"""

    def __init__(
        self,
        strategy: BaseStrategy,
        initial_cash: float = 1_000_000.0,
        risk_config: RiskConfig | None = None,
    ) -> None:
        self._strategy = strategy
        self._initial_cash = initial_cash
        self._risk_config = risk_config or RiskConfig()

    def run(self, df: pd.DataFrame) -> BacktestResult:
        """Phase 2에서 구현 예정"""
        raise NotImplementedError("BacktestEngine — Phase 2")
