"""Права преподавателя: через настоящий диспетчер aiogram, без сети (запросы к Telegram записываются)."""
from datetime import datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendDocument, SendMessage
from aiogram.methods import AnswerCallbackQuery
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from bot.handlers_student import make_router as make_student_router
from bot.handlers_teacher import make_router
from tests.conftest import enroll

TEACHER, STUDENT = 111, 555


class RecordingSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.sent: list = []

    async def close(self):
        pass

    async def make_request(self, bot, method, timeout=None):
        self.sent.append(method)
        if isinstance(method, AnswerCallbackQuery):
            return True
        chat_id = getattr(method, "chat_id", 0)
        return Message(message_id=1, date=datetime.now(), chat=Chat(id=chat_id, type="private"),
                       text=getattr(method, "text", None))

    async def stream_content(self, *a, **kw):
        yield b""


@pytest.fixture
async def env(svc):
    session = RecordingSession()
    bot = Bot("123456:TEST", session=session)
    dp = Dispatcher()
    dp["service"] = svc
    dp.include_router(make_router())
    dp.include_router(make_student_router())
    counter = iter(range(1, 10_000))

    async def say(uid: int, text: str):
        session.sent.clear()
        msg = Message(message_id=next(counter), date=datetime.now(), chat=Chat(id=uid, type="private"),
                      from_user=User(id=uid, is_bot=False, first_name="x"), text=text,
                      entities=[{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
                      if text.startswith("/") else None)
        await dp.feed_update(bot, Update(update_id=next(counter), message=msg))
        return [m for m in session.sent if isinstance(m, (SendMessage, SendDocument))]

    async def press(uid: int, data: str):
        session.sent.clear()
        msg = Message(message_id=next(counter), date=datetime.now(), chat=Chat(id=uid, type="private"),
                      from_user=User(id=uid, is_bot=True, first_name="bot"), text="menu")
        cb = CallbackQuery(id=str(next(counter)), from_user=User(id=uid, is_bot=False, first_name="x"),
                           chat_instance="ci", message=msg, data=data)
        await dp.feed_update(bot, Update(update_id=next(counter), callback_query=cb))
        return [m for m in session.sent if isinstance(m, (SendMessage, SendDocument))]

    return svc, say, press


async def test_student_cannot_use_teacher_commands(env):
    svc, say, press = env
    await enroll(svc, 1, "Альфа", 1)
    await svc.handle_text(1, "Вопрос?")
    for cmd in ("/open_questions", "/open_bargain", "/close", "/reset 1", "/reset_all yes", "/export", "/key", "/teams"):
        out = await say(STUDENT, cmd)
        assert out and "Не знаю такой команды" in out[0].text, cmd
    assert await svc.db.get_stage() == "questions"          # этап не тронут
    assert (await svc.db.get_session(1)).questions_used == 1  # данные на месте


async def test_teacher_controls_stages_and_students_get_notified(env):
    svc, say, press = env
    await enroll(svc, 1, "Альфа", 1, stage=None)
    out = await say(TEACHER, "/open_questions")
    assert await svc.db.get_stage() == "questions"
    assert any(getattr(m, "chat_id", None) == 1 and "Вопросы" in m.text for m in out)  # студент уведомлен
    await say(TEACHER, "/open_bargain")
    assert await svc.db.get_stage() == "bargain"
    await say(TEACHER, "/close")
    assert await svc.db.get_stage() == "closed"


async def test_teacher_export_reset_and_key(env):
    svc, say, press = env
    await enroll(svc, 1, "Альфа", 1)
    await svc.handle_text(1, "Вопрос?")
    out = await say(TEACHER, "/export")
    assert isinstance(out[0], SendDocument)
    out = await say(TEACHER, "/key")
    assert "ЭТАЛОН" in out[0].text
    out = await say(TEACHER, "/reset_all")
    assert "reset_all yes" in out[0].text and await svc.db.get_session(1)  # без «yes» ничего не удалено
    await say(TEACHER, "/reset 1")
    assert await svc.db.get_session(1) is None


async def test_student_text_flow_via_telegram_layer(env):
    svc, say, press = env
    out = await say(STUDENT, "/start")
    assert out[0].reply_markup is not None  # кнопки «Я студент / Я преподаватель»
    await press(STUDENT, "role:student")
    out = await say(STUDENT, "Альфа")
    assert "Выберите" in out[0].text and out[0].reply_markup is not None  # кнопки с кейсами
    assert [b.text for row in out[0].reply_markup.inline_keyboard for b in row][0].startswith("1.")
