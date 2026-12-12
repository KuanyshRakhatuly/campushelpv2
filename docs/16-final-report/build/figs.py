"""Есепке арналған суреттер: matplotlib графиктері және graphviz сызбалары.

Барлық сандар жоба репозиторийіндегі файлдардан алынады (CSV, есептер).
"""
import csv
import datetime as dt
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path("/home/user/campushelp")
OUT = Path(__file__).parent / "img"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(REPO))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
GREEN = "#2f5d4a"
LIGHT = "#dce8e1"
RED = "#c0392b"
GREY = "#7f8c8d"
AMBER = "#d68910"


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def dot(name, src):
    (OUT / f"{name}.dot").write_text(src, encoding="utf8")
    subprocess.run(["dot", "-Tpng", "-Gdpi=170", str(OUT / f"{name}.dot"), "-o", str(OUT / f"{name}.png")], check=True)


# ---------- 1. Вехи және болжам ----------
def milestones():
    fig, ax = plt.subplots(figsize=(9, 2.8))
    d = dt.date
    items = [
        ("M1 R1 MVP дайын", d(2026, 12, 7), d(2026, 12, 7), GREEN),
        ("R2-Must әзірлеу (21 SP)", d(2026, 12, 14), d(2027, 1, 24), LIGHT),
        ("M3 болжам: база → уәде", d(2027, 1, 24), d(2027, 2, 14), AMBER),
        ("Пилот 4 апта → M4 go/no-go", d(2027, 2, 14), d(2027, 3, 14), "#aed6f1"),
    ]
    for i, (label, a, b, c) in enumerate(items[::-1]):
        if a == b:
            ax.plot(a, i, marker="D", color=c, markersize=10)
        else:
            ax.barh(i, (b - a).days, left=a, color=c, edgecolor=GREEN, height=0.5)
        ax.text(a, i + 0.38, label, fontsize=9, va="bottom")
    ax.set_yticks([])
    ax.set_ylim(-0.6, len(items) + 0.2)
    ax.axvline(d(2026, 12, 12), color=RED, ls="--", lw=1)
    ax.text(d(2026, 12, 12), -0.55, " бүгін 12.12", color=RED, fontsize=8)
    import matplotlib.dates as mdates

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m.%y"))
    ax.set_title("Жоба жолы: орындалған және жоспарланған вехалар", fontsize=11)
    save(fig, "01-timeline.png")


# ---------- 2. Стейкхолдерлер матрицасы ----------
def stakeholders():
    pts = [
        ("Проректор (демеуші)", 4.6, 4.6),
        ("Қызмет басшылары", 4.2, 4.3),
        ("Оқытушы", 4.4, 3.9),
        ("Қызмет қызметкерлері", 3.4, 4.5),
        ("Студенттер (≈10 000)", 2.6, 4.7),
        ("IT-қызметі", 4.3, 2.8),
        ("ДДҚ/заңгер (DPO)", 4.0, 2.4),
        ("Студенттік кеңес", 2.5, 2.7),
    ]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.axhline(2.5 + 0.5, color=GREY, lw=0.8)
    ax.axvline(2.5 + 0.5, color=GREY, lw=0.8)
    for name, infl, intr in pts:
        ax.scatter(intr, infl, s=80, color=GREEN)
        ax.annotate(name, (intr, infl), textcoords="offset points", xytext=(6, 4), fontsize=8.5)
    ax.set_xlim(1.5, 5.6)
    ax.set_ylim(1.5, 5.2)
    ax.set_xlabel("Мүдделілік →")
    ax.set_ylabel("Ықпал →")
    q = dict(fontsize=8.5, color=GREY, style="italic")
    ax.text(3.05, 5.05, "Тығыз басқару", **q)
    ax.text(1.55, 5.05, "Қанағаттандыру", **q)
    ax.text(3.05, 1.6, "Хабардар ету", **q)
    ax.text(1.55, 1.6, "Бақылау", **q)
    ax.set_title("«Ықпал – мүдделілік» матрицасы", fontsize=11)
    save(fig, "02-stakeholders.png")


# ---------- 3. Монте-Карло ----------
def monte_carlo():
    from pm import monte_carlo as mc

    hist = mc.load_throughput(REPO / "pm/data/throughput_djangoproject.csv")
    start = dt.date(2026, 12, 14)
    fc = mc.forecast(hist, 17, start)
    weeks = fc.weeks
    fig, ax = plt.subplots(figsize=(8, 3.6))
    vals, counts = np.unique(weeks, return_counts=True)
    ax.bar(vals, counts / counts.sum() * 100, color=LIGHT, edgecolor=GREEN)
    lines = []
    for p, c in [(50, GREEN), (70, AMBER), (85, RED), (95, GREY)]:
        w = fc.percentile_weeks(p)
        ax.axvline(w + 0.45, color=c, ls="--", lw=1.2, label=f"P{p}: ≤ {w} апта → {fc.date_for(p):%d.%m.%Y}")
    ax.legend(fontsize=8.5, loc="upper right", title="Бастау 14.12.2026", title_fontsize=8.5)
    ax.set_xlabel("Аяқталуға дейінгі апталар (17 элемент)")
    ax.set_ylabel("Прогондар үлесі, %")
    ax.set_title("Монте-Карло: 10 000 прогон, прокси-тарих (52 апта)", fontsize=11)
    save(fig, "03-monte-carlo.png")
    return {p: (fc.percentile_weeks(p), fc.date_for(p)) for p in (50, 70, 85, 95)}, fc.probability_by(4), hist


# ---------- 4. RAID жылу картасы ----------
def raid_heat():
    rows = list(csv.DictReader(open(REPO / "docs/07-risk-security/raid.csv", encoding="utf8")))
    risks = [r for r in rows if r["type"] == "Risk"]
    grid = {}
    for r in risks:
        grid.setdefault((int(r["probability"]), int(r["impact"])), []).append(r["id"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for p in range(1, 6):
        for i in range(1, 6):
            s = p * i
            col = "#f5b7b1" if s >= 15 else "#fad7a0" if s >= 8 else "#d5f5e3"
            ax.add_patch(plt.Rectangle((i - 0.5, p - 0.5), 1, 1, color=col, ec="white"))
            if (p, i) in grid:
                ax.text(i, p, "\n".join(grid[(p, i)]), ha="center", va="center", fontsize=8)
    ax.set_xlim(0.5, 5.5)
    ax.set_ylim(0.5, 5.5)
    ax.set_xticks(range(1, 6))
    ax.set_yticks(range(1, 6))
    ax.set_xlabel("Әсер (1–5)")
    ax.set_ylabel("Ықтималдық (1–5)")
    ax.set_title(f"Тәуекелдердің жылу картасы ({len(risks)} тәуекел)", fontsize=11)
    save(fig, "04-raid-heat.png")
    return rows


# ---------- 5. Ақша ағыны ----------
def cashflow():
    months = list(range(1, 13))
    cost = [735329, 735329, 854578] + [90457] * 9
    cum = [-735329, -1470657, -2325235, -1431886, -538537, 354812]
    step = cum[-1] - cum[-2]
    while len(cum) < 12:
        cum.append(cum[-1] + step)
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.bar(months, [-c / 1e6 for c in cost], color="#f5b7b1", label="Айлық шығын")
    ax.plot(months, [c / 1e6 for c in cum], color=GREEN, marker="o", label="Жинақталған ағын (әсерімен)")
    ax.axhline(0, color=GREY, lw=0.8)
    ax.annotate("6-ай: өзін-өзі ақтау", (6, cum[5] / 1e6), xytext=(7, -1.6), arrowprops=dict(arrowstyle="->"), fontsize=9)
    ax.set_xticks(months)
    ax.set_xlabel("1-жыл айлары")
    ax.set_ylabel("млн ₸")
    ax.legend(fontsize=8, loc="upper left")
    ax.set_title("Бірінші жылғы ақша ағыны (қаржы моделі)", fontsize=11)
    save(fig, "05-cashflow.png")


# ---------- 6. Сезімталдық ----------
def sensitivity():
    names = ["Базалық", "Шығын +30%", "Әсер 50%", "Екеуі бірге"]
    roi = [506, 366, 203, 133]
    npv = [19.82, 18.54, 7.78, 6.51]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3))
    ax[0].barh(names[::-1], roi[::-1], color=GREEN)
    ax[0].set_title("ROI, % (3 жыл)", fontsize=10)
    for i, v in enumerate(roi[::-1]):
        ax[0].text(v + 5, i, f"{v}%", va="center", fontsize=8)
    ax[1].barh(names[::-1], npv[::-1], color="#5d8a76")
    ax[1].set_title("NPV, млн ₸ (15,75%)", fontsize=10)
    for i, v in enumerate(npv[::-1]):
        ax[1].text(v + 0.2, i, f"{v:.2f}".replace(".", ","), va="center", fontsize=8)
    ax[1].set_yticklabels([])
    fig.suptitle("Сезімталдық талдауы", fontsize=11)
    save(fig, "06-sensitivity.png")


# ---------- 7. WSJF ----------
def wsjf():
    rows = list(csv.DictReader(open(REPO / "docs/14-portfolio/portfolio.csv", encoding="utf8")))
    kk = {"P-01": "CampusHelp R2-Must: 2 қызметте пилот", "P-02": "CampusHelp R2-Should: журнал, сақтау мерзімі", "P-03": "CampusHelp R3: Telegram / PWA", "P-04": "ЭЦҚ бар электрондық анықтамалар", "P-05": "Platonus-пен API интеграциясы", "P-06": "Жатақханадағы Wi-Fi", "P-07": "Қызметкерлерді кибергигиенаға оқыту", "P-08": "Барлық жүйенің сақтық көшірмесі", "P-09": "Ректоратқа арналған BI", "P-10": "ЖОО сайтын қайта жобалау"}
    data = []
    for r in rows:
        cod = int(r["business_value"]) + int(r["time_criticality"]) + int(r["risk_reduction"])
        data.append((r["id"], kk[r["id"]], cod / int(r["job_size"])))
    data.sort(key=lambda x: -x[2])
    fig, ax = plt.subplots(figsize=(8.5, 4))
    labels = [f"{i} {n[:42]}" for i, n, _ in data][::-1]
    vals = [v for *_, v in data][::-1]
    cols = [GREEN if "CampusHelp" in lbl else "#a9cbb9" for lbl in labels]
    ax.barh(labels, vals, color=cols)
    for i, v in enumerate(vals):
        ax.text(v + 0.1, i, f"{v:.2f}".replace(".", ","), va="center", fontsize=8)
    ax.set_xlabel("WSJF = кешіктіру құны / жұмыс көлемі")
    ax.set_title("Портфель бойынша WSJF рейтингі", fontsize=11)
    save(fig, "07-wsjf.png")
    return data


# ---------- 8. Жүктеме тесті ----------
def load():
    fig, ax = plt.subplots(figsize=(7, 3))
    x = np.arange(3)
    w = 0.35
    a = [115, 145, 151]
    b = [475, 526, 534]
    ax.bar(x - w / 2, a, w, label="50 клиент", color=LIGHT, edgecolor=GREEN)
    ax.bar(x + w / 2, b, w, label="200 клиент", color=GREEN)
    ax.axhline(800, color=RED, ls="--")
    ax.text(2.25, 810, "NFR-02 шегі 800 мс", color=RED, fontsize=8, ha="right")
    ax.set_xticks(x, ["p50", "p95", "p99"])
    ax.set_ylabel("мс")
    ax.legend(fontsize=8)
    ax.set_title("Жүктеме тесті: жауап уақыты (0% қате)", fontsize=11)
    save(fig, "08-load.png")


# ---------- 9. ЖИ eval ----------
def ai_eval():
    names = ["Accuracy", "Macro-F1", "Бөлім дәл", "Қамту", "Автомаршрут\nдәлдігі (≥0,6)"]
    vals = [73.2, 72.0, 80.4, 89.3, 88.6]
    target = [None, 82, 90, None, 95]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.bar(names, vals, color=GREEN)
    for i, (v, t) in enumerate(zip(vals, target)):
        ax.text(i, 4, f"{v}%".replace(".", ","), ha="center", fontsize=9, color="white", fontweight="bold")
        if t:
            ax.plot([i - 0.4, i + 0.4], [t, t], color=RED, lw=2)
            ax.text(i, t + 1.5, f"мақсат {t}%", color=RED, fontsize=7.5, ha="center")
    ax.set_ylim(0, 105)
    ax.set_ylabel("%")
    ax.set_title("Baseline классификатор, eval-жиын 56 мысал (07.12.2026)", fontsize=11)
    save(fig, "09-ai-eval.png")


# ---------- 10. Қамту ----------
def coverage():
    mods = [("messaging/views.py", 100), ("community/views.py", 99), ("core/views.py", 96), ("helpdesk/models.py", 92), ("helpdesk/services.py", 87), ("accounts/views.py", 85), ("helpdesk/classifier.py", 84), ("knowledge/views.py", 72), ("helpdesk/views.py", 67)]
    fig, ax = plt.subplots(figsize=(7.5, 3.3))
    n = [m for m, _ in mods][::-1]
    v = [c for _, c in mods][::-1]
    ax.barh(n, v, color=[RED if c < 80 else GREEN for c in v])
    ax.axvline(80, color=GREY, ls="--")
    ax.text(80.5, 8.4, "CI шегі 80%", fontsize=8, color=GREY)
    for i, c in enumerate(v):
        ax.text(c + 0.5, i, f"{c}%", va="center", fontsize=8)
    ax.set_xlim(0, 108)
    ax.set_title("Модульдер бойынша тестпен қамту (жалпы 89%)", fontsize=11)
    save(fig, "10-coverage.png")


# ---------- 11. CI іске қосулар (GitHub API) ----------
def ci_runs():
    import json

    runs = json.load(open(Path(__file__).parent.parent / "runs.json", encoding="utf8"))["workflow_runs"]
    return runs


# ---------- graphviz ----------
FONT = 'fontname="DejaVu Sans"'


def diagrams():
    groups = [
        ("1.1 Жобаны\nбасқару", ["1.1.1 Жарғы,\nбизнес-кейс", "1.1.2 Жоспар,\nтәуекел, бюджет", "1.1.3 Есеп\nжәне метрика"]),
        ("1.2 Өтініштер\nпорталы", ["1.2.1 Өтініш беру\nжәне мәртебе", "1.2.2 Кезек\nжәне SLA", "1.2.3 Білім қоры", "1.2.4 Қызмет\nаналитикасы"]),
        ("1.3 Әлеуметтік\nбөлім", ["1.3.1 Форум", "1.3.2 Жеке хаттар", "1.3.3 Хабарлан-\nдырулар"]),
        ("1.4 ЖИ-\nмаршруттау", ["1.4.1 Классифи-\nкатор", "1.4.2 Eval-жиын", "1.4.3 Дағдарыс\nмаршруты"]),
        ("1.5 Қауіпсіздік\nжәне сәйкестік", ["1.5.1 Аутенти-\nфикация", "1.5.2 Дербес\nдеректер", "1.5.3 Сканерлеу,\nқауіп моделі"]),
        ("1.6 Инфрақұрылым\nжәне шығару", ["1.6.1 CI/CD", "1.6.2 ҚР-дағы\nхостинг, бэкап", "1.6.3 Мониторинг"]),
        ("1.7 Енгізу", ["1.7.1 Оқыту", "1.7.2 Пилот\nжәне UAT", "1.7.3 Білім қорын\nтолтыру"]),
    ]
    body = []
    for gi, (g, kids) in enumerate(groups):
        body.append(f'g{gi} [label="{g}"]; P->g{gi};')
        prev = f"g{gi}"
        for ki, k in enumerate(kids):
            body.append(f'k{gi}_{ki} [label="{k}" fillcolor=white fontsize=8]; {prev}->k{gi}_{ki} [style=invis]; ')
            prev = f"k{gi}_{ki}"
        body.append("{rank=same; } ")
    dot("11-wbs", "digraph G { rankdir=TB; nodesep=0.15; ranksep=0.25; node [shape=box style=\"rounded,filled\" fillcolor=\"#eef4f0\" color=\"#2f5d4a\" fontname=\"DejaVu Sans\" fontsize=9 width=1.25]; edge [color=\"#2f5d4a\" arrowsize=0.6]; P [label=\"1. CampusHelp\" fillcolor=\"#2f5d4a\" fontcolor=white]; " + " ".join(body) + "}")
    dot("12-deps", f"""digraph G {{ rankdir=LR; node [shape=box style="rounded,filled" {FONT} fontsize=9]; edge [color="#555555"];
    subgraph cluster_ext {{ label="Сыртқы тәуелділіктер (бақыламаймыз)"; {FONT}; fontsize=10; color="#c0392b"; style=dashed;
      D01 [label="D-01 LDAP/AD\\nIT-қызметі" fillcolor="#fde2e2"]; D02 [label="D-02 Келісім, сақтау мерзімі\\nDPO" fillcolor="#fde2e2"]; D03 [label="D-03 ҚР-дағы ВМ\\nIT-қызметі" fillcolor="#f5b7b1" penwidth=2 color="#c0392b"]; D04 [label="D-04 SMTP" fillcolor="#fde2e2"]; D05 [label="D-05 Дағдарыс сөздігі\\nпсихолог" fillcolor="#fde2e2"]; D06 [label="D-06 Platonus үзіндісі" fillcolor="#fde2e2"]; }}
    node [fillcolor="#eef4f0" color="#2f5d4a"];
    CH28 [label="CH-28 SSO"]; CH24 [label="CH-24 Келісім"]; CH26 [label="CH-26 Сақтау мерзімі"]; CH27 [label="CH-27 Бэкап" penwidth=2 color="#c0392b"]; CH38 [label="CH-38 Жүктеме тесті" penwidth=2 color="#c0392b"]; CH30 [label="CH-30 E-mail"]; CH33 [label="CH-33 Дағдарыс маршруты"]; CH29 [label="CH-29 Импорт"];
    M3 [label="M3\\nR2-Must продта" shape=ellipse fillcolor="#2f5d4a" fontcolor=white]; M4 [label="M4 пилот\\ngo/no-go" shape=ellipse fillcolor="#2f5d4a" fontcolor=white];
    D01->CH28; D02->CH24; D02->CH26; D03->CH27 [color="#c0392b" penwidth=2]; D03->CH38 [color="#c0392b" penwidth=2]; D04->CH30; D05->CH33; D06->CH29;
    CH28->M3; CH24->M3; CH27->M3 [color="#c0392b" penwidth=2]; CH38->M3 [color="#c0392b" penwidth=2]; CH33->M3; M3->M4 [color="#c0392b" penwidth=2];
    }}""")
    dot("13-arch", f"""digraph G {{ rankdir=LR; node [shape=box style="rounded,filled" fillcolor="#eef4f0" color="#2f5d4a" {FONT} fontsize=10]; edge [{FONT} fontsize=8 color="#555555"];
    U [label="Браузер\\nстудент / қызметкер / әкімші\\n(kk / ru / en)" fillcolor=white];
    subgraph cluster_srv {{ label="Docker Compose (ҚР-дағы сервер)"; {FONT}; fontsize=10; style=dashed; color="#2f5d4a";
      G [label="gunicorn + Django 5.2 LTS\\nLoginRequiredMiddleware, CSRF"];
      subgraph cluster_apps {{ label="Django қосымшалары"; {FONT}; fontsize=9; color="#a9cbb9";
        A1 [label="accounts\\nрөлдер, профиль"]; A2 [label="helpdesk\\nөтініш, SLA, тіркеме"]; A3 [label="knowledge\\nбілім қоры"]; A4 [label="community\\nфорум, шағым"]; A5 [label="messaging\\nжеке хаттар"]; A6 [label="core\\nхабарландыру, /healthz"]; }}
      DB [label="PostgreSQL 17\\n(том pgdata)" shape=cylinder]; MED [label="media томы\\nтіркемелер" shape=cylinder]; K [label="Uptime Kuma\\n(monitoring профилі)"]; }}
    AI [label="ЖИ провайдері\\nbaseline (әдепкі) немесе\\nOllama / OpenAI-үйлесімді API" fillcolor="#fef5e7" color="#d68910"];
    U->G [label="HTTPS"]; G->A1; G->A2; G->A3; G->A4; G->A5; G->A6; A2->DB; A3->DB; A4->DB; A5->DB; A1->DB; A2->MED; A2->AI [label="redact()-тан кейінгі мәтін" style=dashed]; K->A6 [label="1 мин сайын" style=dashed];
    }}""")
    dot("14-cicd", f"""digraph G {{ rankdir=LR; node [shape=box style="rounded,filled" fillcolor="#eef4f0" color="#2f5d4a" {FONT} fontsize=9]; edge [color="#555555"];
    PR [label="Pull request\\nнемесе push" fillcolor=white];
    L [label="lint-test\\nruff · аудармалар · миграциялар\\ncheck --deploy · pytest ≥80%"]; E [label="e2e\\nPlaywright (Chromium)"]; S [label="security\\ngitleaks · pip-audit (OSV)\\nTrivy fs"]; D [label="docker\\nбейне жинау · /healthz smoke\\nTrivy image · SBOM (Syft)"];
    M [label="main-ге\\nбіріктіру" shape=diamond fillcolor=white];
    CD [label="CD: GHCR-ге бейне\\n:толық SHA және :latest\\nenvironment demo"]; H [label="deploy-hook\\n→ /healthz smoke"];
    PR->L; PR->E; PR->S; PR->D; L->M; E->M; S->M; D->M; M->CD [label="CI сәтті болса ғана"]; CD->H;
    }}""")
    dot("15-dfd", f"""digraph G {{ rankdir=LR; node [{FONT} fontsize=9]; edge [{FONT} fontsize=8];
    U [label="Студент /\\nқызметкер" shape=box];
    subgraph cluster_tb {{ label="Сенім шекарасы: ҚР-дағы ЖОО сервері"; {FONT}; fontsize=9; color="#c0392b"; style=dashed;
      W [label="Django + gunicorn" shape=ellipse style=filled fillcolor="#eef4f0"]; DB [label="PostgreSQL\\nпайдаланушылар,\\nөтініштер" shape=cylinder]; FS [label="media/\\nтіркемелер" shape=cylinder]; }}
    LLM [label="Сыртқы LLM" shape=box style=dashed]; LDAP [label="ЖОО LDAP/AD\\n(R2, CH-28)" shape=box style=dashed];
    U->W [label="HTTPS: логин, құпиясөз,\\nфайлдар"]; W->DB [label="SQL"]; W->FS [label="файл"]; W->LLM [label="redact() кейінгі мәтін\\nAI_PROVIDER≠baseline" style=dashed]; LDAP->W [label="bind" style=dashed dir=both];
    }}""")
    dot("16-storymap", f"""digraph G {{ rankdir=TB; node [shape=box style="rounded,filled" {FONT} fontsize=9]; edge [style=invis];
    subgraph cluster_r {{ label=""; color=white;
      a1 [label="Жауапты өзі табу" fillcolor="#2f5d4a" fontcolor=white]; a2 [label="Өтініш беру" fillcolor="#2f5d4a" fontcolor=white]; a3 [label="Шешімді күту" fillcolor="#2f5d4a" fontcolor=white]; a4 [label="Өтінішті өңдеу\\n(қызметкер)" fillcolor="#2f5d4a" fontcolor=white]; a5 [label="Басқару\\n(басшы)" fillcolor="#2f5d4a" fontcolor=white]; }}
    node [fillcolor="#d5f5e3"];
    b1 [label="R1 ✓\\nCH-11 білім қорынан іздеу\\nCH-12 мақаланы бағалау\\nCH-13 форумда сұрау"]; b2 [label="R1 ✓\\nCH-01 сипаттама\\nCH-05 файл тіркеу\\nCH-09 санат кеңесі"]; b3 [label="R1 ✓\\nCH-02 мәртебе, мерзім\\nCH-18 хабарламалар\\nCH-07 жабу, бағалау"]; b4 [label="R1 ✓\\nCH-03 SLA бойынша кезек\\nCH-06, CH-08 жауап, шаблон\\nCH-04 қайта бағыттау"]; b5 [label="R1 ✓\\nCH-10 SLA/CSAT\\nстатистикасы"];
    node [fillcolor="#fef5e7"];
    c1 [label="R2\nCH-37 экран оқу\nқұралымен қолжетімділік"]; c2 [label="R2\nCH-28 SSO, CH-24 келісім\nCH-33 дағдарыс маршруты"]; c3 [label="R2\nCH-30 e-mail"]; c4 [label="R2\nCH-32 жұмыс сағаттары\nCH-23 2FA"]; c5 [label="R2\nCH-31 эскалация\nCH-36 reroute rate"];
    node [fillcolor="#eaf2f8"];
    d1 [label="R3\nCH-41 қазақша\nморфологиялық іздеу"]; d2 [label="R3\nCH-40 PWA"]; d3 [label="R3\nCH-39 Telegram"]; d4 [label="R3\nCH-43 атымен\nтолтырылатын шаблон"]; d5 [label="R3\nCH-45 апталық\nSLA есебі"];
    a1->b1->c1->d1; a2->b2->c2->d2; a3->b3->c3->d3; a4->b4->c4->d4; a5->b5->c5->d5;
    {{rank=same; a1 a2 a3 a4 a5}} {{rank=same; b1 b2 b3 b4 b5}} {{rank=same; c1 c2 c3 c4 c5}} {{rank=same; d1 d2 d3 d4 d5}}
    }}""")


def code_images():
    from pygments import highlight
    from pygments.formatters import ImageFormatter
    from pygments.lexers import PythonLexer

    snippets = {
        "17-code-safe-next.png": (REPO / "core/views.py", "def _safe_next", 11),
        "18-code-classifier.png": (REPO / "helpdesk/classifier.py", "def classify_baseline", 29),
        "19-code-sla.png": (REPO / "helpdesk/models.py", "    def compute_due_at", 21),
    }
    for name, (path, marker, n) in snippets.items():
        lines = path.read_text(encoding="utf8").splitlines()
        i = next(k for k, line in enumerate(lines) if line.startswith(marker))
        code = "\n".join(lines[i : i + n])
        img = highlight(code, PythonLexer(), ImageFormatter(font_name="DejaVu Sans Mono", font_size=15, line_numbers=True, line_number_start=i + 1, style="friendly", image_pad=14))
        (OUT / name).write_bytes(img)


if __name__ == "__main__":
    milestones()
    stakeholders()
    mc = monte_carlo()
    print("MC", mc[0], round(mc[1], 3), "hist mean", round(float(mc[2].mean()), 2), "zeros", int((mc[2] == 0).sum()))
    raid_heat()
    cashflow()
    sensitivity()
    print("WSJF", wsjf())
    load()
    ai_eval()
    coverage()
    diagrams()
    code_images()
    print(sorted(p.name for p in OUT.glob("*.png")))
