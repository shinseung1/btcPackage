"""기술지표 유틸리티 테스트"""
import numpy as np
import pandas as pd
import pytest

from app.utils.indicators import sma, ema, rsi, bollinger_bands


@pytest.fixture
def price_series() -> pd.Series:
    """단순 상승 가격 시계열 (100개)"""
    np.random.seed(42)
    prices = 50000 + np.cumsum(np.random.randn(100) * 1000)
    return pd.Series(prices.astype(float))


class TestSMA:
    def test_length_preserved(self, price_series):
        result = sma(price_series, 5)
        assert len(result) == len(price_series)

    def test_nan_at_start(self, price_series):
        period = 5
        result = sma(price_series, period)
        # 처음 period-1개는 NaN
        assert result.iloc[: period - 1].isna().all()
        assert not result.iloc[period - 1 :].isna().any()

    def test_correct_value(self):
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = sma(series, 3)
        # 인덱스 2: (1+2+3)/3 = 2.0
        assert result.iloc[2] == pytest.approx(2.0)
        # 인덱스 4: (3+4+5)/3 = 4.0
        assert result.iloc[4] == pytest.approx(4.0)


class TestEMA:
    def test_length_preserved(self, price_series):
        result = ema(price_series, 12)
        assert len(result) == len(price_series)

    def test_no_nan_after_warmup(self, price_series):
        result = ema(price_series, 12)
        # EMA는 첫 값부터 계산 가능 (adjust=False)
        assert not result.isna().any()


class TestRSI:
    def test_range_0_to_100(self, price_series):
        result = rsi(price_series, 14)
        valid = result.dropna()
        assert (valid >= 0).all()
        assert (valid <= 100).all()

    def test_length_preserved(self, price_series):
        result = rsi(price_series, 14)
        assert len(result) == len(price_series)

    def test_uptrend_high_rsi(self):
        """순수 상승 시리즈는 RSI가 높아야 한다"""
        series = pd.Series([float(i) for i in range(1, 51)])
        result = rsi(series, 14)
        last_rsi = result.dropna().iloc[-1]
        assert last_rsi > 70

    def test_downtrend_low_rsi(self):
        """순수 하락 시리즈는 RSI가 낮아야 한다"""
        series = pd.Series([float(50 - i) for i in range(50)])
        result = rsi(series, 14)
        last_rsi = result.dropna().iloc[-1]
        assert last_rsi < 30


class TestBollingerBands:
    def test_upper_above_middle_above_lower(self, price_series):
        upper, middle, lower = bollinger_bands(price_series, 20, 2.0)
        valid_idx = upper.dropna().index
        assert (upper[valid_idx] >= middle[valid_idx]).all()
        assert (middle[valid_idx] >= lower[valid_idx]).all()

    def test_band_width_positive(self, price_series):
        upper, middle, lower = bollinger_bands(price_series, 20, 2.0)
        width = (upper - lower).dropna()
        assert (width > 0).all()
