import re
from dataclasses import replace
from html import escape

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import Aircraft
from bot.db.repositories.aircraft_repo import AircraftRepository
from bot.db.repositories.history_repo import HistoryRepository
from bot.db.repositories.user_repo import UserRepository
from bot.keyboards.inline import aircraft_picker_keyboard, skybrary_button
from bot.keyboards.reply import (
    FLIGHT_LOOKUP_BUTTON,
    REGISTRATION_LOOKUP_BUTTON,
    main_menu_keyboard,
)
from bot.services.airlabs_client import AirLabsClient, AirLabsError
from bot.services.flight_types import AircraftInfo
from bot.services.geo_math import distance_to_point
from bot.services.planespotters_client import PlanespottersClient

router = Router(name=__name__)

_NO_DATA_HINT = "Для начала необходимо получить данные!"
_NOT_FOUND_HINT = "Судно не найдено."


class FlightLookup(StatesGroup):
    flight = State()
    registration = State()


@router.message(F.text.in_({FLIGHT_LOOKUP_BUTTON, REGISTRATION_LOOKUP_BUTTON}))
async def request_lookup(message: Message, state: FSMContext) -> None:
    if message.text == FLIGHT_LOOKUP_BUTTON:
        await state.set_state(FlightLookup.flight)
        await message.answer("Введите код рейса, например AF123 или AFR123. Отмена /cancel.")
    else:
        await state.set_state(FlightLookup.registration)
        await message.answer("Введите регистрационный номер, например F-GKXY. Отмена /cancel.")


@router.message(FlightLookup.flight, F.text)
@router.message(FlightLookup.registration, F.text)
async def lookup_aircraft(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    airlabs_client: AirLabsClient,
    planespotters_client: PlanespottersClient,
) -> None:
    registration = await state.get_state() == FlightLookup.registration
    query = "".join(message.text.upper().split())
    pattern = (
        r"[A-Z0-9]+(?:-[A-Z0-9]+)*"
        if registration
        else (r"(?:[A-Z]{3}|[A-Z][A-Z0-9]|[0-9][A-Z])[0-9]{1,4}[A-Z]?")
    )
    if not 2 <= len(query) <= 16 or not re.fullmatch(pattern, query, flags=re.ASCII):
        await message.answer("Проверьте формат и попробуйте ещё раз.")
        return

    try:
        if registration:
            aircraft = await airlabs_client.find_flights(reg_number=query)
        else:
            aircraft = await airlabs_client.find_flights(flight_code=query)
    except AirLabsError:
        await message.answer("AirLabs не ответил на запрос. Попробуйте позже.")
        return

    if not aircraft:
        await message.answer(
            "В текущих данных AirLabs совпадений нет. Введите другой код или /cancel."
        )
        return

    user = await UserRepository(session).get(message.from_user.id)
    for item in aircraft[:5]:
        distance_km = distance_to_point(
            user.location_lat, user.location_lon, item.latitude, item.longitude
        )
        await _send_aircraft(message, replace(item, distance_km=distance_km), planespotters_client)
    if len(aircraft) > 5:
        await message.answer(f"Показано 5 из {len(aircraft)} совпадений.")
    await state.clear()
    await HistoryRepository(session).add(message.from_user.id, f"Поиск борта {query}")


@router.message(F.text == "Подробно о воздушном судне")
async def plane_info(
    message: Message, session: AsyncSession, state: FSMContext | None = None
) -> None:
    aircraft = await AircraftRepository(session).list_for_user(message.from_user.id)
    if not aircraft:
        await message.answer(_NO_DATA_HINT, reply_markup=main_menu_keyboard())
    else:
        picker = await message.answer(
            "Выберите воздушное судно.", reply_markup=aircraft_picker_keyboard(aircraft, page=0)
        )
        if state is not None and picker is not None:
            await state.update_data(
                active_picker=(picker.chat.id, picker.message_id),
                picker_first_id=aircraft[0].id,
            )

    await HistoryRepository(session).add(message.from_user.id, "Подробно о воздушном судне")


@router.callback_query(F.data.startswith("pi:page:"))
async def plane_info_page(callback: CallbackQuery, session: AsyncSession) -> None:
    page = int(callback.data.split(":")[2])
    aircraft = await AircraftRepository(session).list_for_user(callback.from_user.id)
    if not aircraft:
        await callback.answer(_NOT_FOUND_HINT, show_alert=True)
        return
    await callback.message.edit_reply_markup(reply_markup=aircraft_picker_keyboard(aircraft, page))
    await callback.answer()


@router.callback_query(F.data == "pi:noop")
async def plane_info_noop(callback: CallbackQuery) -> None:
    await callback.answer()


@router.callback_query(F.data.startswith("pi:select:"))
async def plane_info_select(
    callback: CallbackQuery, session: AsyncSession, planespotters_client: PlanespottersClient
) -> None:
    aircraft_id = int(callback.data.split(":")[2])
    item = await AircraftRepository(session).get_by_id(aircraft_id)
    if item is None or item.user_id != callback.from_user.id:
        await callback.answer(_NOT_FOUND_HINT, show_alert=True)
        return

    await _send_aircraft(callback.message, item, planespotters_client)
    await callback.answer()


async def _send_aircraft(
    message: Message, item: Aircraft | AircraftInfo, planespotters_client: PlanespottersClient
) -> None:
    caption = _format_aircraft(item)
    keyboard = skybrary_button(item.type_plane) if item.type_plane else None

    photo_url = None
    if item.reg_number and item.source != "opensky":
        photo_url = await planespotters_client.get_photo_url(item.reg_number)

    if photo_url:
        try:
            await message.answer_photo(photo_url, caption=caption, reply_markup=keyboard)
        except TelegramBadRequest:
            await message.answer(caption, reply_markup=keyboard)
    else:
        await message.answer(caption, reply_markup=keyboard)


def _format_aircraft(item: Aircraft | AircraftInfo) -> str:
    lines = []
    codes = [code for code in (item.flight_iata, item.flight_icao) if code]
    if codes:
        lines.append(f"Рейс: {escape(' / '.join(codes))}")
    if item.distance_km is not None:
        lines.append(f"Расстояние: {item.distance_km:.1f} км")
    if item.speed_kmh is not None:
        lines.append(f"Скорость: {item.speed_kmh:.0f} км/ч")
    if item.course_deg is not None:
        direction_label = "Путевой угол" if item.source == "opensky" else "Курс"
        lines.append(f"{direction_label}: {item.course_deg % 360:.0f}°")
    if item.reg_number is not None:
        lines.append(f"Рег. номер: {escape(item.reg_number)}")
    if item.callsign:
        lines.append(f"Позывной: {escape(item.callsign)}")
    if item.flag is not None:
        lines.append(f"Страна: {escape(item.flag)}")
    if item.type_plane is not None:
        lines.append(f"Тип: {escape(item.type_plane)}")
    if item.latitude is not None and item.longitude is not None:
        lines.append(f"Широта: {item.latitude} | Долгота: {item.longitude}")
    if item.alt is not None:
        lines.append(f"Высота: {round(item.alt * 0.3048)} м / {item.alt} ft")
    lines.append(f"Источник: {item.source}")
    return "\n".join(lines)
