"""Конфигурация, кейсы, права преподавателя, клиент GigaChat."""
import json
import ssl

import httpx
import pytest

from bot.cases import CasesError, analyze, load_cases, parse_cases
from bot.config import Config, ConfigError
from bot.llm import CHAT_URL, OAUTH_URL, GigaChatClient, LLMError
from tests.conftest import CASES_PATH

ENV = {"BOT_TOKEN": "t", "TEACHER_IDS": "111, 222", "GIGACHAT_AUTH_KEY": "k"}


def test_config_ok_and_defaults():
    c = Config.from_env(ENV)
    assert c.teacher_ids == frozenset({111, 222})
    assert (c.max_questions, c.max_offers) == (7, 5)
    assert c.gigachat_scope == "GIGACHAT_API_PERS"


@pytest.mark.parametrize("drop", ["BOT_TOKEN", "TEACHER_IDS", "GIGACHAT_AUTH_KEY"])
def test_config_missing_required(drop):
    env = {k: v for k, v in ENV.items() if k != drop}
    with pytest.raises(ConfigError):
        Config.from_env(env)


def test_config_teacher_code_alone_is_enough_and_must_be_long():
    env = {"BOT_TOKEN": "t", "GIGACHAT_AUTH_KEY": "k", "TEACHER_CODE": "Pereg-2026-kredit"}
    c = Config.from_env(env)
    assert c.teacher_code == "Pereg-2026-kredit" and c.teacher_ids == frozenset()
    with pytest.raises(ConfigError, match="короткий"):
        Config.from_env({**env, "TEACHER_CODE": "abc"})


def test_config_bad_teacher_id():
    with pytest.raises(ConfigError):
        Config.from_env({**ENV, "TEACHER_IDS": "@teacher"})


def test_shipped_cases_match_the_assignment():
    params, cases = load_cases(CASES_PATH)
    assert (params.rate_percent, params.term_years, params.min_coverage, params.slump_months) == (24, 3, 1.3, 3)
    got = {c.id: (c.loan_k, c.flow_k, c.debt_k, c.slump_flow_k) for c in cases.values()}
    assert got == {
        1: (6000, 350, 80, 250),
        2: (5000, 300, 70, 220),
        3: (9000, 520, 100, 360),
        4: (4000, 240, 50, 180),
        5: (3000, 180, 35, 125),
    }


def test_answer_key_every_case_fails_with_hidden_data():
    params, cases = load_cases(CASES_PATH)
    for c in cases.values():
        a = analyze(c, params)
        assert a["coverage_open_only"] >= 1.3   # по открытым данным все выглядит нормально
        assert not a["ok_normal"] and not a["ok_slump"]  # а с учетом долга - нет


def test_bad_case_file_gives_readable_errors(tmp_path):
    p = tmp_path / "c.json"
    p.write_text("{ сломано", encoding="utf-8")
    with pytest.raises(CasesError, match="сломан"):
        load_cases(p)
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    del data["cases"][0]["flow_k"]
    with pytest.raises(CasesError, match="flow_k"):
        parse_cases(data)
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    data["cases"][1]["id"] = 1
    with pytest.raises(CasesError, match="Повторяется"):
        parse_cases(data)


# ---------- клиент GigaChat на подставном транспорте (в интернет не ходит) ----------
def make_client(handler):
    return GigaChatClient("KEY", transport=httpx.MockTransport(handler))


def ok_token():
    return httpx.Response(200, json={"access_token": "T1", "expires_at": 9_999_999_999_000})


async def test_client_verifies_tls():
    c = make_client(lambda r: ok_token())
    assert c._ssl_ctx.verify_mode == ssl.CERT_REQUIRED and c._ssl_ctx.check_hostname
    await c.aclose()


async def test_client_happy_path_and_token_cached():
    seen = {"oauth": 0}

    def handler(req: httpx.Request):
        if str(req.url) == OAUTH_URL:
            seen["oauth"] += 1
            assert req.headers["Authorization"] == "Basic KEY" and "RqUID" in req.headers
            return ok_token()
        assert str(req.url) == CHAT_URL and req.headers["Authorization"] == "Bearer T1"
        body = json.loads(req.content)
        assert body["messages"][0]["role"] == "system" and body["messages"][-1]["content"] == "Привет?"
        return httpx.Response(200, json={"choices": [{"message": {"content": " Здравствуйте "}}]})

    c = make_client(handler)
    assert await c.chat("sys", [], "Привет?") == "Здравствуйте"
    await c.chat("sys", [], "Привет?")
    assert seen["oauth"] == 1
    await c.aclose()


async def test_client_refreshes_token_once_on_401():
    tokens = iter(["OLD", "NEW"])

    def handler(req):
        if str(req.url) == OAUTH_URL:
            return httpx.Response(200, json={"access_token": next(tokens), "expires_at": 9_999_999_999_000})
        if req.headers["Authorization"] == "Bearer OLD":
            return httpx.Response(401)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ок"}}]})

    c = make_client(handler)
    assert await c.chat("s", [], "q") == "ок"
    await c.aclose()


@pytest.mark.parametrize("resp", [
    httpx.Response(500, text="boom"),
    httpx.Response(429),
    httpx.Response(200, json={"oops": 1}),
    httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]}),
    httpx.Response(200, text="не json"),
])
async def test_client_maps_failures_to_llmerror(resp):
    def handler(req):
        return ok_token() if str(req.url) == OAUTH_URL else resp

    c = make_client(handler)
    with pytest.raises(LLMError):
        await c.chat("s", [], "q")
    await c.aclose()


async def test_client_network_error_and_bad_auth():
    def boom(req):
        raise httpx.ConnectError("down")

    c = make_client(boom)
    with pytest.raises(LLMError):
        await c.chat("s", [], "q")
    await c.aclose()

    c = make_client(lambda r: httpx.Response(401))
    with pytest.raises(LLMError):
        await c.chat("s", [], "q")
    await c.aclose()


def test_missing_ca_bundle_is_an_error_not_silent_fallback():
    with pytest.raises(LLMError):
        GigaChatClient("K", ca_bundle="/nonexistent/ca.pem")
