"""Настройки бота. Все секреты берутся из файла .env (в git он не попадает)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


class ConfigError(Exception):
    """Понятная ошибка настройки: покажем ее человеку и остановимся."""


def _int(env: Mapping[str, str], key: str, default: int) -> int:
    raw = env.get(key, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{key} должно быть целым числом, а там: {raw!r}") from None
    if value < 1:
        raise ConfigError(f"{key} должно быть больше нуля")
    return value


@dataclass(frozen=True)
class Config:
    bot_token: str
    teacher_ids: frozenset[int]
    teacher_code: str | None
    gigachat_auth_key: str
    gigachat_scope: str
    gigachat_model: str
    gigachat_ca_bundle: str | None
    db_path: str
    cases_path: str
    max_questions: int
    max_offers: int

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Config":
        token = env.get("BOT_TOKEN", "").strip()
        if not token:
            raise ConfigError("В .env не заполнен BOT_TOKEN (токен от @BotFather)")

        raw_ids = env.get("TEACHER_IDS", "").replace(";", ",")
        ids: set[int] = set()
        for part in raw_ids.split(","):
            part = part.strip()
            if not part:
                continue
            if not part.lstrip("-").isdigit():
                raise ConfigError(f"TEACHER_IDS: {part!r} - это не число. Нужен числовой Telegram ID")
            ids.add(int(part))
        code = env.get("TEACHER_CODE", "").strip()
        if code and len(code) < 8:
            raise ConfigError("TEACHER_CODE слишком короткий: нужно минимум 8 знаков")
        if not ids and not code:
            raise ConfigError(
                "В .env нужно заполнить TEACHER_CODE (секретный код, по которому преподаватель "
                "получает доступ в боте) или TEACHER_IDS (числовые Telegram ID преподавателей)"
            )

        key = env.get("GIGACHAT_AUTH_KEY", "").strip()
        if not key:
            raise ConfigError("В .env не заполнен GIGACHAT_AUTH_KEY (ключ авторизации GigaChat API)")

        return cls(
            bot_token=token,
            teacher_ids=frozenset(ids),
            teacher_code=code or None,
            gigachat_auth_key=key,
            gigachat_scope=env.get("GIGACHAT_SCOPE", "").strip() or "GIGACHAT_API_PERS",
            gigachat_model=env.get("GIGACHAT_MODEL", "").strip() or "GigaChat",
            gigachat_ca_bundle=env.get("GIGACHAT_CA_BUNDLE", "").strip() or None,
            db_path=env.get("DB_PATH", "").strip() or "data/bot.sqlite3",
            cases_path=env.get("CASES_PATH", "").strip() or "cases.json",
            max_questions=_int(env, "MAX_QUESTIONS", 7),
            max_offers=_int(env, "MAX_OFFERS", 5),
        )
