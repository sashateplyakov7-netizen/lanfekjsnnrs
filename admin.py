from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.config import get_settings
from musicbot.db import repository as repo
from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger
from musicbot.states import BroadcastForm

router = Router()
log = get_logger("handlers.admin")


def _is_admin(user_id: int) -> bool:
    return user_id == get_settings().admin_id


@router.message(F.text == "🔐 Админ-панель")
async def admin_panel(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id):
        return
    await state.clear()
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 Статистика", callback_data="admin_stats")
    builder.button(text="📨 Рассылка", callback_data="admin_broadcast")
    builder.button(text="💎 Выдать Premium", callback_data="admin_give_premium")
    builder.button(text="⬅️ Назад", callback_data="back_menu")
    builder.adjust(2)
    await message.answer("🔐 **Админ-панель**", reply_markup=builder.as_markup())


@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id):
        return
    s = await repo.admin_stats()
    total = s["total"] or 1
    await callback.answer()
    await callback.message.edit_text(
        f"📊 **Статистика**\n\n"
        f"👥 Всего: {s['total']}\n"
        f"💎 Стандарт: {s['standard']}\n"
        f"👑 Премиум: {s['premium']}\n"
        f"📊 Конверсия: {round((s['standard'] + s['premium']) / total * 100, 1)}%\n"
        f"⏳ Ожидают оплату: {s['pending']}\n"
        f"🎁 Активных триалов: {s['active_trials']}\n"
        f"🆕 Новых за 7 дней: {s['new_users']}\n"
        f"💰 Оплат за 30 дней: {s['paid_month']}",
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if not _is_admin(callback.from_user.id):
        return
    await state.set_state(BroadcastForm.waiting_for_message)
    await callback.answer()
    await callback.message.edit_text(
        "📨 Отправь сообщение для рассылки (можно с фото).\n/cancel — отмена"
    )


@router.message(StateFilter(BroadcastForm.waiting_for_message))
async def broadcast_handler(message: Message, state: FSMContext):
    if not _is_admin(message.from_user.id):
        return
    await state.clear()
    text = message.html_text or message.text
    photo = message.photo[-1].file_id if message.photo else None
    users = await repo.list_all_user_ids()
    sent = 0
    for uid in users:
        try:
            if photo:
                await message.bot.send_photo(uid, photo=photo, caption=text, parse_mode="HTML")
            else:
                await message.bot.send_message(uid, text, parse_mode="HTML")
            sent += 1
        except Exception:
            pass
    keyboard = await get_main_keyboard(message.from_user.id)
    await message.answer(f"✅ Рассылка: {sent} пользователей.", reply_markup=keyboard)


@router.callback_query(F.data == "admin_give_premium")
async def admin_give_hint(callback: CallbackQuery):
    if not _is_admin(callback.from_user.id):
        return
    await callback.answer()
    await callback.message.edit_text(
        "💎 `/givepremium ID [дни]`\nПример: `/givepremium 123456789 30`"
    )


@router.message(Command("givepremium"))
async def give_premium(message: Message):
    if not _is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 2:
        await message.answer("❌ /givepremium ID [дни]")
        return
    try:
        uid = int(args[1])
        days = int(args[2]) if len(args) > 2 else 30
        await repo.update_user_tariff(uid, "premium", days)
        await message.answer(f"✅ Premium выдан {uid} на {days} дн.")
        try:
            await message.bot.send_message(uid, f"🎉 Вам выдан Premium на {days} дней!")
        except Exception:
            pass
    except Exception as e:
        await message.answer(f"❌ {e}")


@router.message(Command("addpromo"))
async def add_promo(message: Message):
    if not _is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 3:
        await message.answer("❌ /addpromo КОД ПРОЦЕНТ [лимит]")
        return
    code = args[1].upper()
    try:
        percent = int(args[2])
        limit = int(args[3]) if len(args) > 3 else None
    except ValueError:
        await message.answer("❌ Числа")
        return
    try:
        await repo.add_discount(code, percent, limit)
        await message.answer(f"✅ Промокод {code} ({percent}%)")
    except Exception:
        await message.answer(f"❌ Уже существует: {code}")
