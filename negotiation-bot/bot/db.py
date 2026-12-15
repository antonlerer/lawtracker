"""SQLite: сессии команд, переписка, этап семинара.

Храним только: Telegram ID, введенное название команды, номер кейса, счетчики и переписку.
Имен, телефонов и username из Telegram мы НЕ сохраняем.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

import aiosqlite

STAGES = ("closed", "questions", "bargain")

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    telegram_id    INTEGER PRIMARY KEY,
    team_name      TEXT,
    case_id        INTEGER,
    questions_used INTEGER NOT NULL DEFAULT 0,
    offers_used    INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER NOT NULL,
    stage       TEXT NOT NULL,      -- intro | questions | bargain
    role        TEXT NOT NULL,      -- user | assistant
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teachers (
    telegram_id INTEGER PRIMARY KEY,
    granted_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_user ON messages(telegram_id, id);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Session:
    telegram_id: int
    team_name: str | None
    case_id: int | None
    questions_used: int
    offers_used: int


@dataclass(frozen=True)
class Message:
    stage: str
    role: str
    content: str
    created_at: str


class Database:
    def __init__(self, path: str):
        self.path = path
        self._db: aiosqlite.Connection | None = None

    async def open(self) -> None:
        if self.path != ":memory:":
            folder = os.path.dirname(os.path.abspath(self.path))
            os.makedirs(folder, exist_ok=True)
        self._db = await aiosqlite.connect(self.path)
        await self._db.executescript(SCHEMA)
        await self._db.execute("INSERT OR IGNORE INTO settings(key, value) VALUES ('stage', 'closed')")
        await self._db.commit()
        if self.path != ":memory:":
            try:
                os.chmod(self.path, 0o600)  # файл читает только владелец
            except OSError:
                pass

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def db(self) -> aiosqlite.Connection:
        assert self._db is not None, "База не открыта"
        return self._db

    # ---------- этап ----------
    async def get_stage(self) -> str:
        async with self.db.execute("SELECT value FROM settings WHERE key='stage'") as cur:
            row = await cur.fetchone()
        return row[0] if row and row[0] in STAGES else "closed"

    async def set_stage(self, stage: str) -> None:
        if stage not in STAGES:
            raise ValueError(stage)
        await self.db.execute("UPDATE settings SET value=? WHERE key='stage'", (stage,))
        await self.db.commit()

    # ---------- сессии ----------
    @staticmethod
    def _row_to_session(row) -> Session:
        return Session(*row)

    async def get_session(self, tg_id: int) -> Session | None:
        async with self.db.execute(
            "SELECT telegram_id, team_name, case_id, questions_used, offers_used "
            "FROM sessions WHERE telegram_id=?", (tg_id,)
        ) as cur:
            row = await cur.fetchone()
        return self._row_to_session(row) if row else None

    async def get_or_create_session(self, tg_id: int) -> Session:
        await self.db.execute(
            "INSERT OR IGNORE INTO sessions(telegram_id, created_at) VALUES (?, ?)", (tg_id, _now())
        )
        await self.db.commit()
        s = await self.get_session(tg_id)
        assert s is not None
        return s

    async def set_team_name(self, tg_id: int, name: str) -> None:
        await self.db.execute("UPDATE sessions SET team_name=? WHERE telegram_id=?", (name, tg_id))
        await self.db.commit()

    async def set_case_once(self, tg_id: int, case_id: int, intro: str) -> bool:
        """Фиксирует кейс ОДИН раз (повторно сменить нельзя - только сброс преподавателем).
        Вместе с кейсом пишем приветствие клиента. Возвращает False, если кейс уже выбран."""
        cur = await self.db.execute(
            "UPDATE sessions SET case_id=? WHERE telegram_id=? AND case_id IS NULL", (case_id, tg_id)
        )
        if cur.rowcount != 1:
            await self.db.rollback()
            return False
        await self.db.execute(
            "INSERT INTO messages(telegram_id, stage, role, content, created_at) VALUES (?,?,?,?,?)",
            (tg_id, "intro", "assistant", intro, _now()),
        )
        await self.db.commit()
        return True

    async def commit_exchange(
        self, tg_id: int, stage: str, user_text: str, reply: str, limit: int
    ) -> bool:
        """Атомарно: +1 к счетчику этапа и запись пары «вопрос - ответ».
        Счетчик увеличивается только если лимит еще не исчерпан (вторая линия защиты)."""
        column = {"questions": "questions_used", "bargain": "offers_used"}[stage]
        cur = await self.db.execute(
            f"UPDATE sessions SET {column} = {column} + 1 WHERE telegram_id=? AND {column} < ?",
            (tg_id, limit),
        )
        if cur.rowcount != 1:
            await self.db.rollback()
            return False
        now = _now()
        await self.db.executemany(
            "INSERT INTO messages(telegram_id, stage, role, content, created_at) VALUES (?,?,?,?,?)",
            [(tg_id, stage, "user", user_text, now), (tg_id, stage, "assistant", reply, now)],
        )
        await self.db.commit()
        return True

    # ---------- переписка ----------
    async def get_messages(self, tg_id: int) -> list[Message]:
        async with self.db.execute(
            "SELECT stage, role, content, created_at FROM messages WHERE telegram_id=? ORDER BY id",
            (tg_id,),
        ) as cur:
            rows = await cur.fetchall()
        return [Message(*r) for r in rows]

    async def list_sessions(self) -> list[Session]:
        async with self.db.execute(
            "SELECT telegram_id, team_name, case_id, questions_used, offers_used "
            "FROM sessions ORDER BY created_at, telegram_id"
        ) as cur:
            rows = await cur.fetchall()
        return [self._row_to_session(r) for r in rows]

    # ---------- преподаватели ----------
    async def add_teacher(self, tg_id: int) -> None:
        await self.db.execute(
            "INSERT OR IGNORE INTO teachers(telegram_id, granted_at) VALUES (?, ?)", (tg_id, _now())
        )
        await self.db.commit()

    async def remove_teacher(self, tg_id: int) -> bool:
        cur = await self.db.execute("DELETE FROM teachers WHERE telegram_id=?", (tg_id,))
        await self.db.commit()
        return cur.rowcount > 0

    async def is_teacher(self, tg_id: int) -> bool:
        async with self.db.execute("SELECT 1 FROM teachers WHERE telegram_id=?", (tg_id,)) as cur:
            return await cur.fetchone() is not None

    async def list_teacher_ids(self) -> list[int]:
        async with self.db.execute("SELECT telegram_id FROM teachers ORDER BY granted_at, telegram_id") as cur:
            return [r[0] for r in await cur.fetchall()]

    # ---------- сброс ----------
    async def reset_session(self, tg_id: int) -> bool:
        cur = await self.db.execute("DELETE FROM sessions WHERE telegram_id=?", (tg_id,))
        await self.db.execute("DELETE FROM messages WHERE telegram_id=?", (tg_id,))
        await self.db.commit()
        return cur.rowcount > 0

    async def reset_all(self) -> int:
        cur = await self.db.execute("DELETE FROM sessions")
        await self.db.execute("DELETE FROM messages")
        await self.db.commit()
        return cur.rowcount
