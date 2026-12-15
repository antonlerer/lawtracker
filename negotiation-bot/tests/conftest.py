import asyncio
from pathlib import Path

import pytest

from bot.cases import load_cases
from bot.db import Database
from bot.llm import LLMError
from bot.service import Service

CASES_PATH = Path(__file__).resolve().parent.parent / "cases.json"


class FakeLLM:
    """Подставная «модель»: запоминает, что ей отправили, и может ломаться по команде."""

    def __init__(self):
        self.calls: list[dict] = []
        self.fail_next = 0
        self.delay = 0.0
        self.reply = "Ответ клиента."

    async def chat(self, system, history, user_text):
        self.calls.append({"system": system, "history": list(history), "user": user_text})
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.fail_next:
            self.fail_next -= 1
            raise LLMError("тестовый сбой")
        return self.reply

    async def aclose(self):
        pass


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
async def svc(llm):
    params, cases = load_cases(CASES_PATH)
    db = Database(":memory:")
    await db.open()
    yield Service(db, llm, params, cases, max_questions=7, max_offers=5, canary="KOD-TEST123",
                  teacher_ids=frozenset({111}), teacher_code="Pereg-2026-kredit")
    await db.close()


async def enroll(svc: Service, uid: int, team: str, case_id: int, stage: str | None = "questions"):
    """Быстро провести команду через регистрацию: имя -> кейс -> (этап)."""
    await svc.choose_student(uid)
    await svc.handle_text(uid, team)
    await svc.confirm_case(uid, case_id)
    if stage:
        await svc.set_stage(stage)
