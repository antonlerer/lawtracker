"""Изоляция команд и кейсов."""
import re

from bot.cases import load_cases
from tests.conftest import CASES_PATH, enroll


async def test_prompt_contains_only_own_case(svc, llm):
    params, cases = load_cases(CASES_PATH)
    await enroll(svc, 1, "Альфа", 1)  # пекарня
    await svc.handle_text(1, "Какой у вас доход?")
    system = llm.calls[0]["system"]
    assert "пекарня" in system and "350" in system and "45%" in system
    # ни одной отличительной детали чужих кейсов
    for other in (2, 3, 4, 5):
        c = cases[other]
        for marker in (c.business, c.concentration):
            assert marker not in system, (other, marker)
    for foreign_number in ("220", "520", "360", "180", "125"):
        assert not re.search(rf"\b{foreign_number}\b", system), foreign_number


async def test_each_team_gets_its_own_case_and_history(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    await enroll(svc, 2, "Бета", 4)
    await svc.handle_text(1, "СЕКРЕТНАЯ-ФРАЗА-АЛЬФЫ: какой у вас доход?")
    await svc.handle_text(2, "Сколько человек у вас работает?")
    call_b = llm.calls[1]
    assert "стоматологическая клиника" in call_b["system"]
    assert "пекарня" not in call_b["system"]
    assert call_b["history"] == []  # переписка Альфы к Бете не попала
    assert "СЕКРЕТНАЯ-ФРАЗА-АЛЬФЫ" not in call_b["system"]
    assert all("СЕКРЕТНАЯ-ФРАЗА-АЛЬФЫ" not in m["content"] for m in call_b["history"])


async def test_counters_independent(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    await enroll(svc, 2, "Бета", 2)
    for i in range(7):
        await svc.handle_text(1, f"Вопрос {i}?")
    r = await svc.handle_text(2, "Один вопрос?")
    assert "Осталось вопросов: 6 из 7" in r.text
    assert (await svc.db.get_session(2)).questions_used == 1


async def test_history_is_sent_in_order_without_intro(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    llm.reply = "Ответ 1"
    await svc.handle_text(1, "Первый?")
    llm.reply = "Ответ 2"
    await svc.handle_text(1, "Второй?")
    assert llm.calls[1]["history"] == [
        {"role": "user", "content": "Первый?"},
        {"role": "assistant", "content": "Ответ 1"},
    ]


async def test_reset_removes_only_target_team(svc):
    await enroll(svc, 1, "Альфа", 1)
    await enroll(svc, 2, "Бета", 2)
    await svc.handle_text(1, "Вопрос?")
    await svc.handle_text(2, "Вопрос?")
    assert await svc.db.reset_session(1)
    assert await svc.db.get_session(1) is None
    assert await svc.db.get_messages(1) == []
    assert (await svc.db.get_session(2)).questions_used == 1
    assert len(await svc.db.get_messages(2)) == 3  # приветствие + вопрос + ответ
    # после сброса команда может зарегистрироваться заново и с другим кейсом
    await svc.choose_student(1)
    await svc.handle_text(1, "Альфа-2")
    r = await svc.confirm_case(1, 5)
    assert "Швейный цех" in r.text


async def test_export_contains_dialogs_with_team_and_case(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    llm.reply = "Мы пекарня."
    await svc.handle_text(1, "Чем вы занимаетесь?")
    text = await svc.export_text()
    assert "Команда: Альфа" in text and "Пекарня" in text
    assert "КОМАНДА: Чем вы занимаетесь?" in text and "КЛИЕНТ : Мы пекарня." in text
    assert await svc.export_text(only_uid=999) == "Нет данных."


async def test_session_survives_restart(tmp_path):
    from bot.db import Database
    path = str(tmp_path / "x.sqlite3")
    db = Database(path)
    await db.open()
    await db.get_or_create_session(7)
    await db.set_stage("questions")
    await db.close()
    db = Database(path)
    await db.open()
    assert (await db.get_session(7)) is not None
    assert await db.get_stage() == "questions"
    await db.close()
