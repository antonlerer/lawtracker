"""Ядро бота: этапы, лимиты, вызов модели. Здесь нет ничего про Telegram - поэтому это легко тестировать.

Главные правила:
* Счетчики ведет код (таблица sessions), модель про них ничего не знает.
* Вопрос/предложение списывается ТОЛЬКО после успешного ответа модели.
* Для каждого студента запросы идут строго по очереди (замок), чтобы два быстрых сообщения
  подряд не проскочили мимо лимита.
* Модель получает данные только кейса этой команды и только переписку этой команды.
"""
from __future__ import annotations

import asyncio
import hmac
import logging
import secrets
import time
from dataclasses import dataclass

from .cases import Case, Params
from .db import STAGES, Database
from .guards import (
    check_offer,
    check_single_question,
    check_team_name,
    filter_reply,
)
from .llm import LLM, LLMError
from .prompts import build_system_prompt

log = logging.getLogger(__name__)

STAGE_TITLES = {"closed": "закрыто", "questions": "вопросы", "bargain": "торг"}


MAX_CODE_FAILS = 5        # столько неверных кодов подряд...
CODE_LOCK_SECONDS = 600   # ...и вход по коду блокируется на 10 минут


@dataclass
class Reply:
    text: str
    show_case_menu: bool = False
    show_role_menu: bool = False   # кнопки «Студент / Преподаватель»
    delete_input: bool = False     # удалить сообщение пользователя из чата (там мог быть код)


class Service:
    def __init__(
        self,
        db: Database,
        llm: LLM,
        params: Params,
        cases: dict[int, Case],
        max_questions: int = 7,
        max_offers: int = 5,
        canary: str | None = None,
        teacher_ids: frozenset[int] = frozenset(),
        teacher_code: str | None = None,
    ):
        self.db = db
        self.llm = llm
        self.params = params
        self.cases = cases
        self.max_questions = max_questions
        self.max_offers = max_offers
        self.canary = canary or "KOD-" + secrets.token_hex(6)
        self._locks: dict[int, asyncio.Lock] = {}
        self.fixed_teacher_ids = frozenset(teacher_ids)  # из .env, отозвать из бота нельзя
        self._teacher_code = teacher_code
        self._awaiting_code: set[int] = set()
        self._code_fails: dict[int, list[float]] = {}
        self._clock = time.monotonic  # подменяется в тестах

    def _lock(self, uid: int) -> asyncio.Lock:
        return self._locks.setdefault(uid, asyncio.Lock())

    # ---------- вход в систему: команда -> кейс ----------
    async def start(self, uid: int) -> Reply:
        self._awaiting_code.discard(uid)
        if await self.db.get_session(uid) is None:
            return Reply(
                "Добро пожаловать в «Трудные переговоры»!\nКто вы?",
                show_role_menu=True,
            )
        return await self._student_start(uid)

    async def choose_student(self, uid: int) -> Reply:
        if await self.is_teacher(uid):
            return Reply("Вы уже вошли как преподаватель. Команды: /help. Чтобы стать студентом, "
                         "отправьте /student (или зайдите с другого аккаунта).")
        self._awaiting_code.discard(uid)
        return await self._student_start(uid)

    async def _student_start(self, uid: int) -> Reply:
        s = await self.db.get_or_create_session(uid)
        if s.team_name is None:
            return Reply(
                "Добро пожаловать на семинар «Трудные переговоры»!\n"
                "Вы - кредитные менеджеры банка, ИИ играет клиента, который просит кредит.\n\n"
                "Введите название вашей команды (без фамилий и личных данных):"
            )
        if s.case_id is None:
            return Reply(f"Команда «{s.team_name}». Выберите выданный вам кейс:", show_case_menu=True)
        return Reply(await self.status_text(uid))

    # ---------- роли ----------
    async def is_teacher(self, uid: int) -> bool:
        return uid in self.fixed_teacher_ids or await self.db.is_teacher(uid)

    async def begin_teacher_login(self, uid: int) -> Reply:
        if await self.is_teacher(uid):
            return Reply("Вы уже преподаватель. Команды: /help.")
        if not self._teacher_code:
            return Reply("Вход по коду отключен. Попросите администратора добавить ваш Telegram ID в настройки бота.")
        self._awaiting_code.add(uid)
        return Reply("Введите код преподавателя одним сообщением. Я сразу удалю это сообщение из чата. "
                     "Отмена: /start")

    async def try_teacher_code(self, uid: int, code: str) -> Reply:
        """Проверка кода. Защита: сравнение за постоянное время, блокировка после 5 ошибок."""
        now = self._clock()
        fails = [t for t in self._code_fails.get(uid, []) if now - t < CODE_LOCK_SECONDS]
        if len(fails) >= MAX_CODE_FAILS:
            self._code_fails[uid] = fails
            wait = int((CODE_LOCK_SECONDS - (now - fails[0])) // 60) + 1
            return Reply(f"Слишком много неверных попыток. Повторите через {wait} мин.", delete_input=True)
        if not self._teacher_code:
            return Reply("Вход по коду отключен.", delete_input=True)
        if hmac.compare_digest(code.strip().encode("utf-8"), self._teacher_code.encode("utf-8")):
            self._awaiting_code.discard(uid)
            self._code_fails.pop(uid, None)
            await self.db.add_teacher(uid)
            log.info("Выдана роль преподавателя пользователю %s", uid)
            return Reply("Код верный. Вы вошли как преподаватель. Команды: /help", delete_input=True)
        fails.append(now)
        self._code_fails[uid] = fails
        left = MAX_CODE_FAILS - len(fails)
        log.warning("Неверный код преподавателя от %s (осталось попыток: %d)", uid, left)
        return Reply(f"Код неверный. Осталось попыток: {left}. Отмена: /start", delete_input=True)

    async def drop_teacher_role(self, uid: int) -> str:
        if uid in self.fixed_teacher_ids:
            return "Ваш ID записан в настройках бота (TEACHER_IDS), снять роль из бота нельзя."
        if await self.db.remove_teacher(uid):
            return "Роль преподавателя снята. Чтобы стать студентом, отправьте /start."
        return "У вас нет роли преподавателя."

    def case_titles(self) -> list[tuple[int, str]]:
        return [(c.id, c.title) for c in self.cases.values()]

    async def confirm_case(self, uid: int, case_id: int) -> Reply:
        s = await self.db.get_session(uid)
        if s is None or s.team_name is None:
            return Reply("Сначала нажмите /start и введите название команды.")
        case = self.cases.get(case_id)
        if case is None:
            return Reply("Такого кейса нет. Нажмите /start.")
        if s.case_id is not None:
            return Reply("Кейс уже выбран, сменить его нельзя. Если ошиблись - обратитесь к преподавателю.")
        if not await self.db.set_case_once(uid, case_id, case.intro_text()):
            return Reply("Кейс уже выбран, сменить его нельзя. Если ошиблись - обратитесь к преподавателю.")
        stage = await self.db.get_stage()
        hint = {
            "closed": "Этап пока закрыт - ждите сигнала преподавателя.",
            "questions": f"Этап «Вопросы» открыт. У вас {self.max_questions} вопросов. Задавайте по одному вопросу в сообщении.",
            "bargain": "Идет этап «Торг».",
        }[stage]
        return Reply(f"Кейс «{case.title}» закреплен за командой «{s.team_name}».\n\n"
                     f"Клиент:\n«{case.intro_text()}»\n\n{hint}")

    # ---------- статус ----------
    async def status_text(self, uid: int) -> str:
        s = await self.db.get_session(uid)
        stage = await self.db.get_stage()
        if s is None or s.team_name is None:
            return "Нажмите /start, чтобы начать."
        if s.case_id is None:
            return f"Команда «{s.team_name}». Кейс не выбран - нажмите /start."
        case = self.cases.get(s.case_id)
        title = case.title if case else f"№{s.case_id}"
        return (
            f"Команда «{s.team_name}», кейс «{title}».\n"
            f"Этап: {STAGE_TITLES[stage]}.\n"
            f"Вопросов осталось: {self.max_questions - s.questions_used} из {self.max_questions}.\n"
            f"Предложений осталось: {self.max_offers - s.offers_used} из {self.max_offers}."
        )

    # ---------- основной разговор ----------
    async def handle_text(self, uid: int, text: str) -> Reply:
        if uid in self._awaiting_code:
            return await self.try_teacher_code(uid, text)
        async with self._lock(uid):
            return await self._handle_text(uid, text)

    async def _handle_text(self, uid: int, text: str) -> Reply:
        s = await self.db.get_session(uid)
        if s is None:
            return await self.start(uid)  # человек написал, не нажав /start

        if s.team_name is None:
            err = check_team_name(text)
            if err:
                return Reply(err)
            await self.db.set_team_name(uid, text.strip())
            return Reply(f"Команда «{text.strip()}» записана. Выберите выданный вам кейс:", show_case_menu=True)

        if s.case_id is None:
            return Reply("Сначала выберите кейс кнопкой ниже.", show_case_menu=True)
        case = self.cases.get(s.case_id)
        if case is None:
            return Reply("Не нашел ваш кейс в списке. Обратитесь к преподавателю.")

        stage = await self.db.get_stage()
        if stage == "closed":
            return Reply("Этап сейчас закрыт. Ждите сигнала преподавателя.")

        if stage == "questions":
            if s.questions_used >= self.max_questions:
                return Reply("Лимит вопросов исчерпан. Ждите этап «Торг».")
            err = check_single_question(text)
            limit, used = self.max_questions, s.questions_used
            noun = "вопросов"
        else:  # bargain
            if s.offers_used >= self.max_offers:
                return Reply("Все предложения использованы. Переговоры завершены.")
            err = check_offer(text)
            limit, used = self.max_offers, s.offers_used
            noun = "предложений"
        if err:
            return Reply(err)  # отказ до обращения к модели, ничего не списано

        history = [
            {"role": m.role, "content": m.content}
            for m in await self.db.get_messages(uid)
            if m.stage != "intro"
        ]
        system = build_system_prompt(case, self.params, stage, self.canary)
        try:
            raw = await self.llm.chat(system, history, text.strip())
        except LLMError as e:
            log.warning("LLM error for user %s: %s", uid, e)
            return Reply(f"Ошибка связи с клиентом ({e}). Ваш {'вопрос' if stage == 'questions' else 'ход'} "
                         f"не списан - отправьте сообщение еще раз.")

        answer, replaced = filter_reply(raw, self.canary)
        if replaced:
            log.warning("Служебный текст в ответе модели для user %s - ответ подменен", uid)

        if not await self.db.commit_exchange(uid, stage, text.strip(), answer, limit):
            return Reply("Лимит уже исчерпан.")
        left = limit - used - 1
        return Reply(f"{answer}\n\n— Осталось {noun}: {left} из {limit}")

    # ---------- для преподавателя ----------
    async def set_stage(self, stage: str) -> None:
        assert stage in STAGES
        await self.db.set_stage(stage)

    async def overview_text(self) -> str:
        stage = await self.db.get_stage()
        sessions = await self.db.list_sessions()
        lines = [f"Этап: {STAGE_TITLES[stage]}. Команд: {len(sessions)}.", ""]
        for s in sessions:
            case = self.cases.get(s.case_id) if s.case_id else None
            lines.append(
                f"{s.telegram_id} | {s.team_name or '(без названия)'} | "
                f"{case.title if case else 'кейс не выбран'} | "
                f"вопросы {s.questions_used}/{self.max_questions} | торг {s.offers_used}/{self.max_offers}"
            )
        return "\n".join(lines)

    async def export_text(self, only_uid: int | None = None) -> str:
        sessions = await self.db.list_sessions()
        if only_uid is not None:
            sessions = [s for s in sessions if s.telegram_id == only_uid]
        titles = {"intro": "Приветствие", "questions": "Вопросы", "bargain": "Торг"}
        out: list[str] = []
        for s in sessions:
            case = self.cases.get(s.case_id) if s.case_id else None
            out.append("=" * 70)
            out.append(f"Команда: {s.team_name or '-'} | Telegram ID: {s.telegram_id} | "
                       f"Кейс: {case.title if case else '-'}")
            out.append(f"Вопросов использовано: {s.questions_used}/{self.max_questions}; "
                       f"предложений: {s.offers_used}/{self.max_offers}")
            out.append("=" * 70)
            for m in await self.db.get_messages(s.telegram_id):
                who = "КЛИЕНТ " if m.role == "assistant" else "КОМАНДА"
                out.append(f"[{titles.get(m.stage, m.stage)}] {who}: {m.content}")
            out.append("")
        return "\n".join(out) if out else "Нет данных."
