"""Сбой API не списывает вопрос."""
from tests.conftest import enroll


async def test_api_error_does_not_consume_question(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    llm.fail_next = 1
    r = await svc.handle_text(1, "Какой у вас доход?")
    assert "не списан" in r.text
    s = await svc.db.get_session(1)
    assert s.questions_used == 0
    # в историю тоже ничего не попало (кроме приветствия)
    msgs = await svc.db.get_messages(1)
    assert [m.stage for m in msgs] == ["intro"]
    # повтор проходит и списывается один раз
    r = await svc.handle_text(1, "Какой у вас доход?")
    assert "Осталось вопросов: 6 из 7" in r.text
    assert (await svc.db.get_session(1)).questions_used == 1


async def test_api_error_does_not_consume_offer(svc, llm):
    await enroll(svc, 1, "Альфа", 1, stage="bargain")
    llm.fail_next = 3
    for _ in range(3):
        r = await svc.handle_text(1, "Предлагаю 5 млн")
        assert "не списан" in r.text
    assert (await svc.db.get_session(1)).offers_used == 0
    r = await svc.handle_text(1, "Предлагаю 5 млн")
    assert "Осталось предложений: 4 из 5" in r.text


async def test_failed_call_does_not_poison_history(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    llm.fail_next = 1
    await svc.handle_text(1, "Первый?")
    await svc.handle_text(1, "Второй?")
    # во втором обращении к модели истории от упавшего вызова нет
    assert llm.calls[-1]["history"] == []
