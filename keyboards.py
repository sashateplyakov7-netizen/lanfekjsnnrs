from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.config import get_settings
from musicbot.db import repository as repo
from musicbot.tariffs import TARIFFS


async def get_main_keyboard(user_id: int) -> ReplyKeyboardMarkup:
    settings = get_settings()
    (
        tariff,
        daily_used,
        expiry,
        last_used,
        trial_used,
        first_purchase_used,
        shazam_free_used,
        trim_free_used,
    ) = await repo.get_user(user_id)

    buttons = [
        [KeyboardButton(text="🔍 Поиск"), KeyboardButton(text="🎵 Распознать")],
        [KeyboardButton(text="✂️ Обрезать"), KeyboardButton(text="⭐ Избранное")],
        [KeyboardButton(text="📂 Плейлисты"), KeyboardButton(text="📜 История")],
        [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="💎 Купить Premium")],
    ]
    if user_id == settings.admin_id:
        buttons.append([KeyboardButton(text="🔐 Админ-панель")])

    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def tariff_keyboard() -> InlineKeyboardBuilder:
    builder = InlineKeyboardBuilder()
    builder.button(text="💎 Стандарт — 200 ₽", callback_data="buy_tariff_standard")
    builder.button(text="👑 Премиум — 450 ₽", callback_data="buy_tariff_premium")
    builder.button(text="⭐ Оплатить Stars", callback_data="buy_pay_stars")
    builder.button(text="🎁 Промокод", callback_data="buy_promo")
    builder.button(text="⬅️ Назад", callback_data="back_menu")
    builder.adjust(1)
    return builder
