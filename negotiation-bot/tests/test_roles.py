"""Выбор роли в самом боте: вход преподавателя по секретному коду."""
from datetime import datetime

from aiogram.methods import SendMessage

from tests.test_teacher_access import STUDENT, TEACHER, env  # noqa: F401 (фикстура env)

CODE = "Pereg-2026-kredit"


async def test_new_user_sees_role_menu_and_nothing_is_stored(svc):
    r = await svc.start(777)
    assert r.show_role_menu
    assert await svc.db.get_session(777) is None     # пока никто не выбрал - ничего не пишем


async def test_correct_code_grants_teacher_and_deletes_message(svc):
    await svc.begin_teacher_login(777)
    r = await svc.handle_text(777, CODE)
    assert "вошли как преподаватель" in r.text and r.delete_input
    assert await svc.is_teacher(777)
    assert await svc.db.is_teacher(777)              # записано в базу, переживет перезапуск


async def test_wrong_code_rejected_with_attempt_counter(svc):
    await svc.begin_teacher_login(777)
    r = await svc.handle_text(777, "неверный")
    assert "неверный" in r.text.lower() and "Осталось попыток: 4" in r.text and r.delete_input
    assert not await svc.is_teacher(777)


async def test_lockout_after_five_failures_even_with_right_code(svc):
    await svc.begin_teacher_login(777)
    for _ in range(5):
        await svc.handle_text(777, "мимо")
    r = await svc.handle_text(777, CODE)
    assert "Слишком много" in r.text
    assert not await svc.is_teacher(777)
    svc._clock = lambda t=svc._clock(): t + 601       # прошло больше 10 минут
    r = await svc.handle_text(777, CODE)
    assert await svc.is_teacher(777)


async def test_code_typed_without_pressing_button_is_just_text(svc):
    """Без кнопки «Преподаватель» набранный код роли не дает."""
    r = await svc.handle_text(777, CODE)
    assert not await svc.is_teacher(777)
    assert r.show_role_menu


async def test_code_login_disabled_when_no_code_configured(svc):
    svc._teacher_code = None
    r = await svc.begin_teacher_login(777)
    assert "отключен" in r.text and 777 not in svc._awaiting_code


async def test_code_is_never_stored_in_dialogs_or_prompts(svc, llm):
    await svc.begin_teacher_login(777)
    await svc.handle_text(777, CODE)
    assert await svc.db.get_messages(777) == []
    assert llm.calls == []


async def test_fixed_teacher_cannot_drop_role(svc):
    assert "нельзя" in await svc.drop_teacher_role(111)
    assert await svc.is_teacher(111)


async def test_reset_all_keeps_teachers(svc):
    await svc.db.add_teacher(777)
    await svc.db.reset_all()
    assert await svc.is_teacher(777)


# ---------- через настоящий диспетчер ----------
async def test_full_role_flow_in_telegram_layer(env):
    svc, say, press = env
    out = await say(STUDENT, "/export")                       # еще не преподаватель
    assert "Не знаю такой команды" in out[0].text
    out = await press(STUDENT, "role:teacher")
    assert "Введите код" in out[0].text
    await say(STUDENT, "неверный")
    out = await say(STUDENT, "/export")
    assert "Не знаю такой команды" in out[0].text             # по-прежнему студент
    await say(STUDENT, CODE)
    assert await svc.is_teacher(STUDENT)
    out = await say(STUDENT, "/teams")                        # команды преподавателя заработали
    assert "Этап:" in out[0].text
    out = await say(STUDENT, "/teachers")
    assert str(STUDENT) in out[0].text and "по коду" in out[0].text


async def test_teacher_command_with_code_in_one_line(env):
    svc, say, press = env
    await say(STUDENT, f"/teacher {CODE}")
    assert await svc.is_teacher(STUDENT)


async def test_teacher_can_revoke_another_teacher(env):
    svc, say, press = env
    await svc.db.add_teacher(STUDENT)
    out = await say(TEACHER, f"/remove_teacher {STUDENT}")
    assert "Роль снята" in out[0].text
    assert not await svc.is_teacher(STUDENT)
    out = await say(TEACHER, f"/remove_teacher {TEACHER}")     # фиксированный ID снять нельзя
    assert "настройках" in out[0].text and await svc.is_teacher(TEACHER)


async def test_teacher_plain_text_gets_hint(env):
    svc, say, press = env
    out = await say(TEACHER, "привет")
    assert "преподаватель" in out[0].text
