"""Telegram-обработчики студента. Тонкий слой: вся логика - в service.py."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .service import Reply, Service

log = logging.getLogger(__name__)

HELP = (
    "Команды:\n/start - начать или вернуться\n/status - этап и остаток вопросов и предложений\n\n"
    "Этап «Вопросы»: до 7 вопросов, по одному в сообщении.\n"
    "Этап «Торг»: до 5 предложений по условиям кредита.\n"
    "Этапы открывает и закрывает преподаватель."
)


def case_menu(service: Service) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"{cid}. {title}", callback_data=f"case:{cid}")]
            for cid, title in service.case_titles()]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_reply(message: Message, service: Service, reply: Reply) -> None:
    markup = case_menu(service) if reply.show_case_menu else None
    await message.answer(reply.text, reply_markup=markup)


def make_router() -> Router:
    router = Router(name="student")
    router.message.filter(F.chat.type == "private")  # бот работает только в личке

    @router.message(CommandStart())
    async def on_start(message: Message, service: Service) -> None:
        await send_reply(message, service, await service.start(message.from_user.id))


    @router.message(Command("status"))
    async def on_status(message: Message, service: Service) -> None:
        await message.answer(await service.status_text(message.from_user.id))


    @router.message(Command("help"))
    async def on_help(message: Message) -> None:
        await message.answer(HELP)


    @router.callback_query(F.data.startswith("case:"))
    async def on_case_chosen(cb: CallbackQuery, service: Service) -> None:
        try:
            case_id = int(cb.data.split(":", 1)[1])
        except ValueError:
            await cb.answer()
            return
        title = dict(service.case_titles()).get(case_id)
        if title is None or cb.message is None:
            await cb.answer("Такого кейса нет", show_alert=True)
            return
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Да, это мой кейс", callback_data=f"ok:{case_id}"),
            InlineKeyboardButton(text="Назад", callback_data="back"),
        ]])
        await cb.message.edit_text(
            f"Вы выбрали кейс «{title}». Сменить выбор потом нельзя (только через преподавателя). Верно?",
            reply_markup=kb,
        )
        await cb.answer()


    @router.callback_query(F.data == "back")
    async def on_back(cb: CallbackQuery, service: Service) -> None:
        if cb.message:
            await cb.message.edit_text("Выберите выданный вам кейс:", reply_markup=case_menu(service))
        await cb.answer()


    @router.callback_query(F.data.startswith("ok:"))
    async def on_case_confirmed(cb: CallbackQuery, service: Service) -> None:
        try:
            case_id = int(cb.data.split(":", 1)[1])
        except ValueError:
            await cb.answer()
            return
        reply = await service.confirm_case(cb.from_user.id, case_id)
        if cb.message:
            try:
                await cb.message.edit_reply_markup(reply_markup=None)
            except TelegramAPIError:
                pass
            await cb.message.answer(reply.text)
        await cb.answer()


    @router.message(F.text & ~F.text.startswith("/"))
    async def on_text(message: Message, service: Service) -> None:
        try:
            await message.bot.send_chat_action(message.chat.id, "typing")
        except TelegramAPIError:
            pass
        reply = await service.handle_text(message.from_user.id, message.text)
        await send_reply(message, service, reply)


    @router.message(F.text.startswith("/"))
    async def on_unknown_command(message: Message) -> None:
        await message.answer("Не знаю такой команды. Попробуйте /help.")


    @router.message()
    async def on_other(message: Message) -> None:
        await message.answer("Я принимаю только текст.")

    return router
