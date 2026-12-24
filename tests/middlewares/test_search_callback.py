from datetime import UTC, datetime
from unittest.mock import AsyncMock

from aiogram.types import CallbackQuery, Chat, Message, User

from bot.middlewares.search_callback import SearchCallbackMiddleware


async def test_old_search_button_is_rejected(monkeypatch):
    event = CallbackQuery(
        id="callback",
        from_user=User(id=1, is_bot=False, first_name="Test"),
        chat_instance="chat",
        data="af:show",
        message=Message(
            message_id=10, date=datetime.now(UTC), chat=Chat(id=1, type="private")
        ),
    )
    answer = AsyncMock()
    monkeypatch.setattr(CallbackQuery, "answer", answer)
    state = AsyncMock()
    state.get_data.return_value = {"active_message": (1, 11)}
    handler = AsyncMock()
    middleware = SearchCallbackMiddleware()
    await middleware(handler, event, {"state": state})
    handler.assert_not_awaited()
    answer.assert_awaited_once()
    state.get_data.return_value = {"active_message": (1, 10)}
    await middleware(handler, event, {"state": state})
    handler.assert_awaited_once()
