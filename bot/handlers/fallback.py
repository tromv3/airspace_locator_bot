from html import escape

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.reply import main_menu_keyboard

router = Router(name=__name__)


@router.message()
async def bot_echo(message: Message, state: FSMContext) -> None:
    await message.reply(f"Эхо: {escape(str(message.text))}", reply_markup=main_menu_keyboard())
    await state.clear()


@router.callback_query()
async def stale_callback(callback: CallbackQuery) -> None:
    await callback.answer("Кнопка устарела. Откройте меню заново.", show_alert=True)
