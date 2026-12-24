from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from bot.db.repositories.aircraft_repo import AircraftRepository


class SearchCallbackMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[CallbackQuery, dict[str, Any]], Awaitable[Any]],
        event: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        state = data.get("state")
        if state is not None and event.data and event.data.startswith("af:"):
            active = (await state.get_data()).get("active_message")
            if (
                not isinstance(event.message, Message)
                or active is None
                or tuple(active) != (event.message.chat.id, event.message.message_id)
            ):
                await event.answer("Поиск устарел. Начните новый поиск.", show_alert=True)
                return None
        if state is not None and event.data and event.data.startswith("pi:"):
            stored = await state.get_data()
            active = stored.get("active_picker")
            if (
                not isinstance(event.message, Message)
                or active is None
                or tuple(active) != (event.message.chat.id, event.message.message_id)
            ):
                await event.answer("Список устарел. Откройте его заново.", show_alert=True)
                return None
            aircraft = await AircraftRepository(data["session"]).list_for_user(event.from_user.id)
            if not aircraft or aircraft[0].id != stored.get("picker_first_id"):
                await event.answer("Список устарел. Откройте его заново.", show_alert=True)
                return None
        return await handler(event, data)
