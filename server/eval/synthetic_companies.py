"""Проверка подбора изменений на 10 вымышленных компаниях.

Запуск (из папки server):  python eval/synthetic_companies.py [--json out.json]

Что проверяется: решение «касается ли изменение компании» (поле personal в ленте) на 11 демо-изменениях,
итого 110 решений. Весь путь настоящий: регистрация, профиль по 10 шагам через API, лента.
Эталон (EXPECTED) составлен по описанию «Кого касается» каждого изменения и описанию компании, ДО запуска,
не юристом. Это проверка согласованности правил на синтетических данных, а не точность ИИ на реальных актах.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from seed.load import load_demo_changes  # noqa: E402

TODAY = date(2026, 12, 7)
CH = ["pd-local", "consent", "foreign-report", "cargo", "remote-work", "hr-docs", "ads-mark", "ved", "med-lic",
      "small-tax", "ai-draft"]


def inn(seed: int) -> str:
    d = [int(x) for x in f"{7700000000 + seed * 137:010d}"[:9]]
    k = sum(a * b for a, b in zip(d, [2, 4, 10, 3, 5, 9, 4, 6, 8])) % 11 % 10
    return "".join(map(str, d)) + str(k)


def co(name, form, size, industry, activities, regions, headcount, *, branches="no", foreign_share=False, entities=1,
       remote=False, foreign_staff=False, licenses=(), pd=(False, False, False, False), ved=(False, False), digital=()):
    return dict(name=name, form=form, size=size, industry=industry, activities=list(activities), regions=list(regions),
                headcount=headcount, branches=branches, foreign_share=foreign_share, entities=entities, remote=remote,
                foreign_staff=foreign_staff, licenses=list(licenses), pd_customers=pd[0], pd_employees=pd[1],
                pd_external=pd[2], pd_cross=pd[3], ved_export=ved[0], ved_import=ved[1], digital=list(digital))


# Эталон: 1 — изменение касается компании, 0 — нет (порядок как в CH)
COMPANIES = [
    (co("Северный Ветер", "ООО", "small", "Транспорт и логистика", ["Грузоперевозки", "Складская логистика"],
        ["Санкт-Петербург и ЛО"], "16–100", pd=(False, True, True, False), digital=["CRM", "Облачные хранилища"]),
     "Межрегиональные грузоперевозки и склад; кадровый учёт во внешнем сервисе",
     [1, 0, 0, 1, 0, 1, 0, 0, 0, 1, 0]),
    (co("Лавка Онлайн", "ООО", "micro", "Интернет-торговля", ["Интернет-магазин"], ["Москва и МО"], "1–15",
        pd=(True, True, False, False), digital=["Интернет-магазин", "Маркетплейсы", "Онлайн-оплата", "E-mail и SMS-рассылки"]),
     "Интернет-магазин, рассылки, маркетплейсы; кадры ведёт сам, без внешних сервисов",
     [0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0]),
    (co("Нордтех Софт", "ООО", "small", "IT и технологии", ["Разработка ПО"], ["Северо-Запад"], "16–100", remote=True,
        foreign_staff=True, pd=(True, True, True, False), digital=["CRM", "Облачные хранилища", "ИИ-сервисы"]),
     "SaaS, сотрудники на удалёнке и иностранные разработчики, облако, ИИ для контента",
     [1, 1, 0, 0, 1, 1, 0, 0, 0, 1, 1]),
    (co("Хелиос Клиник", "ООО", "small", "Медицина", ["Медицинские услуги"], ["Москва и МО"], "16–100",
        licenses=["Медицинская деятельность"], pd=(True, True, True, False), digital=["CRM", "Онлайн-оплата"]),
     "Частная клиника с лицензией, данные пациентов, кадровый учёт во внешнем сервисе",
     [1, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0]),
    (co("ИП Орлов, оптовые поставки", "ИП", "micro", "Розничная торговля", ["Оптовая торговля"], ["Юг"], "1–15",
        pd=(False, True, False, False), ved=(False, True), digital=["CRM"]),
     "ИП, оптовый импортёр, три сотрудника, кадры ведёт сам",
     [0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0]),
    (co("Эверест Строй", "АО", "medium", "Строительство", ["Строительство"], ["Москва и МО", "Центральный ФО"], "101–250",
        branches="yes", entities=3, pd=(False, True, False, False)),
     "Среднее АО, три юрлица в группе, российские собственники, кадры ведёт сам",
     [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    (co("Глобал Трейд РУС", "ООО", "small", "Услуги и консалтинг", ["Консалтинг"], ["Москва и МО"], "16–100",
        foreign_share=True, entities=2, remote=True, pd=(True, True, True, True), ved=(True, True),
        digital=["CRM", "Облачные хранилища", "E-mail и SMS-рассылки"]),
     "С иностранным участником в капитале, экспорт и импорт, передача данных за границу, удалённые сотрудники",
     [1, 1, 1, 0, 1, 1, 1, 1, 0, 1, 0]),
    (co("Школа Лингва", "ООО", "micro", "Образование", [], ["Вся Россия"], "1–15", remote=True,
        licenses=["Образовательная деятельность"], pd=(True, True, False, False),
        digital=["Мобильное приложение", "Онлайн-оплата", "ИИ-сервисы"]),
     "Онлайн-школа, преподаватели на удалёнке, приложение, ИИ для учебных материалов",
     [0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1]),
    (co("Мария Ковалёва, дизайн", "Самозанятый", "micro", "Услуги и консалтинг", ["Маркетинг и реклама"], ["Вся Россия"],
        "1–15", pd=(True, False, False, False), digital=["E-mail и SMS-рассылки", "ИИ-сервисы"]),
     "Самозанятая, продвижение клиентов через рассылки, ИИ для текстов; без сотрудников, налог НПД",
     [0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 1]),
    (co("Агро-Пром", "АО", "large", "Производство", ["Производство продукции"], ["Юг", "Центральный ФО"], "более 250",
        branches="yes", entities=5, pd=(False, True, True, False), ved=(True, False), digital=["Облачные хранилища"]),
     "Крупный производитель, экспорт, облачный кадровый сервис, российские собственники",
     [1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0]),
]


def run() -> dict:
    s = Settings(database_url="sqlite://", cookie_secure=False, admin_token="x" * 40, demo_mode=False)
    app = create_app(s, today=lambda: TODAY)
    with app.state.session_factory() as db:
        load_demo_changes(db, TODAY)
    rows, conf = [], defaultdict(int)
    for n, (prof, story, expected) in enumerate(COMPANIES, 1):
        c = TestClient(app, base_url="http://t")
        hdr = {"X-Requested-With": "t"}
        email = f"synthetic{n}@example.org"
        r = c.post("/api/auth/register", json={"name": "Тест Тестов", "email": email, "password": "Passw0rd!x",
                                                "consent": True}, headers=hdr)
        assert r.status_code == 201, r.text
        code = [m for m in app.state.mailer.outbox if m["to"] == email][-1]["body"]
        import re
        c.post("/api/auth/verify-email", json={"code": re.search(r"\b(\d{6})\b", code).group(1)}, headers=hdr)
        assert c.post("/api/company", json={"form": prof["form"], "name": prof["name"]}, headers=hdr).status_code == 201
        cid = c.get("/api/company", headers=hdr).json()["id"]
        assert c.put(f"/api/admin/companies/{cid}/plan", json={"plan": "pro"},
                     headers={**hdr, "X-Admin-Token": "x" * 40}).status_code == 200
        steps = {
            "basics": {"name": prof["name"], "inn": inn(n), "form": prof["form"], "size": prof["size"]},
            "industry": {"industry": prof["industry"], "activities": prof["activities"], "topics": ["pd", "tax", "labor"]},
            "regions": {"regions": prof["regions"]},
            "structure": {"branches": prof["branches"], "foreign_share": prof["foreign_share"], "entities": prof["entities"]},
            "staff": {"headcount": prof["headcount"], "remote": prof["remote"], "foreign_staff": prof["foreign_staff"]},
            "licenses": {"licenses": prof["licenses"]},
            "pd": {k: prof[k] for k in ("pd_customers", "pd_employees", "pd_external", "pd_cross")},
            "ved": {"ved_export": prof["ved_export"], "ved_import": prof["ved_import"]},
            "digital": {"digital": prof["digital"]},
            "contacts": {"contact_name": "Тест Тестов", "contact_email": email, "contact_role": "Директор"},
        }
        for step, data in steps.items():
            rr = c.put(f"/api/company/profile/{step}", json={"data": data}, headers=hdr)
            assert rr.status_code == 200, (prof["name"], step, rr.text)
        feed = c.get("/api/changes?per_page=50&period=all", headers=hdr).json()["items"]
        got = {i["id"]: i for i in feed}
        for cid_, exp in zip(CH, expected):
            item = got[cid_]
            pred = 1 if item["personal"] else 0
            kind = {(1, 1): "TP", (1, 0): "FP", (0, 1): "FN", (0, 0): "TN"}[(pred, exp)]
            conf[kind] += 1
            rows.append({"company": prof["name"], "change": cid_, "expected": exp, "predicted": pred, "kind": kind,
                         "reasons": item["reasons"]})
    tp, fp, fn, tn = (conf[k] for k in ("TP", "FP", "FN", "TN"))
    n = tp + fp + fn + tn
    div = lambda a, b: round(a / b, 3) if b else None  # noqa: E731
    return {"n": n, "TP": tp, "FP": fp, "FN": fn, "TN": tn, "accuracy": div(tp + tn, n), "precision": div(tp, tp + fp),
            "recall": div(tp, tp + fn), "f1": div(2 * tp, 2 * tp + fp + fn), "rows": rows}


def report(res: dict) -> str:
    out = [f"Решений: {res['n']} (10 компаний × 11 изменений)",
           f"TP {res['TP']}  FP {res['FP']}  FN {res['FN']}  TN {res['TN']}",
           f"Точность (accuracy): {res['accuracy']:.1%}", f"Precision (из показанного нужно): {res['precision']:.1%}",
           f"Recall (из нужного показано): {res['recall']:.1%}", f"F1: {res['f1']:.3f}", ""]
    by_ch, by_co = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for r in res["rows"]:
        ok = r["kind"] in ("TP", "TN")
        by_ch[r["change"]][0] += ok
        by_ch[r["change"]][1] += 1
        by_co[r["company"]][0] += ok
        by_co[r["company"]][1] += 1
    out.append("По изменениям:")
    out += [f"  {k:<15} {v[0]}/{v[1]}" for k, v in by_ch.items()]
    out.append("По компаниям:")
    out += [f"  {k:<28} {v[0]}/{v[1]}" for k, v in by_co.items()]
    out.append("\nОшибки:")
    for r in res["rows"]:
        if r["kind"] in ("FP", "FN"):
            why = "; ".join(r["reasons"]) if r["reasons"] else "правило не сработало"
            out.append(f"  {r['kind']}  {r['company']:<28} {r['change']:<15} {why}")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    res = run()
    print(report(res))
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
