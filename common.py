from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from musicbot.db import repository as repo
from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger

router = Router()
log = get_logger("handlers.common")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    await repo.get_user(user_id)  # ensure exists
    if message.from_user.username:
        await repo.set_username(user_id, message.from_user.username)

    # referral: /start <referrer_id>
    args = message.text.split(maxsplit=1)
    if len(args) > 1 and args[1].isdigit():
        referrer = int(args[1])
        if referrer != user_id:
            rewarded = await repo.apply_referral(referrer, user_id)
            if rewarded:
                log.info("referral_reward", referrer=referrer, referred=user_id)

    keyboard = await get_main_keyboard(user_id)
    await message.answer(
        "👋 Привет! Я музыкальный бот.\n\n"
        "🔍 Ищи треки, скачивай с YouTube / TikTok / Instagram / SoundCloud,\n"
        "✂️ обрезай, 🎵 распознавай и собирай плейлисты.\n\n"
        "Напиши название песни или пришли ссылку.",
        reply_markup=keyboard,
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current = await state.get_state()
    if current is None:
        await message.answer("🤷 Нет активных действий для отмены.")
        return
    await state.clear()
    keyboard = await get_main_keyboard(message.from_user.id)
    await message.answer("✅ Действие отменено.", reply_markup=keyboard)


@router.callback_query(F.data == "back_menu")
async def back_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    keyboard = await get_main_keyboard(user_id)
    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.bot.send_message(user_id, "Главное меню:", reply_markup=keyboard)
