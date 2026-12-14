"""Точка входа: python -m bot"""
from __future__ import annotations

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from dotenv import load_dotenv

from .cases import CasesError, load_cases
from .config import Config, ConfigError
from .db import Database
from .handlers_student import make_router as make_student_router
from .handlers_teacher import make_router
from .llm import GigaChatClient, LLMError
from .service import Service


async def run() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx на уровне INFO пишет полные адреса запросов - нам это не нужно
    logging.getLogger("httpx").setLevel(logging.WARNING)

    try:
        cfg = Config.from_env(os.environ)
        params, cases = load_cases(cfg.cases_path)
        llm = GigaChatClient(cfg.gigachat_auth_key, cfg.gigachat_scope, cfg.gigachat_model, cfg.gigachat_ca_bundle)
    except (ConfigError, CasesError, LLMError) as e:
        print(f"Ошибка настройки: {e}", file=sys.stderr)
        sys.exit(1)

    db = Database(cfg.db_path)
    await db.open()
    service = Service(db, llm, params, cases, cfg.max_questions, cfg.max_offers)

    bot = Bot(token=cfg.bot_token)
    dp = Dispatcher()
    dp["service"] = service
    dp.include_router(make_router(cfg.teacher_ids))  # сначала преподаватель
    dp.include_router(make_student_router())

    logging.getLogger(__name__).info("Бот запущен. Кейсов: %d, преподавателей: %d", len(cases), len(cfg.teacher_ids))
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await llm.aclose()
        await db.close()


def main() -> None:
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
