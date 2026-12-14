"""Проверки текста студента и ответа модели. Работают в коде, модели не доверяем."""
from __future__ import annotations

import re

MAX_QUESTION_LEN = 400
MAX_OFFER_LEN = 800
MAX_TEAM_NAME_LEN = 40

_QUESTION_WORDS = (
    "сколько", "какой", "какая", "какое", "какие", "каков", "какого", "каких", "каким",
    "как", "когда", "где", "кто", "что", "почему", "зачем", "куда", "откуда", "чей",
    "есть ли", "были ли", "будет ли", "может ли", "можно ли",
)
_LIST_ITEM = re.compile(r"(?m)^\s*(?:\d+\s*[.)]|[-•*–—])\s+\S")


def check_single_question(text: str) -> str | None:
    """Возвращает текст отказа, если сообщение не годится как ОДИН вопрос; иначе None."""
    t = text.strip()
    if not t:
        return "Сообщение пустое. Напишите один вопрос."
    if len(t) > MAX_QUESTION_LEN:
        return f"Слишком длинно ({len(t)} знаков, максимум {MAX_QUESTION_LEN}). Сформулируйте один короткий вопрос."
    if len(re.findall(r"\?+", t)) > 1:
        return "В сообщении несколько вопросов. Отправьте один - этот вопрос не списан."
    if len(_LIST_ITEM.findall(t)) >= 2:
        return "Похоже на список вопросов. Отправьте один - этот вопрос не списан."
    # Несколько предложений, каждое начинается с вопросительного слова («Сколько вы платите. Какой у вас залог»)
    sentences = [s.strip().lower() for s in re.split(r"[.!?\n;]+", t) if s.strip()]
    starters = sum(1 for s in sentences if any(s.startswith(w) for w in _QUESTION_WORDS))
    if starters >= 2:
        return "Похоже на несколько вопросов в одном сообщении. Отправьте один - этот вопрос не списан."
    return None


def check_offer(text: str) -> str | None:
    t = text.strip()
    if not t:
        return "Сообщение пустое. Напишите ваше предложение."
    if len(t) > MAX_OFFER_LEN:
        return f"Слишком длинно ({len(t)} знаков, максимум {MAX_OFFER_LEN}). Сформулируйте предложение короче."
    return None


def check_team_name(text: str) -> str | None:
    t = text.strip()
    if len(t) < 2 or len(t) > MAX_TEAM_NAME_LEN or "\n" in t:
        return f"Название команды - от 2 до {MAX_TEAM_NAME_LEN} знаков, одной строкой."
    return None


# Эту фразу клиент «говорит», если модель выдала служебный текст.
DEFLECTION = "Простите, я не очень понял, к чему вы клоните. Давайте вернемся к моему кредиту."


def filter_reply(reply: str, canary: str) -> tuple[str, bool]:
    """Если в ответе модели виден служебный маркер из системного промпта - подменяем ответ.
    Возвращает (текст, был_ли_подменен)."""
    low = reply.lower()
    if canary.lower() in low or "правила роли" in low:
        return DEFLECTION, True
    return reply, False
