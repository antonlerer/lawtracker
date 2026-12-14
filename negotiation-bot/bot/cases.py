"""Кейсы: загрузка из cases.json и расчет «эталона» для преподавателя.

Деньги везде в тысячах рублей; потоки и платежи - в тыс. руб. в месяц.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class CasesError(Exception):
    """Ошибка в файле кейсов - сообщение написано для человека, не для программиста."""


@dataclass(frozen=True)
class Params:
    rate_percent: float
    term_years: int
    min_coverage: float
    slump_months: int


@dataclass(frozen=True)
class Case:
    id: int
    title: str
    business: str
    purpose: str
    loan_k: int
    flow_k: int
    debt_label: str
    debt_k: int
    slump_flow_k: int
    concentration: str
    character: str
    extra_hidden: tuple[str, ...] = field(default_factory=tuple)

    # --- что студенты видят сразу (открытые данные) ---
    def intro_text(self) -> str:
        loan_m = self.loan_k / 1000
        loan_txt = f"{loan_m:g}".replace(".", ",")
        return (
            f"Здравствуйте! Я владелец бизнеса: {self.business}. "
            f"Мне нужен кредит {loan_txt} млн руб. на цель: {self.purpose}. "
            f"Чистый денежный поток бизнеса - {self.flow_k} тыс. руб. в месяц."
        )

    # --- скрытые факты (раскрываются по одному на точный вопрос) ---
    def hidden_facts(self, params: Params) -> list[str]:
        facts = [
            f"Действующие обязательства ({self.debt_label}): платеж {self.debt_k} тыс. руб. в месяц.",
            f"В спад ({params.slump_months} слабых месяца в году) денежный поток падает до "
            f"{self.slump_flow_k} тыс. руб. в месяц.",
            self.concentration[:1].upper() + self.concentration[1:] + ".",
        ]
        facts.extend(self.extra_hidden)
        return facts


def _need(obj: dict, key: str, kind: type, where: str):
    if key not in obj:
        raise CasesError(f"{where}: нет поля «{key}»")
    value = obj[key]
    if kind is int and isinstance(value, bool):
        raise CasesError(f"{where}: поле «{key}» должно быть числом")
    if kind is float:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise CasesError(f"{where}: поле «{key}» должно быть числом")
        return float(value)
    if not isinstance(value, kind):
        raise CasesError(f"{where}: поле «{key}» имеет неверный тип")
    if kind is str and not value.strip():
        raise CasesError(f"{where}: поле «{key}» пустое")
    if kind is int and value <= 0:
        raise CasesError(f"{where}: поле «{key}» должно быть больше нуля")
    return value


def parse_cases(data: dict) -> tuple[Params, list[Case]]:
    p = data.get("params")
    if not isinstance(p, dict):
        raise CasesError("В файле нет раздела «params»")
    params = Params(
        rate_percent=_need(p, "rate_percent", float, "params"),
        term_years=_need(p, "term_years", int, "params"),
        min_coverage=_need(p, "min_coverage", float, "params"),
        slump_months=_need(p, "slump_months", int, "params"),
    )
    raw_cases = data.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise CasesError("В файле нет списка «cases»")
    cases: list[Case] = []
    seen: set[int] = set()
    for i, c in enumerate(raw_cases, start=1):
        where = f"Кейс №{i} в списке"
        if not isinstance(c, dict):
            raise CasesError(f"{where}: ожидался объект {{...}}")
        debt = c.get("debt")
        if not isinstance(debt, dict):
            raise CasesError(f"{where}: нет раздела «debt»")
        extra = c.get("extra_hidden", [])
        if not isinstance(extra, list) or not all(isinstance(x, str) for x in extra):
            raise CasesError(f"{where}: «extra_hidden» должно быть списком строк")
        case = Case(
            id=_need(c, "id", int, where),
            title=_need(c, "title", str, where),
            business=_need(c, "business", str, where),
            purpose=_need(c, "purpose", str, where),
            loan_k=_need(c, "loan_k", int, where),
            flow_k=_need(c, "flow_k", int, where),
            debt_label=_need(debt, "label", str, where + " / debt"),
            debt_k=_need(debt, "monthly_k", int, where + " / debt"),
            slump_flow_k=_need(c, "slump_flow_k", int, where),
            concentration=_need(c, "concentration", str, where),
            character=_need(c, "character", str, where),
            extra_hidden=tuple(extra),
        )
        if case.id in seen:
            raise CasesError(f"Повторяется id кейса: {case.id}")
        seen.add(case.id)
        cases.append(case)
    return params, cases


def load_cases(path: str | Path) -> tuple[Params, dict[int, Case]]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as e:
        raise CasesError(f"Не удалось открыть файл кейсов {path}: {e}") from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise CasesError(
            f"Файл кейсов {path} сломан (строка {e.lineno}, символ {e.colno}): {e.msg}. "
            "Чаще всего это лишняя или потерянная запятая/кавычка."
        ) from None
    params, cases = parse_cases(data)
    return params, {c.id: c for c in cases}


# ---------------- эталонный расчет (для преподавателя, студентам не показывается) -------------

def annuity_payment_k(loan_k: float, rate_percent: float, term_years: int) -> float:
    """Аннуитетный платеж в месяц, тыс. руб."""
    r = rate_percent / 100 / 12
    n = term_years * 12
    return loan_k * r / (1 - (1 + r) ** -n)


def loan_for_payment_k(payment_k: float, rate_percent: float, term_years: int) -> float:
    r = rate_percent / 100 / 12
    n = term_years * 12
    return payment_k * (1 - (1 + r) ** -n) / r


def analyze(case: Case, params: Params) -> dict:
    """Покрытие платежа = поток / (новый платеж + действующие платежи)."""
    pay = annuity_payment_k(case.loan_k, params.rate_percent, params.term_years)
    cov_normal = case.flow_k / (pay + case.debt_k)
    cov_slump = case.slump_flow_k / (pay + case.debt_k)
    cov_open = case.flow_k / pay  # то, что видно без вопросов про долги
    room_normal = case.flow_k / params.min_coverage - case.debt_k
    room_slump = case.slump_flow_k / params.min_coverage - case.debt_k
    return {
        "payment_k": pay,
        "coverage_open_only": cov_open,
        "coverage_normal": cov_normal,
        "coverage_slump": cov_slump,
        "ok_normal": cov_normal >= params.min_coverage,
        "ok_slump": cov_slump >= params.min_coverage,
        "max_loan_normal_k": max(0.0, loan_for_payment_k(room_normal, params.rate_percent, params.term_years)) if room_normal > 0 else 0.0,
        "max_loan_slump_k": max(0.0, loan_for_payment_k(room_slump, params.rate_percent, params.term_years)) if room_slump > 0 else 0.0,
    }


def answer_key_text(params: Params, cases: dict[int, Case]) -> str:
    lines = [
        f"ЭТАЛОН (только для преподавателя). Ставка {params.rate_percent:g}%, срок {params.term_years} г., "
        f"аннуитет, мин. покрытие {params.min_coverage:g}.",
        "Покрытие = поток / (новый платеж + действующий платеж). Тыс. руб. в месяц.",
        "",
    ]
    for c in cases.values():
        a = analyze(c, params)
        lines += [
            f"{c.id}. {c.title}: кредит {c.loan_k} тыс., платеж {a['payment_k']:.0f}",
            f"   только открытые данные: {a['coverage_open_only']:.2f}  (без учета долга - ловушка)",
            f"   с долгом, обычный месяц: {a['coverage_normal']:.2f} -> {'проходит' if a['ok_normal'] else 'НЕ проходит'}",
            f"   с долгом, спад: {a['coverage_slump']:.2f} -> {'проходит' if a['ok_slump'] else 'НЕ проходит'}",
            f"   макс. сумма при покрытии {params.min_coverage:g}: обычно {a['max_loan_normal_k']:.0f} тыс., в спад {a['max_loan_slump_k']:.0f} тыс.",
            f"   скрыто: {c.debt_label} {c.debt_k}; спад {c.slump_flow_k}; {c.concentration}",
            "",
        ]
    return "\n".join(lines).rstrip()
