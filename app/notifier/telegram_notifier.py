"""Telegram 알림 (Phase 2 구현 예정).

Bot API: https://core.telegram.org/bots/api#sendmessage
"""
import logging

import httpx

from app.strategies.base import Signal

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram Bot API를 통한 알림 전송"""

    def __init__(self, bot_token: str, chat_id: str) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._base_url = f"https://api.telegram.org/bot{bot_token}"

    def send(self, message: str) -> bool:
        """메시지 전송. 성공 여부 반환."""
        if not self._bot_token or not self._chat_id:
            logger.debug("Telegram not configured — skipping notification")
            return False
        try:
            resp = httpx.post(
                f"{self._base_url}/sendMessage",
                json={"chat_id": self._chat_id, "text": message, "parse_mode": "Markdown"},
                timeout=5.0,
            )
            resp.raise_for_status()
            return True
        except Exception as e:
            logger.warning("Telegram send failed: %s", e)
            return False

    def notify_signal(self, signal: Signal, exchange: str, symbol: str) -> bool:
        emoji = "🟢" if signal.signal_type.value == "BUY" else "🔴" if signal.signal_type.value == "SELL" else "⚪"
        msg = (
            f"{emoji} *{signal.signal_type.value}* Signal\n"
            f"거래소: `{exchange}` | 심볼: `{symbol}`\n"
            f"가격: `{signal.price:,.0f}` KRW\n"
            f"전략: `{signal.strategy_name}`\n"
            f"근거: {signal.reason}"
        )
        return self.send(msg)
