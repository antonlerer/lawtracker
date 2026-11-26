import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from tok import css, contrast, gamut
OUT = pathlib.Path("/home/user/lawtracker/site_design_variants_v2")

# ---------- общее содержимое ----------
STEPS = [("Заполните профиль", "Форма, отрасль, численность, регионы, работа с персональными данными: около 5 минут."),
         ("Мы следим за актами", "Официальный портал, проекты законов и приказы разбираются автоматически, цитаты проверяет программа."),
         ("Получаете только своё", "Карточка: что изменилось, касается ли вас, что сделать и до какого числа.")]
FEATS = [("Персонально", "Не общий поток новостей: показываем только то, что касается вашей компании, и объясняем почему."),
         ("С планом действий", "Шаги, сроки и ответственные. Отметили выполненным — вся команда видит статус."),
         ("Проверяемо", "Цитата из акта и ссылка на первоисточник в каждой карточке; пометка, проверил ли юрист."),
         ("Там, где удобно", "Кабинет, почта и Telegram. Вы выбираете частоту и порог значимости.")]
ROWS = [("Согласие на обработку ПДн — только отдельным документом", "Персональные данные", "высокое", "14 дн."),
        ("Новые правила учёта удалённых сотрудников", "Трудовое право", "среднее", "30 дн."),
        ("Отчётность по иностранным операциям: обновлена форма", "Налоги", "среднее", "62 дн."),
        ("Маркировка рекламы: расширен перечень сведений", "Реклама", "среднее", "48 дн.")]
PLANS = [("Базовый", "690", "ИП и микробизнес: персональная лента и Telegram"),
         ("Профессиональный", "1 690", "Малый бизнес: действия, сроки, команда до 5 человек"),
         ("Корпоративный", "от 4 900", "Бухгалтерские и юридические фирмы: много клиентов")]
DISC = "Информационный материал, не юридическая консультация. Разбор подготовлен с помощью ИИ; перед действиями сверяйтесь с текстом акта."
ICON = {
 "check": '<path d="M5 12.5l4.2 4.2L19 7"/>', "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
 "doc": '<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M14 3.5V8h4M9.5 13h5M9.5 16.5h5"/>', "bell": '<path d="M6 17V11a6 6 0 0112 0v6l1.5 1.5h-15zM10 20.5a2 2 0 004 0"/>',
 "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>', "shield": '<path d="M12 3.5l7 2.5v5.5c0 4.2-2.8 7.4-7 9-4.2-1.6-7-4.8-7-9V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
 "target": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".6"/>', "users": '<circle cx="9" cy="9" r="3.2"/><path d="M3.5 19c.5-3 2.8-4.5 5.5-4.5s5 1.5 5.5 4.5M16 6.2a3 3 0 010 5.6M17.5 14.8c1.8.5 3 1.9 3.3 4.2"/>',
}
def ico(n, w=1.6, cls="i"): return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round">{ICON[n]}</svg>'

def report(name, pairs):
    print(f"\n== {name}")
    bad = 0
    for label, fg, bg, need in pairs:
        r = contrast(fg, bg); ok = r >= need; bad += (not ok)
        print(f"  {'OK ' if ok else 'НИЖЕ'} {label:<34} {r:5.2f}  (нужно {need})")
    return bad

def tokens(d): return ";".join(f"--{k}:{css(v)}" for k, v in d.items())

HEAD = lambda title, fonts: f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?{fonts}&display=swap&subset=cyrillic" rel="stylesheet">'''
BASE = '''*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important;animation:none!important}}
body{margin:0;background:var(--bg);color:var(--text);font-family:var(--f-body);font-size:1.0625rem;line-height:1.6;-webkit-font-smoothing:antialiased}
h1,h2,h3{margin:0;font-family:var(--f-head);color:var(--text)}p{margin:0;text-wrap:pretty}a{color:inherit;text-decoration:none}
.i{width:20px;height:20px;flex-shrink:0}.num{font-variant-numeric:tabular-nums}
.wrap{max-width:1200px;margin:0 auto;padding:0 32px}
a:focus-visible,button:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
button{font:inherit;cursor:pointer;-webkit-tap-highlight-color:transparent}
@media (max-width:760px){.wrap{padding:0 20px}}
@media (max-width:520px){.nav{gap:12px!important}.nav .btn{white-space:nowrap;padding:0 16px;font-size:.9rem;min-height:44px;box-shadow-offset:0}.logo{font-size:1.05rem!important;gap:8px!important}}
'''

# =====================================================================
# Вариант 1 · «Штамп»: официальный реестр, бумага, чернила и один сигнальный цвет
# =====================================================================
def v1():
    T = dict(bg=(0.962,0.014,88), surface=(0.992,0.006,88), text=(0.2,0.012,60), soft=(0.42,0.014,60),
             line=(0.2,0.012,60), stamp=(0.5,0.185,32), stampsoft=(0.93,0.04,40), stampink=(0.99,0.004,88),
             ok=(0.42,0.1,155), focus=(0.52,0.2,255), paper2=(0.93,0.018,86))
    bad = report("1 · Штамп", [("текст / фон",T["text"],T["bg"],7),("мягкий текст / фон",T["soft"],T["bg"],4.5),
        ("мягкий текст / карточка",T["soft"],T["surface"],4.5),("белое на штампе",T["stampink"],T["stamp"],4.5),
        ("штамп-текст / фон",T["stamp"],T["bg"],4.5),("штамп / светлый штамп",T["stamp"],T["stampsoft"],4.5),("зелёный / карточка",T["ok"],T["surface"],4.5)])
    css_ = BASE + f''':root{{{tokens(T)};--f-head:"IBM Plex Serif",Georgia,serif;--f-body:"IBM Plex Sans",system-ui,sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,monospace;--r:6px}}
body{{background-image:linear-gradient(var(--paper2) 1px,transparent 1px);background-size:100% 32px;background-attachment:local}}
.mono{{font-family:var(--f-mono);font-size:.8125rem;letter-spacing:.05em;text-transform:uppercase}}
header{{border-bottom:3px double var(--line);background:var(--bg)}}
.nav{{display:flex;align-items:center;gap:32px;height:76px}}.logo{{display:flex;align-items:center;gap:12px;font-family:var(--f-head);font-weight:700;font-size:1.375rem;letter-spacing:-.01em}}
.logo b{{display:grid;place-items:center;width:38px;height:38px;border:2px solid var(--line);border-radius:4px;font-size:1.4rem;line-height:1;background:var(--surface)}}
.nav nav{{display:flex;gap:28px;margin-left:auto;font-weight:500}}.nav nav a{{padding:8px 0;border-bottom:2px solid transparent}}
@media (hover:hover){{.nav nav a:hover{{border-color:var(--stamp)}}}}
.btn{{display:inline-flex;align-items:center;gap:10px;min-height:48px;padding:0 24px;border:2px solid var(--line);border-radius:var(--r);background:var(--surface);font-weight:600;box-shadow:4px 4px 0 var(--line);transition:transform .15s,box-shadow .15s}}
.btn.pri{{background:var(--stamp);color:var(--stampink);border-color:var(--line)}}
@media (hover:hover){{.btn:hover{{transform:translate(2px,2px);box-shadow:2px 2px 0 var(--line)}}}}
.btn:active{{transform:translate(4px,4px);box-shadow:0 0 0 var(--line)}}
.hero{{display:grid;grid-template-columns:1.05fr .95fr;gap:56px;padding-block:72px 80px;align-items:center}}
.kick{{display:inline-block;padding:4px 10px;border:2px solid var(--stamp);color:var(--stamp);transform:rotate(-1.5deg);font-weight:600}}
h1{{font-size:clamp(2.4rem,5vw,4.1rem);line-height:1.08;letter-spacing:-.02em;font-weight:700;margin:22px 0;text-wrap:balance}}
h1 em{{font-style:normal;background:linear-gradient(transparent 62%,var(--stampsoft) 62%)}}
.lead{{font-size:1.25rem;max-width:34em;color:var(--soft)}}.cta{{display:flex;gap:20px;flex-wrap:wrap;margin-top:32px}}
.sheet{{position:relative;background:var(--surface);border:2px solid var(--line);border-radius:var(--r);padding:28px;box-shadow:8px 8px 0 var(--line)}}
.sheet h3{{font-size:1.5rem;line-height:1.25;letter-spacing:-.01em;margin:10px 0 14px;text-wrap:balance}}
.stamp{{position:absolute;right:-18px;top:-22px;transform:rotate(7deg);border:3px solid var(--stamp);color:var(--stamp);padding:6px 14px;font-family:var(--f-mono);font-weight:700;letter-spacing:.08em;background:var(--bg);border-radius:4px;font-size:.9rem}}
.kv{{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;margin:16px 0;padding:14px 0;border-block:1px dashed var(--line)}}.kv dt{{color:var(--soft)}}.kv dd{{margin:0;font-weight:500}}
.check{{display:flex;gap:12px;align-items:flex-start;padding:10px 0}}.check .i{{color:var(--ok);margin-top:2px}}
.legal{{font-size:.875rem;color:var(--soft);margin-top:14px}}
section.block{{padding:72px 0;border-top:3px double var(--line)}}
h2{{font-size:clamp(1.8rem,3.4vw,2.6rem);letter-spacing:-.015em;line-height:1.15;margin-bottom:40px;text-wrap:balance}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border:2px solid var(--line);background:var(--surface);border-radius:var(--r)}}
.steps>div{{padding:28px;border-right:2px solid var(--line)}}.steps>div:last-child{{border:0}}.steps .n{{font-family:var(--f-mono);font-size:3rem;font-weight:700;color:var(--stamp);line-height:1}}
.steps h3{{font-size:1.25rem;margin:14px 0 8px}}.steps p{{color:var(--soft)}}
.feats{{display:grid;grid-template-columns:repeat(2,1fr);gap:24px}}.feat{{background:var(--surface);border:2px solid var(--line);border-radius:var(--r);padding:24px;display:flex;gap:18px}}
.feat .i{{color:var(--stamp);width:28px;height:28px}}.feat h3{{font-size:1.2rem;margin-bottom:6px}}.feat p{{color:var(--soft)}}
.reg{{border:2px solid var(--line);background:var(--surface);border-radius:var(--r);overflow:hidden}}
.row{{display:grid;grid-template-columns:1fr 190px 110px 100px;gap:16px;align-items:center;padding:16px 22px;border-top:1px solid var(--line)}}.row:first-child{{border-top:0;background:var(--paper2)}}
.row .t{{font-weight:600}}.pill{{justify-self:end;font-family:var(--f-mono);font-weight:600;padding:3px 10px;border:2px solid var(--stamp);color:var(--stamp);border-radius:4px;font-size:.9rem}}
.plans{{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}}.plan{{background:var(--surface);border:2px solid var(--line);border-radius:var(--r);padding:26px}}
.plan .pr{{font-family:var(--f-head);font-size:2.4rem;font-weight:700;letter-spacing:-.02em;margin:10px 0}}.plan .pr small{{font-size:1rem;font-weight:400;color:var(--soft)}}.plan.hl{{box-shadow:8px 8px 0 var(--stamp)}}
footer{{border-top:3px double var(--line);padding:40px 0 56px;color:var(--soft);font-size:.9375rem}}
@media (max-width:900px){{.hero,.steps,.feats,.plans{{grid-template-columns:1fr}}.steps>div{{border-right:0;border-bottom:2px solid var(--line)}}.row{{grid-template-columns:1fr auto}}.row .m{{display:none}}.nav nav{{display:none}}.nav .btn{{margin-left:auto}}.hero{{padding-block:40px}}.stamp{{right:8px}}}}'''
    rows = "".join(f'<div class="row"><span class="t">{t}</span><span class="m faint">{c}</span><span class="m">{i}</span><span class="pill num">{d}</span></div>' for t,c,i,d in ROWS)
    hdr = '<div class="row mono"><span>Изменение</span><span class="m">Тема</span><span class="m">Влияние</span><span style="justify-self:end">Срок</span></div>'
    html = HEAD("LawTracker · вариант «Штамп»", "family=IBM+Plex+Serif:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500;600;700") + f'''<style>{css_}</style></head><body>
<header><div class="wrap nav"><a class="logo" href="#"><b>§</b>LawTracker</a><nav><a href="#">Как работает</a><a href="#">Тарифы</a><a href="#">О сервисе</a><a href="#">Вопросы</a></nav><a class="btn pri" href="#">Участвовать в бете</a></div></header>
<main><div class="wrap hero"><div><span class="kick mono">Закрытая бета · 30–50 компаний</span><h1>Закон изменился. <em>Что делать вам</em>&nbsp;— сказано в карточке.</h1>
<p class="lead">Персональный мониторинг законодательства для малого бизнеса: только то, что касается вашей компании, с планом действий и сроками.</p>
<div class="cta"><a class="btn pri" href="#">Оставить заявку {ico("arrow")}</a><a class="btn" href="#">Посмотреть пример</a></div></div>
<article class="sheet"><span class="stamp">Касается вас</span><span class="mono" style="color:var(--soft)">Персональные данные · Высокое влияние</span>
<h3>Согласие на обработку персональных данных теперь оформляется отдельным документом</h3>
<dl class="kv"><dt>Вступает</dt><dd class="num">23 декабря 2026 · через 14 дн.</dd><dt>Почему вам</dt><dd>Вы собираете данные клиентов и сотрудников</dd></dl>
<div class="check">{ico("check",2)}<span>Проверить формы согласий на сайте и в договорах</span></div><div class="check">{ico("check",2)}<span>Обновить политику обработки данных</span></div>
<p class="legal">{DISC}</p></article></div>
<section class="block"><div class="wrap"><h2>Три шага до первого дайджеста</h2><div class="steps">{"".join(f'<div><div class="n">{i+1}</div><h3>{t}</h3><p>{d}</p></div>' for i,(t,d) in enumerate(STEPS))}</div></div></section>
<section class="block"><div class="wrap"><h2>Реестр изменений вашей компании</h2><div class="reg">{hdr}{rows}</div></div></section>
<section class="block"><div class="wrap"><h2>Что внутри</h2><div class="feats">{"".join(f'<div class="feat">{ico(ic,1.7,"i")}<div><h3>{t}</h3><p>{d}</p></div></div>' for (t,d),ic in zip(FEATS,["target","check","shield","bell"]))}</div></div></section>
<section class="block"><div class="wrap"><h2>Тарифы</h2><div class="plans">{"".join(f'<div class="plan {"hl" if i==1 else ""}"><span class="mono" style="color:var(--soft)">{n}</span><div class="pr num">{p} <small>₽/мес</small></div><p class="muted" style="color:var(--soft)">{d}</p></div>' for i,(n,p,d) in enumerate(PLANS))}</div></div></section></main>
<footer><div class="wrap">LawTracker · Финансовый университет · {DISC}</div></footer></body></html>'''
    (OUT/"1_Штамп.html").write_text(html, encoding="utf-8"); return bad

# =====================================================================
# Вариант 2 · «Радар»: тёмная тема, шкала времени, кислотно-лаймовый акцент
# =====================================================================
def v2():
    T = dict(bg=(0.165,0.03,268), surface=(0.215,0.035,268), raised=(0.26,0.04,268), text=(0.95,0.01,268), soft=(0.76,0.02,268),
             line=(0.36,0.04,268), acc=(0.89,0.2,125), accink=(0.2,0.05,130), warn=(0.82,0.14,70), focus=(0.8,0.13,250), faint=(0.68,0.025,268))
    bad = report("2 · Радар", [("текст / фон",T["text"],T["bg"],7),("мягкий / фон",T["soft"],T["bg"],4.5),("мягкий / карточка",T["soft"],T["surface"],4.5),
        ("мягкий / приподнятая",T["soft"],T["raised"],4.5),("тёмное на лайме",T["accink"],T["acc"],4.5),("лайм / фон",T["acc"],T["bg"],4.5),
        ("янтарь / карточка",T["warn"],T["surface"],4.5),("приглушённый / карточка",T["faint"],T["surface"],4.5)])
    for k in ("acc","accink","bg"): print("   вне sRGB:", k, gamut(T[k]))
    css_ = BASE + f''':root{{{tokens(T)};--f-head:Unbounded,system-ui,sans-serif;--f-body:Onest,system-ui,sans-serif;--f-mono:"JetBrains Mono",ui-monospace,monospace;--r-out:28px;--pad:8px;--r-in:20px}}
body{{background:radial-gradient(1200px 600px at 85% -10%,oklch(0.3 0.1 275/.55),transparent 60%),var(--bg)}}
.ring{{box-shadow:0 0 0 1px oklch(1 0 0/.09),0 8px 30px oklch(0 0 0/.35);border:1px solid transparent}}
header{{position:sticky;top:0;z-index:5;backdrop-filter:blur(14px);background:oklch(0.165 0.03 268/.75)}}
.nav{{display:flex;align-items:center;gap:32px;height:72px}}.logo{{display:flex;align-items:center;gap:12px;font-family:var(--f-head);font-weight:600;font-size:1.0625rem}}
.dot{{width:30px;height:30px;border-radius:50%;background:conic-gradient(from 210deg,var(--acc),oklch(0.7 0.17 160),var(--acc));display:grid;place-items:center;color:var(--accink);font-family:var(--f-head);font-weight:700;font-size:.9rem}}
.nav nav{{display:flex;gap:28px;margin-left:auto;color:var(--soft);font-weight:500}}@media (hover:hover){{.nav nav a:hover{{color:var(--text)}}}}
.btn{{display:inline-flex;align-items:center;gap:10px;min-height:48px;padding:0 24px;border-radius:999px;font-weight:600;background:var(--raised);color:var(--text);box-shadow:0 0 0 1px oklch(1 0 0/.12);border:1px solid transparent;transition:transform .15s,background .15s}}
.btn.pri{{background:var(--acc);color:var(--accink);box-shadow:0 0 0 1px oklch(1 0 0/.2),0 10px 30px oklch(0.89 0.2 125/.25)}}
@media (hover:hover){{.btn:hover{{transform:translateY(-2px)}}}}.btn:active{{transform:scale(.97)}}
.hero{{padding-block:84px 96px;display:grid;grid-template-columns:1.1fr .9fr;gap:56px;align-items:center}}
.tag{{display:inline-flex;align-items:center;gap:8px;padding:6px 14px;border-radius:999px;background:var(--surface);color:var(--acc);font-family:var(--f-mono);font-size:.8125rem;letter-spacing:.04em;text-transform:uppercase}}
.tag::before{{content:"";width:8px;height:8px;border-radius:50%;background:var(--acc);box-shadow:0 0 12px var(--acc)}}
h1{{font-size:clamp(1.75rem,4.4vw,3.6rem);line-height:1.12;letter-spacing:-.02em;font-weight:600;margin:24px 0;text-wrap:balance;overflow-wrap:break-word}}h1 span{{color:var(--acc)}}
.lead{{font-size:1.1875rem;color:var(--soft);max-width:34em}}.cta{{display:flex;gap:16px;flex-wrap:wrap;margin-top:32px}}
.radar{{position:relative;padding:var(--pad);border-radius:var(--r-out);background:var(--surface)}}
.radar .in{{border-radius:var(--r-in);background:var(--bg);padding:24px;overflow:hidden}}
.axis{{position:relative;height:96px;margin:6px 0 50px;border-bottom:1px solid var(--line)}}
.axis .tick{{position:absolute;bottom:-6px;width:12px;height:12px;border-radius:50%;background:var(--surface);border:2px solid var(--soft)}}
.axis .tick.hot{{background:var(--acc);border-color:var(--acc);box-shadow:0 0 0 6px oklch(0.89 0.2 125/.18),0 0 18px var(--acc)}}
.axis .lab{{position:absolute;bottom:18px;transform:translateX(-50%);font-family:var(--f-mono);font-size:.75rem;color:var(--soft);white-space:nowrap}}.axis .lab.hot{{color:var(--acc)}}
.axis .today{{position:absolute;left:0;bottom:-26px;font-family:var(--f-mono);font-size:.75rem;color:var(--soft)}}
.rc h3{{font-size:1.1875rem;line-height:1.3;font-weight:500;margin:10px 0 12px;text-wrap:balance}}.rc .m{{font-family:var(--f-mono);font-size:.75rem;color:var(--warn);text-transform:uppercase;letter-spacing:.05em}}
.todo{{display:flex;gap:10px;color:var(--soft);padding:6px 0;font-size:.9375rem}}.todo .i{{color:var(--acc);width:18px;height:18px;margin-top:3px}}
section.block{{padding:80px 0}}h2{{font-size:clamp(1.6rem,3vw,2.3rem);line-height:1.2;letter-spacing:-.015em;font-weight:600;margin-bottom:40px;text-wrap:balance}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}.step{{padding:var(--pad);border-radius:var(--r-out);background:var(--surface)}}.step>div{{border-radius:var(--r-in);background:var(--bg);padding:24px;height:100%}}
.step .n{{font-family:var(--f-mono);color:var(--acc);font-size:.875rem}}.step h3{{font-size:1.125rem;font-weight:500;margin:12px 0 8px}}.step p{{color:var(--soft)}}
.bento{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}.bento>div{{background:var(--surface);border-radius:var(--r-out);padding:26px}}.bento>div:first-child,.bento>div:last-child{{grid-column:span 2}}.bento>div:first-child{{background:linear-gradient(135deg,oklch(0.28 0.08 275),var(--surface))}}
.bento .i{{color:var(--acc);width:28px;height:28px;margin-bottom:34px}}.bento h3{{font-size:1.0625rem;font-weight:500;margin-bottom:8px}}.bento p{{color:var(--soft);font-size:.9688rem}}
.list{{border-radius:var(--r-out);background:var(--surface);padding:10px}}.li{{display:grid;grid-template-columns:1fr 200px 110px;gap:16px;align-items:center;padding:18px 20px;border-radius:var(--r-in)}}
@media (hover:hover){{.li:hover{{background:var(--raised)}}}}.li b{{font-weight:500}}.li .t{{color:var(--soft)}}
.chip{{justify-self:end;font-family:var(--f-mono);font-size:.875rem;padding:4px 12px;border-radius:999px;background:oklch(0.89 0.2 125/.14);color:var(--acc)}}.chip.w{{background:oklch(0.82 0.14 70/.14);color:var(--warn)}}
.plans{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}.plan{{background:var(--surface);border-radius:var(--r-out);padding:28px}}.plan.hl{{background:var(--acc);color:var(--accink)}}.plan.hl p,.plan.hl .pn{{color:var(--accink)}}
.plan .pn{{font-family:var(--f-mono);font-size:.8125rem;text-transform:uppercase;letter-spacing:.05em;color:var(--soft)}}.plan .pr{{font-family:var(--f-head);font-size:2.1rem;font-weight:600;margin:14px 0;letter-spacing:-.02em}}.plan p{{color:var(--soft)}}
footer{{padding:40px 0 60px;color:var(--soft);font-size:.9375rem;border-top:1px solid var(--line)}}
@media (max-width:900px){{.hero,.steps,.plans{{grid-template-columns:1fr}}.bento{{grid-template-columns:1fr 1fr}}.nav nav{{display:none}}.nav .btn{{margin-left:auto}}.li{{grid-template-columns:1fr auto}}.li .t{{display:none}}.hero{{padding-block:48px}}}}
@media (max-width:560px){{.axis .lab:not(.hot){{display:none}}.bento{{grid-template-columns:1fr}}.bento>div:first-child,.bento>div:last-child{{grid-column:auto}}}}'''
    li = "".join(f'<div class="li"><b>{t}</b><span class="t">{c}</span><span class="chip num {"w" if i>0 else ""}">{d}</span></div>' for i,(t,c,imp,d) in enumerate(ROWS))
    html = HEAD("LawTracker · вариант «Радар»", "family=Unbounded:wght@500;600&family=Onest:wght@400;500;600&family=JetBrains+Mono:wght@400;500") + f'''<style>{css_}</style></head><body>
<header class="ring" style="border-radius:0;box-shadow:0 1px 0 oklch(1 0 0/.08)"><div class="wrap nav"><a class="logo" href="#"><span class="dot">§</span>LawTracker</a><nav><a href="#">Как работает</a><a href="#">Тарифы</a><a href="#">О сервисе</a><a href="#">Вопросы</a></nav><a class="btn pri" href="#">Участвовать в бете</a></div></header>
<main><div class="wrap hero"><div><span class="tag">Закрытая бета</span><h1>Радар для законов: видим изменения раньше, чем <span>до них дойдут сроки</span></h1>
<p class="lead">Персональный мониторинг законодательства для малого бизнеса. Только то, что касается вашей компании, и что с этим делать.</p>
<div class="cta"><a class="btn pri" href="#">Оставить заявку {ico("arrow")}</a><a class="btn" href="#">Пример карточки</a></div></div>
<div class="radar ring"><div class="in rc"><span class="m">Персональные данные · высокое влияние</span><div class="axis"><span class="today">сегодня</span>
<span class="tick" style="left:4%"></span><span class="tick hot" style="left:28%"></span><span class="lab hot" style="left:28%">14 дн · ПДн</span><span class="tick" style="left:52%"></span><span class="lab" style="left:52%">30 дн · труд</span><span class="tick" style="left:86%"></span><span class="lab" style="left:86%">62 дн · налоги</span></div>
<h3>Согласие на обработку персональных данных теперь оформляется отдельным документом</h3><div class="todo">{ico("check",2)}Проверить формы согласий на сайте и в договорах</div><div class="todo">{ico("check",2)}Обновить политику обработки данных</div></div></div></div>
<section class="block"><div class="wrap"><h2>Три шага до первого дайджеста</h2><div class="steps">{"".join(f'<div class="step ring"><div><span class="n">0{i+1}</span><h3>{t}</h3><p>{d}</p></div></div>' for i,(t,d) in enumerate(STEPS))}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Что внутри</h2><div class="bento">{"".join(f'<div class="ring">{ico(ic,1.6,"i")}<h3>{t}</h3><p>{d}</p></div>' for (t,d),ic in zip(FEATS,["target","check","shield","bell"]))}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Ближайшие сроки вашей компании</h2><div class="list ring">{li}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Тарифы</h2><div class="plans">{"".join(f'<div class="plan ring {"hl" if i==1 else ""}"><span class="pn">{n}</span><div class="pr num">{p} ₽</div><p>{d}</p></div>' for i,(n,p,d) in enumerate(PLANS))}</div></div></section></main>
<footer><div class="wrap">LawTracker · Финансовый университет · {DISC}</div></footer></body></html>'''
    (OUT/"2_Радар.html").write_text(html, encoding="utf-8"); return bad

# =====================================================================
# Вариант 3 · «Закладка»: книга закона — бордо, золото, поля с пометками
# =====================================================================
def v3():
    T = dict(bg=(0.952,0.026,82), surface=(0.984,0.014,86), text=(0.24,0.03,22), soft=(0.44,0.03,25), line=(0.82,0.03,78),
             acc=(0.36,0.1,14), accink=(0.98,0.01,85), accsoft=(0.92,0.035,15), gold=(0.74,0.125,85), goldtext=(0.46,0.1,75), focus=(0.5,0.17,255), dark=(0.2,0.05,15), darksoft=(0.82,0.03,20))
    bad = report("3 · Закладка", [("текст / фон",T["text"],T["bg"],7),("мягкий / фон",T["soft"],T["bg"],4.5),("мягкий / карточка",T["soft"],T["surface"],4.5),
        ("светлое на бордо",T["accink"],T["acc"],4.5),("бордо / фон",T["acc"],T["bg"],4.5),("золотой текст / карточка",T["goldtext"],T["surface"],4.5),
        ("светлое на тёмном",T["accink"],T["dark"],7),("мягкое на тёмном",T["darksoft"],T["dark"],4.5),("золото на тёмном",T["gold"],T["dark"],4.5),("бордо / бордо-подложка",T["acc"],T["accsoft"],4.5)])
    css_ = BASE + f''':root{{{tokens(T)};--f-head:Spectral,Georgia,serif;--f-body:"Source Sans 3",system-ui,sans-serif;--r:14px;--rin:8px}}
body{{background:var(--bg)}}.serif-i{{font-family:var(--f-head);font-style:italic}}
.shadow{{box-shadow:0 1px 2px oklch(0.3 0.05 20/.08),0 6px 24px oklch(0.3 0.05 20/.1);border:1px solid transparent}}
header{{background:var(--dark);color:var(--accink)}}.nav{{display:flex;align-items:center;gap:32px;height:78px}}
.logo{{display:flex;align-items:center;gap:14px;font-family:var(--f-head);font-weight:700;font-size:1.5rem;letter-spacing:-.01em;color:var(--accink)}}
.logo b{{position:relative;width:34px;height:44px;background:var(--gold);color:var(--dark);display:grid;place-items:center;padding-bottom:8px;font-size:1.3rem;clip-path:polygon(0 0,100% 0,100% 100%,50% 82%,0 100%);margin-top:-4px}}
.nav nav{{display:flex;gap:28px;margin-left:auto;color:var(--darksoft);font-weight:500}}@media (hover:hover){{.nav nav a:hover{{color:var(--gold)}}}}
.btn{{display:inline-flex;align-items:center;gap:10px;min-height:48px;padding:0 26px;border-radius:999px;font-weight:600;background:var(--surface);color:var(--acc);border:1px solid var(--acc);transition:background .15s,transform .15s}}
.btn.pri{{background:var(--gold);color:var(--dark);border-color:var(--gold)}}.btn.dk{{background:var(--acc);color:var(--accink);border-color:var(--acc)}}
@media (hover:hover){{.btn:hover{{transform:translateY(-2px)}}}}.btn:active{{transform:scale(.97)}}
.hero{{padding-block:72px 88px;display:grid;grid-template-columns:1fr 1fr;gap:64px;align-items:center}}
.eyebrow{{font-family:var(--f-head);font-style:italic;font-size:1.25rem;color:var(--goldtext)}}
h1{{font-size:clamp(2.4rem,5vw,4.2rem);line-height:1.06;letter-spacing:-.02em;font-weight:600;margin:14px 0 22px;text-wrap:balance}}
.lead{{font-size:1.25rem;max-width:32em;color:var(--soft)}}.cta{{display:flex;gap:16px;flex-wrap:wrap;margin-top:32px}}
.book{{position:relative;display:grid;grid-template-columns:1fr 200px;background:var(--surface);border-radius:var(--r);padding:34px 26px 30px 34px}}
.book::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:10px;border-radius:var(--r) 0 0 var(--r);background:var(--acc)}}
.ribbon{{position:absolute;right:30px;top:-10px;width:30px;height:78px;background:var(--acc);clip-path:polygon(0 0,100% 0,100% 100%,50% 84%,0 100%)}}
.book .main{{padding-right:22px}}.book h3{{font-size:1.65rem;line-height:1.2;letter-spacing:-.01em;font-weight:600;margin:10px 0 16px;text-wrap:balance}}
.cl{{font-size:.875rem;font-weight:600;letter-spacing:.05em;text-transform:uppercase;color:var(--goldtext)}}
.q{{font-family:var(--f-head);font-style:italic;font-size:1.0625rem;border-left:3px solid var(--gold);padding:2px 0 2px 14px;color:var(--soft);margin:0 0 16px}}
.act{{display:flex;gap:10px;padding:5px 0}}.act .i{{color:var(--acc);margin-top:3px}}
.margin{{border-left:1px dashed var(--line);padding:30px 8px 6px 18px;display:flex;flex-direction:column;gap:18px;font-size:.9375rem}}
.margin .note{{font-family:var(--f-head);font-style:italic;color:var(--acc);line-height:1.35}}.margin small{{display:block;color:var(--soft);font-family:var(--f-body);font-style:normal;font-size:.8125rem;margin-top:2px}}
.legal{{grid-column:1/-1;font-size:.875rem;color:var(--soft);padding:16px 0 0 0;margin-top:18px;border-top:1px solid var(--line)}}
section.block{{padding:80px 0}}h2{{font-size:clamp(1.9rem,3.5vw,2.7rem);line-height:1.12;letter-spacing:-.015em;font-weight:600;margin-bottom:44px;text-wrap:balance}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:28px}}.step{{background:var(--surface);border-radius:var(--r);padding:30px}}.step .n{{font-family:var(--f-head);font-style:italic;font-size:3.4rem;line-height:1;color:var(--gold)}}
.step h3{{font-size:1.4rem;margin:14px 0 8px;font-weight:600}}.step p{{color:var(--soft)}}
.dark{{background:var(--dark);color:var(--accink)}}.dark h2{{color:var(--accink)}}.feats{{display:grid;grid-template-columns:repeat(2,1fr);gap:32px 56px}}
.feats .f{{display:flex;gap:18px;padding-top:22px;border-top:1px solid oklch(1 0 0/.18)}}.feats .i{{color:var(--gold);width:28px;height:28px}}.feats h3{{color:var(--accink);font-size:1.35rem;font-weight:600;margin-bottom:6px}}.feats p{{color:var(--darksoft)}}
.idx{{background:var(--surface);border-radius:var(--r);padding:8px 28px}}.ix{{display:grid;grid-template-columns:1fr 200px 90px;gap:20px;align-items:baseline;padding:20px 0;border-bottom:1px dotted var(--line)}}.ix:last-child{{border:0}}
.ix b{{font-family:var(--f-head);font-size:1.2rem;font-weight:600}}.ix .t{{color:var(--soft)}}.ix .d{{text-align:right;font-family:var(--f-head);font-style:italic;color:var(--acc);font-size:1.15rem}}
.plans{{display:grid;grid-template-columns:repeat(3,1fr);gap:28px}}.plan{{background:var(--surface);border-radius:var(--r);padding:30px}}.plan.hl{{background:var(--acc);color:var(--accink)}}.plan.hl p{{color:var(--accsoft)}}
.plan .pn{{font-family:var(--f-head);font-style:italic;font-size:1.25rem}}.plan .pr{{font-family:var(--f-head);font-size:2.8rem;font-weight:600;letter-spacing:-.02em;margin:10px 0}}.plan p{{color:var(--soft)}}
footer{{background:var(--dark);color:var(--darksoft);padding:40px 0 56px;font-size:.9375rem}}
@media (max-width:900px){{.hero,.steps,.feats,.plans{{grid-template-columns:1fr}}.book{{grid-template-columns:1fr;padding-right:24px}}.margin{{border-left:0;border-top:1px dashed var(--line);margin-top:14px;padding:14px 0 0}}.ix{{grid-template-columns:1fr auto}}.ix .t{{display:none}}.nav nav{{display:none}}.nav .btn{{margin-left:auto}}.hero{{padding-block:40px}}}}'''
    ix = "".join(f'<div class="ix"><b>{t}</b><span class="t">{c}</span><span class="d num">{d}</span></div>' for t,c,i,d in ROWS)
    html = HEAD("LawTracker · вариант «Закладка»", "family=Spectral:ital,wght@0,500;0,600;1,400;1,500&family=Source+Sans+3:wght@400;500;600") + f'''<style>{css_}</style></head><body>
<header><div class="wrap nav"><a class="logo" href="#"><b>§</b>LawTracker</a><nav><a href="#">Как работает</a><a href="#">Тарифы</a><a href="#">О сервисе</a><a href="#">Вопросы</a></nav><a class="btn pri" href="#">Участвовать в бете</a></div></header>
<main><div class="wrap hero"><div><span class="eyebrow">Закрытая бета · приглашаем 30–50 компаний</span><h1>Законы меняются. Мы кладём закладку там, где это касается вас.</h1>
<p class="lead">Персональный мониторинг законодательства для малого бизнеса: что изменилось, касается ли вас, что сделать и до какого числа.</p>
<div class="cta"><a class="btn dk" href="#">Оставить заявку {ico("arrow")}</a><a class="btn" href="#">Посмотреть пример</a></div></div>
<article class="book shadow"><span class="ribbon"></span><div class="main"><span class="cl">Персональные данные · высокое влияние</span><h3>Согласие на обработку персональных данных теперь оформляется отдельным документом</h3>
<p class="q">«…не может быть частью иных документов или соглашений»</p><div class="act">{ico("check",2)}Проверить формы согласий на сайте и в договорах</div><div class="act">{ico("check",2)}Обновить политику обработки данных</div></div>
<aside class="margin"><div class="note">Вступает через 14 дней<small>23 декабря 2026</small></div><div class="note">Касается вас<small>вы собираете данные клиентов</small></div><div class="note">Проверено юристом<small>цитата сверена</small></div></aside>
<p class="legal">{DISC}</p></article></div>
<section class="block" style="padding-top:20px"><div class="wrap"><h2>Три шага до первого дайджеста</h2><div class="steps">{"".join(f'<div class="step shadow"><div class="n">{i+1}</div><h3>{t}</h3><p>{d}</p></div>' for i,(t,d) in enumerate(STEPS))}</div></div></section>
<section class="block dark"><div class="wrap"><h2>Что внутри</h2><div class="feats">{"".join(f'<div class="f">{ico(ic,1.5,"i")}<div><h3>{t}</h3><p>{d}</p></div></div>' for (t,d),ic in zip(FEATS,["target","check","shield","bell"]))}</div></div></section>
<section class="block"><div class="wrap"><h2>Указатель изменений вашей компании</h2><div class="idx shadow">{ix}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Тарифы</h2><div class="plans">{"".join(f'<div class="plan shadow {"hl" if i==1 else ""}"><span class="pn">{n}</span><div class="pr num">{p} ₽</div><p>{d}</p></div>' for i,(n,p,d) in enumerate(PLANS))}</div></div></section></main>
<footer><div class="wrap">LawTracker · Финансовый университет · {DISC}</div></footer></body></html>'''
    (OUT/"3_Закладка.html").write_text(html, encoding="utf-8"); return bad

# =====================================================================
# Вариант 4 · «Отрывной календарь»: цветные плитки тем, крупные даты
# =====================================================================
def v4():
    T = dict(bg=(0.975,0.012,95), surface=(0.995,0.004,95), text=(0.22,0.03,265), soft=(0.43,0.03,265), line=(0.9,0.015,95),
             acc=(0.42,0.17,268), accink=(0.99,0.004,95), accsoft=(0.93,0.04,270), focus=(0.52,0.2,255),
             pd=(0.9,0.07,295), pdink=(0.36,0.14,295), tax=(0.92,0.1,88), taxink=(0.4,0.1,75), labor=(0.92,0.08,160), laborink=(0.37,0.09,160),
             ads=(0.92,0.06,10), adsink=(0.42,0.14,12), hot=(0.55,0.2,28))
    pr = [("текст / фон",T["text"],T["bg"],7),("мягкий / фон",T["soft"],T["bg"],4.5),("мягкий / карточка",T["soft"],T["surface"],4.5),("светлое на акценте",T["accink"],T["acc"],4.5),("акцент / фон",T["acc"],T["bg"],4.5),("красный / карточка",T["hot"],T["surface"],4.5)]
    for k in ("pd","tax","labor","ads"): pr.append((f"{k}: текст / плитка",T[k+"ink"],T[k],4.5)); pr.append((f"основной текст / плитка {k}",T["text"],T[k],7))
    bad = report("4 · Календарь", pr)
    css_ = BASE + f''':root{{{tokens(T)};--f-head:Manrope,system-ui,sans-serif;--f-body:Manrope,system-ui,sans-serif;--r:28px;--pad:12px;--rin:16px}}
body{{font-weight:500}}.ring{{box-shadow:0 1px 0 oklch(0.3 0.05 265/.04),0 10px 30px oklch(0.3 0.08 265/.08);border:1px solid transparent}}
header{{background:var(--bg)}}.nav{{display:flex;align-items:center;gap:32px;height:80px}}.logo{{display:flex;align-items:center;gap:12px;font-weight:800;font-size:1.3rem;letter-spacing:-.02em}}
.logo b{{width:40px;height:40px;border-radius:12px;background:var(--acc);color:var(--accink);display:grid;place-items:center;font-size:1.25rem}}
.nav nav{{display:flex;gap:6px;margin-left:auto}}.nav nav a{{padding:10px 16px;border-radius:999px;font-weight:600;color:var(--soft)}}@media (hover:hover){{.nav nav a:hover{{background:var(--accsoft);color:var(--acc)}}}}
.btn{{display:inline-flex;align-items:center;gap:10px;min-height:52px;padding:0 28px;border-radius:999px;font-weight:700;background:var(--surface);color:var(--text);border:1px solid transparent;transition:transform .15s}}
.btn.pri{{background:var(--acc);color:var(--accink)}}@media (hover:hover){{.btn:hover{{transform:translateY(-2px) rotate(-.5deg)}}}}.btn:active{{transform:scale(.97)}}
.hero{{padding-block:56px 88px;display:grid;grid-template-columns:1.05fr .95fr;gap:48px;align-items:center}}
h1{{font-size:clamp(2.5rem,5.4vw,4.6rem);line-height:1.1;letter-spacing:-.035em;font-weight:800;margin:0 0 24px;text-wrap:balance}}h1 mark{{background:linear-gradient(transparent 52%,var(--tax) 52%);color:var(--text);padding:0 .06em;box-decoration-break:clone;-webkit-box-decoration-break:clone}}
.lead{{font-size:1.25rem;color:var(--soft);max-width:30em}}.cta{{display:flex;gap:14px;flex-wrap:wrap;margin-top:32px}}
.tiles{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.tile{{border-radius:var(--r);padding:20px 22px;min-height:150px;display:flex;flex-direction:column;justify-content:space-between}}
.tile .d{{font-size:3.6rem;line-height:.95;font-weight:800;letter-spacing:-.04em}}.tile .d small{{display:block;font-size:.9rem;font-weight:700;letter-spacing:0;margin-top:6px;text-transform:uppercase}}.tile p{{font-weight:700;line-height:1.3;font-size:.96rem;text-wrap:balance}}
.t-pd{{background:var(--pd);color:var(--pdink);grid-row:span 2}}.t-tax{{background:var(--tax);color:var(--taxink)}}.t-labor{{background:var(--labor);color:var(--laborink)}}.t-ads{{background:var(--ads);color:var(--adsink)}}
.t-pd p,.t-tax p,.t-labor p,.t-ads p{{color:var(--text)}}.t-pd .big{{font-size:1.5rem;line-height:1.2;font-weight:800;letter-spacing:-.02em;color:var(--text);text-wrap:balance}}
.t-pd .act{{display:flex;gap:8px;margin-top:6px;color:var(--text);font-weight:600;font-size:.96rem}}.t-pd .act .i{{width:18px;height:18px;margin-top:3px;color:var(--pdink)}}
.legal{{font-size:.8125rem;color:var(--soft);margin-top:14px;grid-column:1/-1}}
section.block{{padding:72px 0}}h2{{font-size:clamp(1.9rem,3.6vw,2.8rem);line-height:1.08;letter-spacing:-.03em;font-weight:800;margin-bottom:40px;text-wrap:balance}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}.step{{background:var(--surface);border-radius:var(--r);padding:var(--pad)}}.step>div{{border-radius:var(--rin);padding:22px;height:100%}}
.step:nth-child(1)>div{{background:var(--pd)}}.step:nth-child(2)>div{{background:var(--labor)}}.step:nth-child(3)>div{{background:var(--tax)}}
.step .n{{font-size:3rem;font-weight:800;letter-spacing:-.04em;line-height:1}}.step h3{{font-size:1.25rem;font-weight:800;letter-spacing:-.02em;margin:14px 0 8px}}.step p{{font-weight:500}}
.feats{{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}}.feat{{background:var(--surface);border-radius:var(--r);padding:26px}}.feat .i{{color:var(--acc);width:30px;height:30px;margin-bottom:28px}}.feat h3{{font-size:1.1rem;font-weight:800;letter-spacing:-.01em;margin-bottom:8px}}.feat p{{color:var(--soft);font-size:.96rem}}
.cal{{display:grid;gap:14px}}.ev{{display:grid;grid-template-columns:96px 1fr 190px;gap:20px;align-items:center;background:var(--surface);border-radius:22px;padding:14px 22px 14px 14px}}
.ev .dt{{border-radius:14px;padding:10px 0;text-align:center;font-weight:800;font-size:1.9rem;line-height:1;letter-spacing:-.03em}}.ev .dt small{{display:block;font-size:.72rem;letter-spacing:.05em;text-transform:uppercase;margin-top:4px}}
.ev b{{font-weight:700;font-size:1.1rem;letter-spacing:-.01em}}.ev .tp{{justify-self:end;font-weight:700;color:var(--soft)}}
.plans{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px}}.plan{{background:var(--surface);border-radius:var(--r);padding:30px}}.plan.hl{{background:var(--acc);color:var(--accink)}}.plan.hl p{{color:var(--accink)}}
.plan .pn{{font-weight:800}}.plan .pr{{font-size:2.8rem;font-weight:800;letter-spacing:-.04em;margin:12px 0}}.plan p{{color:var(--soft)}}
footer{{padding:40px 0 60px;color:var(--soft);font-size:.9375rem}}
@media (max-width:900px){{.hero,.steps,.plans{{grid-template-columns:1fr}}.feats{{grid-template-columns:1fr 1fr}}.nav nav{{display:none}}.nav .btn{{margin-left:auto}}.ev{{grid-template-columns:84px 1fr}}.ev .tp{{display:none}}.hero{{padding-block:32px}}.tile .d{{font-size:2.8rem}}}}'''
    mon = ["дек","янв","фев","мар"]
    cls = ["pd","labor","tax","ads"]; mo = ["ЯНВ","ЯНВ","ЯНВ","ЯНВ"]
    dts = [("23","дек"),("08","янв"),("20","янв"),("05","янв")]
    ev = "".join(f'<div class="ev ring"><div class="dt t-{cls[i]}">{dts[i][0]}<small>{dts[i][1]}</small></div><b>{t}</b><span class="tp">{c} · {d}</span></div>' for i,(t,c,imp,d) in enumerate(ROWS))
    html = HEAD("LawTracker · вариант «Календарь»", "family=Manrope:wght@500;600;700;800") + f'''<style>{css_}</style></head><body>
<header><div class="wrap nav"><a class="logo" href="#"><b>§</b>LawTracker</a><nav><a href="#">Как работает</a><a href="#">Тарифы</a><a href="#">О сервисе</a><a href="#">Вопросы</a></nav><a class="btn pri" href="#">Участвовать в бете</a></div></header>
<main><div class="wrap hero"><div><h1>Каждый срок закона <mark>на вашем календаре</mark></h1>
<p class="lead">Персональный мониторинг законодательства для малого бизнеса: только то, что касается вашей компании, с планом действий и датами.</p>
<div class="cta"><a class="btn pri" href="#">Оставить заявку {ico("arrow")}</a><a class="btn ring" href="#">Пример карточки</a></div></div>
<div class="tiles"><div class="tile t-pd ring"><div class="d num">14<small>дней до 23 дек</small></div><div><div class="big">Согласие на обработку ПДн — отдельным документом</div><div class="act">{ico("check",2)}Проверить формы согласий</div><div class="act">{ico("check",2)}Обновить политику</div></div></div>
<div class="tile t-tax ring"><div class="d num">62<small>дня</small></div><p>Налоги: новая форма отчёта по иностранным операциям</p></div>
<div class="tile t-labor ring"><div class="d num">30<small>дней</small></div><p>Труд: учёт удалённых сотрудников</p></div>
<p class="legal">{DISC}</p></div></div>
<section class="block" style="padding-top:20px"><div class="wrap"><h2>Три шага до первого дайджеста</h2><div class="steps">{"".join(f'<div class="step ring"><div><div class="n">{i+1}</div><h3>{t}</h3><p>{d}</p></div></div>' for i,(t,d) in enumerate(STEPS))}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Ближайшие сроки вашей компании</h2><div class="cal">{ev}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Что внутри</h2><div class="feats">{"".join(f'<div class="feat ring">{ico(ic,1.8,"i")}<h3>{t}</h3><p>{d}</p></div>' for (t,d),ic in zip(FEATS,["target","check","shield","bell"]))}</div></div></section>
<section class="block" style="padding-top:0"><div class="wrap"><h2>Тарифы</h2><div class="plans">{"".join(f'<div class="plan ring {"hl" if i==1 else ""}"><span class="pn">{n}</span><div class="pr num">{p} ₽</div><p>{d}</p></div>' for i,(n,p,d) in enumerate(PLANS))}</div></div></section></main>
<footer><div class="wrap">LawTracker · Финансовый университет · {DISC}</div></footer></body></html>'''
    (OUT/"4_Календарь.html").write_text(html, encoding="utf-8"); return bad

if __name__ == "__main__":
    total = sum(f() for f in (v1, v2, v3, v4)); print("\nПар ниже порога:", total)
