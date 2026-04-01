"""시세 수집 모듈.

거래소 어댑터로부터 캔들 데이터를 가져와
pandas DataFrame으로 변환한다.
"""
import logging
from datetime import datetime

import pandas as pd

from app.exchanges.base import BaseExchange, Candle
from app.enums import Timeframe

logger = logging.getLogger(__name__)


def fetch_candles_df(
    exchange: BaseExchange,
    symbol: str,
    timeframe: Timeframe,
    count: int = 200,
) -> pd.DataFrame:
    """캔들 데이터를 DataFrame으로 반환.

    Columns: open, high, low, close, volume
    Index: candle_time (datetime, UTC)
    """
    candles: list[Candle] = exchange.get_candles(symbol, timeframe, count)
    if not candles:
        logger.warning("No candle data returned for %s %s", symbol, timeframe)
        return pd.DataFrame()

    df = pd.DataFrame(
        [
            {
                "candle_time": c.candle_time,
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]
    )
    df.set_index("candle_time", inplace=True)
    df.sort_index(inplace=True)
    logger.debug("Fetched %d candles for %s %s", len(df), symbol, timeframe)
    return df
