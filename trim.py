from __future__ import annotations

import os
import tempfile

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile, Message

from musicbot.keyboards import get_main_keyboard
from musicbot.logging_setup import get_logger
from musicbot.services.access import can_use_feature
from musicbot.services.queue import enqueue_trim, wait_job
from musicbot.states import TrimForm

router = Router()
log = get_logger("handlers.trim")


@router.message(StateFilter(None), F.text == "✂️ Обрезать")
async def trim_cmd(message: Message, state: FSMContext):
    user_id = message.from_user.id
    can, tariff, _ = await can_use_feature(user_id, "trim")
    if not can:
        keyboard = await get_main_keyboard(user_id)
        await message.answer(
            "❌ Обрезка доступна на 💎 Стандарт+\n\n💎 Стандарт — 200 ₽/мес",
            reply_markup=keyboard,
        )
        return
    await state.set_state(TrimForm.waiting_for_file)
    free = "\n\n⚡ У тебя есть 1 бесплатная обрезка!" if tariff == "free" else ""
    await message.answer(
        f"✂️ **Обрезка аудио**\n\n"
        f"Отправь аудиофайл или голосовое — обрежу до 30 секунд.{free}",
        parse_mode="Markdown",
    )


@router.message(TrimForm.waiting_for_file, F.audio | F.voice)
async def handle_trim(message: Message, state: FSMContext):
    await state.clear()
    user_id = message.from_user.id
    await message.answer("⏳ Обрабатываю...")

    if message.audio:
        file_id = message.audio.file_id
        ext = os.path.splitext(message.audio.file_name or "a.m4a")[1] or ".m4a"
    else:
        file_id = message.voice.file_id
        ext = ".ogg"

    input_path = None
    try:
        file_info = await message.bot.get_file(file_id)
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            input_path = tmp.name
        await message.bot.download_file(file_info.file_path, input_path)

        job = await enqueue_trim(input_path, 30)
        result = await wait_job(job, timeout=60)
        if not result or not result.get("ok"):
            await message.answer("❌ Ошибка обрезки")
            return
        out = result["path"]
        await message.bot.send_audio(
            user_id, audio=FSInputFile(out), caption="✂️ Обрезано до 30 секунд"
        )
        try:
            os.remove(out)
        except Exception:
            pass
    except Exception as e:
        log.error("trim_handler_error", error=str(e))
        await message.answer(f"❌ Ошибка: {e}")
    finally:
        if input_path and os.path.exists(input_path):
            try:
                os.remove(input_path)
            except Exception:
                pass
