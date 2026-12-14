"""Лимиты, этапы и счетчики ведет код."""
from tests.conftest import enroll


async def test_seven_questions_then_refusal(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    for i in range(7):
        r = await svc.handle_text(1, f"Вопрос номер {i}?")
        assert f"Осталось вопросов: {6 - i} из 7" in r.text
    assert len(llm.calls) == 7
    r = await svc.handle_text(1, "Восьмой вопрос?")
    assert "Лимит вопросов исчерпан" in r.text
    assert len(llm.calls) == 7  # к модели восьмой раз не обращались
    s = await svc.db.get_session(1)
    assert s.questions_used == 7


async def test_five_offers_then_refusal(svc, llm):
    await enroll(svc, 1, "Альфа", 1, stage="bargain")
    for i in range(5):
        r = await svc.handle_text(1, f"Предлагаю сумму {i} и поручительство")
        assert f"Осталось предложений: {4 - i} из 5" in r.text
    r = await svc.handle_text(1, "Шестое предложение")
    assert "Переговоры завершены" in r.text
    assert len(llm.calls) == 5


async def test_questions_and_offers_counted_separately(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    await svc.handle_text(1, "Какой у вас доход?")
    await svc.set_stage("bargain")
    await svc.handle_text(1, "Снижаем сумму до 4 млн")
    s = await svc.db.get_session(1)
    assert (s.questions_used, s.offers_used) == (1, 1)


async def test_closed_stage_blocks_without_model_call(svc, llm):
    await enroll(svc, 1, "Альфа", 1, stage="closed")
    r = await svc.handle_text(1, "Какой у вас доход?")
    assert "закрыт" in r.text
    assert llm.calls == []
    assert (await svc.db.get_session(1)).questions_used == 0


async def test_bargain_prompt_forbids_new_facts_and_questions_prompt_differs(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    await svc.handle_text(1, "Какой у вас доход?")
    await svc.set_stage("bargain")
    await svc.handle_text(1, "Предлагаю 5 млн под залог печи")
    assert "ЭТАП: ВОПРОСЫ" in llm.calls[0]["system"]
    assert "ЭТАП: ТОРГ" in llm.calls[1]["system"]


async def test_many_questions_in_one_message_rejected_and_not_charged(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    bad = [
        "Какой у вас доход? А долги есть?",
        "1. Какой доход\n2. Есть ли долги",
        "Сколько вы зарабатываете. Какие у вас долги. Кто покупатели",
    ]
    for text in bad:
        r = await svc.handle_text(1, text)
        assert "не списан" in r.text, text
    assert llm.calls == []
    assert (await svc.db.get_session(1)).questions_used == 0
    # а нормальный вопрос после отказов проходит и списывается ровно один раз
    r = await svc.handle_text(1, "Как давно работает ваш бизнес?")
    assert "Осталось вопросов: 6 из 7" in r.text


async def test_too_long_question_rejected(svc, llm):
    await enroll(svc, 1, "Альфа", 1)
    r = await svc.handle_text(1, "Какой доход " + "очень " * 100 + "?")
    assert "Слишком длинно" in r.text
    assert llm.calls == []


async def test_parallel_flood_cannot_exceed_limit(svc, llm):
    """10 одновременных сообщений - списано ровно 7, модель вызвана ровно 7 раз."""
    import asyncio
    await enroll(svc, 1, "Альфа", 1)
    llm.delay = 0.02
    results = await asyncio.gather(*(svc.handle_text(1, f"Вопрос {i}?") for i in range(10)))
    assert (await svc.db.get_session(1)).questions_used == 7
    assert len(llm.calls) == 7
    assert sum("Лимит вопросов исчерпан" in r.text for r in results) == 3


async def test_case_cannot_be_changed_after_confirm(svc):
    await enroll(svc, 1, "Альфа", 1, stage=None)
    r = await svc.confirm_case(1, 2)
    assert "сменить его нельзя" in r.text
    assert (await svc.db.get_session(1)).case_id == 1
