"""Команды преподавателя. Доступны только Telegram ID из TEACHER_IDS."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter, Command, CommandObject, CommandStart
from aiogram.types import BufferedInputFile, Message

from .cases import answer_key_text
from .service import Service

log = logging.getLogger(__name__)

class IsTeacher(BaseFilter):
    """Пропускает только тех, у кого роль преподавателя (из .env или выданная по коду)."""

    async def __call__(self, message: Message, service: Service) -> bool:
        return message.from_user is not None and await service.is_teacher(message.from_user.id)


HELP = (
    "Панель преподавателя\n\n"
    "/open_questions - открыть этап «Вопросы»\n"
    "/open_bargain - открыть этап «Торг»\n"
    "/close - закрыть этапы (студенты не могут писать)\n"
    "/teams - этап и список команд со счетчиками\n"
    "/export - выгрузить все диалоги файлом\n"
    "/export <ID> - диалог одной команды\n"
    "/reset <ID> - сбросить команду (удалит ее диалог и счетчики!)\n"
    "/reset_all yes - сбросить ВСЕХ (сначала сделайте /export)\n"
    "/key - эталонный расчет по кейсам (студентам не показывать)\n\n"
    "Доступ:\n"
    "/teachers - кто сейчас преподаватель\n"
    "/remove_teacher <ID> - отозвать роль преподавателя\n"
    "/student - отказаться от роли преподавателя (если нужно проверить бота как студент)"
)

STAGE_ANNOUNCE = {
    "questions": "Преподаватель открыл этап «Вопросы». Можно задавать вопросы клиенту (по одному в сообщении).",
    "bargain": "Преподаватель открыл этап «Торг». Делайте предложения по условиям кредита.",
    "closed": "Преподаватель закрыл этап. Ждите дальнейших указаний.",
}


def make_router() -> Router:
    router = Router(name="teacher")
    router.message.filter(F.chat.type == "private", IsTeacher())

    async def broadcast(bot: Bot, service: Service, text: str) -> int:
        sent = 0
        for s in await service.db.list_sessions():
            try:
                await bot.send_message(s.telegram_id, text)
                sent += 1
            except TelegramAPIError:
                pass  # студент заблокировал бота или еще не открывал чат
            await asyncio.sleep(0.05)  # не превышаем лимит Telegram (~30 сообщений/с)
        return sent

    async def switch(message: Message, service: Service, stage: str) -> None:
        await service.set_stage(stage)
        n = await broadcast(message.bot, service, STAGE_ANNOUNCE[stage])
        await message.answer(f"Готово. Этап: {stage}. Уведомлено команд: {n}.")

    @router.message(CommandStart())
    @router.message(Command("teacher", "help"))
    async def on_help(message: Message) -> None:
        await message.answer(HELP)

    @router.message(Command("open_questions"))
    async def on_open_questions(message: Message, service: Service) -> None:
        await switch(message, service, "questions")

    @router.message(Command("open_bargain"))
    async def on_open_bargain(message: Message, service: Service) -> None:
        await switch(message, service, "bargain")

    @router.message(Command("close"))
    async def on_close(message: Message, service: Service) -> None:
        await switch(message, service, "closed")

    @router.message(Command("teams"))
    async def on_teams(message: Message, service: Service) -> None:
        text = await service.overview_text()
        for i in range(0, len(text), 3800):  # лимит Telegram - 4096 знаков
            await message.answer(text[i:i + 3800])

    @router.message(Command("export"))
    async def on_export(message: Message, command: CommandObject, service: Service) -> None:
        only = None
        if command.args:
            arg = command.args.strip()
            if not arg.lstrip("-").isdigit():
                await message.answer("Использование: /export или /export <Telegram ID>")
                return
            only = int(arg)
        text = await service.export_text(only)
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        await message.answer_document(
            BufferedInputFile(text.encode("utf-8"), filename=f"dialogs_{stamp}.txt"),
            caption="Диалоги команд",
        )

    @router.message(Command("reset"))
    async def on_reset(message: Message, command: CommandObject, service: Service) -> None:
        arg = (command.args or "").strip()
        if not arg.lstrip("-").isdigit():
            await message.answer("Использование: /reset <Telegram ID> (ID смотрите в /teams)")
            return
        ok = await service.db.reset_session(int(arg))
        await message.answer("Команда сброшена." if ok else "Такой команды нет.")

    @router.message(Command("reset_all"))
    async def on_reset_all(message: Message, command: CommandObject, service: Service) -> None:
        if (command.args or "").strip().lower() != "yes":
            await message.answer("Это удалит ВСЕ команды и диалоги. Если уверены: /reset_all yes")
            return
        n = await service.db.reset_all()
        await message.answer(f"Сброшено команд: {n}.")

    @router.message(Command("student"))
    async def on_student(message: Message, service: Service) -> None:
        await message.answer(await service.drop_teacher_role(message.from_user.id))

    @router.message(Command("teachers"))
    async def on_teachers(message: Message, service: Service) -> None:
        fixed = sorted(service.fixed_teacher_ids)
        granted = await service.db.list_teacher_ids()
        lines = ["Преподаватели:"]
        lines += [f"{i} (из настроек бота)" for i in fixed]
        lines += [f"{i} (вошел по коду)" for i in granted if i not in service.fixed_teacher_ids]
        await message.answer("\n".join(lines) if len(lines) > 1 else "Преподавателей нет.")

    @router.message(Command("remove_teacher"))
    async def on_remove_teacher(message: Message, command: CommandObject, service: Service) -> None:
        arg = (command.args or "").strip()
        if not arg.lstrip("-").isdigit():
            await message.answer("Использование: /remove_teacher <Telegram ID> (ID смотрите в /teachers)")
            return
        uid = int(arg)
        if uid in service.fixed_teacher_ids:
            await message.answer("Этот ID записан в настройках бота (TEACHER_IDS), из бота его не снять.")
            return
        ok = await service.db.remove_teacher(uid)
        await message.answer("Роль снята." if ok else "Такого преподавателя нет.")

    @router.message(F.text & ~F.text.startswith("/"))
    async def on_plain_text(message: Message) -> None:
        await message.answer("Вы вошли как преподаватель. Список команд: /help")

    @router.message(Command("key"))
    async def on_key(message: Message, service: Service) -> None:
        await message.answer(answer_key_text(service.params, service.cases))

    return router
