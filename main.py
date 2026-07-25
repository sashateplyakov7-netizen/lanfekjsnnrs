import asyncio

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage

from musicbot.config import get_settings
from musicbot.db.pool import close_pool, init_db
from musicbot.handlers import register_handlers
from musicbot.logging_setup import get_logger, setup_logging
from musicbot.redis_client import close_redis, get_redis
from musicbot.services.queue import close_arq_pool


async def main() -> None:
    setup_logging()
    log = get_logger("main")
    settings = get_settings()

    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN не задан")

    await init_db()
    redis = await get_redis()

    storage = RedisStorage(redis=redis)
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=storage)
    register_handlers(dp)

    log.info(
        "bot_starting",
        admin_id=settings.admin_id,
        robokassa=bool(settings.robokassa_login),
        test_mode=settings.robokassa_is_test == "1",
    )

    try:
        await dp.start_polling(bot)
    finally:
        await close_arq_pool()
        await close_redis()
        await close_pool()
        await bot.session.close()
        log.info("bot_stopped")


if __name__ == "__main__":
    asyncio.run(main())
