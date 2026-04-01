"""전략 추상 기반 클래스.

모든 전략은 BaseStrategy를 상속하고 evaluate()를 구현한다.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from app.enums import SignalType


@dataclass
class Signal:
    """매매 신호 DTO"""
    strategy_name: str
    signal_type: SignalType
    price: float
    reason: str
    signal_strength: float = 0.0   # 0.0 ~ 1.0
    metadata: dict = field(default_factory=dict)

    @property
    def is_actionable(self) -> bool:
        return self.signal_type in (SignalType.BUY, SignalType.SELL)


class BaseStrategy(ABC):
    """전략 인터페이스"""

    @property
    @abstractmethod
    def name(self) -> str:
        """전략 이름"""
        ...

    @abstractmethod
    def evaluate(self, df: pd.DataFrame) -> Signal:
        """캔들 DataFrame을 받아 매매 신호를 반환.

        Args:
            df: OHLCV DataFrame (index=candle_time, 시간 오름차순)

        Returns:
            Signal 인스턴스
        """
        ...

    def _insufficient_data(self, current_price: float, reason: str) -> Signal:
        """데이터 부족 시 HOLD 신호 반환"""
        return Signal(
            strategy_name=self.name,
            signal_type=SignalType.HOLD,
            price=current_price,
            reason=reason,
            signal_strength=0.0,
        )
