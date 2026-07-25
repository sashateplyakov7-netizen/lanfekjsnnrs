from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from musicbot.config import get_settings
from musicbot.db import repository as repo
from musicbot.keyboards import get_main_keyboard, tariff_keyboard
from musicbot.logging_setup import get_logger
from musicbot.redis_client import clear_promo, get_promo, set_promo
from musicbot.services.robokassa import create_robokassa_invoice
from musicbot.states import PromoForm
from musicbot.tariffs import TARIFFS

router = Router()
log = get_logger("handlers.payment")


@router.message(StateFilter(None), F.text == "💎 Купить Premium")
@router.message(Command("buy"))
async def buy_cmd(message: Message, state: FSMContext):
    await state.clear()
    builder = tariff_keyboard()
    await message.answer(
        "💎 **Выбери тариф:**\n\n"
        "🔓 Бесплатный — 10 скачиваний/день\n"
        "💎 Стандарт (200 ₽ / 100 ⭐) — безлимит + обрезка + распознавание\n"
        "👑 Премиум (450 ₽ / 225 ⭐) — всё + тексты + плейлисты",
        parse_mode="Markdown",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data.in_({"buy_tariff_standard", "buy_tariff_premium"}))
async def choose_tariff(callback: CallbackQuery):
    tariff = "standard" if "standard" in callback.data else "premium"
    info = TARIFFS[tariff]
    user_id = callback.from_user.id
    promo = await get_promo(user_id)
    discount = promo["percent"] if promo else 0

    builder = InlineKeyboardBuilder()
    builder.button(
        text=f"💳 Робокасса — {info['price']} ₽",
        callback_data=f"buy_pay_{tariff}",
    )
    builder.button(
        text=f"⭐ Stars — {info['stars']} ⭐",
        callback_data=f"buy_stars_{tariff}",
    )
    builder.button(text="⬅️ Назад", callback_data="back_menu")
    builder.adjust(1)

    disc_text = f"\n🎁 Скидка {discount}%" if discount else ""
    await callback.answer()
    await callback.message.edit_text(
        f"{info['name']} — {info['price']} ₽ / {info['stars']} ⭐{disc_text}\n"
        "Выбери способ оплаты:",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data.in_({"buy_pay_standard", "buy_pay_premium"}))
async def pay_robokassa(callback: CallbackQuery):
    tariff = "standard" if "standard" in callback.data else "premium"
    info = TARIFFS[tariff]
    user_id = callback.from_user.id
    promo = await get_promo(user_id)
    discount = promo["percent"] if promo else 0

    pay_url, invoice_id, amount = await create_robokassa_invoice(
        user_id, info["price"], info["name"], discount
    )
    await repo.save_payment(user_id, amount, tariff, "robokassa", invoice_id)
    await callback.answer()
    await callback.message.edit_text(
        f"💳 Оплата {info['name']} — {amount} ₽\n\n"
        f"[Перейти к оплате]({pay_url})",
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )


@router.callback_query(F.data.startswith("buy_stars_"))
async def pay_stars(callback: CallbackQuery):
    tariff = callback.data.replace("buy_stars_", "")
    info = TARIFFS.get(tariff)
    if not info:
        await callback.answer("Ошибка")
        return
    user_id = callback.from_user.id
    invoice_id = f"stars_{user_id}_{tariff}_{int(__import__('time').time())}"
    await repo.save_payment(
        user_id, info["stars"], tariff, "stars", invoice_id, status="pending"
    )
    await callback.answer()
    await callback.bot.send_invoice(
        chat_id=user_id,
        title=info["name"],
        description=f"Подписка {info['name']} на 30 дней",
        payload=invoice_id,
        currency="XTR",
        prices=[LabeledPrice(label=info["name"], amount=info["stars"])],
        provider_token="",  # Stars
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message):
    payload = message.successful_payment.invoice_payload
    payment = await repo.get_payment(payload)
    if not payment:
        await message.answer("❌ Платёж не найден в системе.")
        return
    tariff = payment["tariff"]
    user_id = message.from_user.id
    await repo.update_payment_status(payload, "paid")
    await repo.update_user_tariff(user_id, tariff, 30)
    await repo.mark_first_purchase_used(user_id)
    await clear_promo(user_id)
    log.info("payment_ok", user_id=user_id, tariff=tariff, method="stars")
    keyboard = await get_main_keyboard(user_id)
    await message.answer(
        f"✅ Оплата прошла! Тариф **{TARIFFS[tariff]['name']}** активен на 30 дней.",
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


@router.callback_query(F.data == "buy_promo")
async def promo_start(callback: CallbackQuery, state: FSMContext):
    await state.set_state(PromoForm.waiting_for_promo)
    await callback.answer()
    await callback.message.edit_text("🎁 Введи промокод:")


@router.message(PromoForm.waiting_for_promo)
async def promo_apply(message: Message, state: FSMContext):
    code = (message.text or "").strip().upper()
    await state.clear()
    percent = await repo.apply_discount_code(code)
    if percent is None:
        await message.answer("❌ Промокод недействителен или закончился.")
        return
    await set_promo(message.from_user.id, code, percent)
    await message.answer(f"✅ Промокод применён: −{percent}% на следующую покупку.")
