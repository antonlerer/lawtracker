"""Клиент GigaChat API (REST через httpx).

Как это работает:
1. По «ключу авторизации» получаем токен доступа (живет ~30 минут): POST на OAuth-адрес.
2. С токеном вызываем чат: POST /chat/completions.

ВАЖНО: адреса и поля написаны по документации GigaChat API (developers.sber.ru/docs/ru/gigachat),
как я ее помню. Из среды разработки до серверов Сбера достучаться нельзя, поэтому вживую клиент
не проверялся - см. раздел «Что проверить» в README.md.

Проверка TLS-сертификатов ВКЛЮЧЕНА. Сервера Сбера используют корневой сертификат Минцифры,
которого нет в стандартном наборе; его нужно подключить через GIGACHAT_CA_BUNDLE (см. README).
"""
from __future__ import annotations

import asyncio
import logging
import ssl
import time
import uuid
from typing import Protocol

import httpx

log = logging.getLogger(__name__)

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
CHAT_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"


class LLMError(Exception):
    """Любой сбой обращения к модели. Текст безопасно показывать студенту."""


class LLM(Protocol):
    async def chat(self, system: str, history: list[dict], user_text: str) -> str: ...
    async def aclose(self) -> None: ...


def build_ssl_context(ca_bundle: str | None) -> ssl.SSLContext:
    """Обычные системные сертификаты + (по желанию) корневой сертификат Минцифры. Проверка не отключается."""
    ctx = ssl.create_default_context()
    if ca_bundle:
        try:
            ctx.load_verify_locations(cafile=ca_bundle)
        except (OSError, ssl.SSLError) as e:
            raise LLMError(f"Не удалось прочитать файл сертификатов {ca_bundle}: {e}") from None
    return ctx


class GigaChatClient:
    def __init__(
        self,
        auth_key: str,
        scope: str = "GIGACHAT_API_PERS",
        model: str = "GigaChat",
        ca_bundle: str | None = None,
        timeout: float = 45.0,
        transport: httpx.AsyncBaseTransport | None = None,  # для тестов
    ):
        self._auth_key = auth_key
        self._scope = scope
        self._model = model
        self._ssl_ctx = build_ssl_context(ca_bundle)
        self._http = httpx.AsyncClient(verify=self._ssl_ctx, timeout=timeout, transport=transport)
        self._token: str | None = None
        self._token_expires = 0.0  # time.time() в секундах
        self._token_lock = asyncio.Lock()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _get_token(self, force: bool = False) -> str:
        async with self._token_lock:
            if not force and self._token and time.time() < self._token_expires - 60:
                return self._token
            try:
                r = await self._http.post(
                    OAUTH_URL,
                    headers={
                        "Authorization": f"Basic {self._auth_key}",
                        "RqUID": str(uuid.uuid4()),
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Accept": "application/json",
                    },
                    data={"scope": self._scope},
                )
            except httpx.HTTPError as e:
                log.error("GigaChat OAuth: сетевая ошибка %s", type(e).__name__)
                raise LLMError("Нет связи с сервисом авторизации модели") from None
            if r.status_code != 200:
                log.error("GigaChat OAuth: HTTP %s %s", r.status_code, r.text[:200])
                raise LLMError("Сервис модели отклонил авторизацию")
            try:
                data = r.json()
                self._token = data["access_token"]
                # expires_at - момент окончания в миллисекундах (по документации)
                self._token_expires = float(data["expires_at"]) / 1000.0
            except (ValueError, KeyError, TypeError):
                log.error("GigaChat OAuth: неожиданный ответ")
                raise LLMError("Неожиданный ответ сервиса авторизации") from None
            return self._token

    async def chat(self, system: str, history: list[dict], user_text: str) -> str:
        messages = [{"role": "system", "content": system}, *history, {"role": "user", "content": user_text}]
        payload = {"model": self._model, "messages": messages, "temperature": 0.4, "max_tokens": 400}

        for attempt in (1, 2):
            token = await self._get_token(force=(attempt == 2))
            try:
                r = await self._http.post(
                    CHAT_URL,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                    json=payload,
                )
            except httpx.HTTPError as e:
                log.error("GigaChat chat: сетевая ошибка %s", type(e).__name__)
                raise LLMError("Нет связи с моделью") from None
            if r.status_code == 401 and attempt == 1:
                continue  # токен мог протухнуть - берем новый и повторяем один раз
            break

        if r.status_code != 200:
            log.error("GigaChat chat: HTTP %s %s", r.status_code, r.text[:200])
            raise LLMError("Модель сейчас недоступна" if r.status_code >= 500 or r.status_code == 429
                           else "Модель отклонила запрос")
        try:
            text = r.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            log.error("GigaChat chat: неожиданный формат ответа")
            raise LLMError("Неожиданный ответ модели") from None
        if not isinstance(text, str) or not text.strip():
            raise LLMError("Модель вернула пустой ответ")
        return text.strip()
