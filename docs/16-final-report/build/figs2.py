"""Курстық жұмыс форматына арналған қосымша суреттер (2-нұсқа).

Барлық сандар есептің өзіндегі фактілерден алынады.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyBboxPatch, Patch

OUT = Path(__file__).parent / "img"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
S1, S2, S3 = "#257de0", "#f47230", "#00b894"
GOOD, CRIT, SKIP = "#0aac23", "#dc3c3d", "#c2c2c2"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
})


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def competency():
    names = ["PM құралдары (Jira, Confluence)", "Agile / Scrum, Kanban", "Талаптар, бизнес-талдау",
             "SDLC, CI/CD, DevOps", "Бюджет, қаржылық бақылау", "Тәуекелдерді басқару", "Ағылшын тілі", "ЖИ құралдары"]
    freq = [7, 4, 4, 3, 2, 2, 2, 0]
    lvl = [3, 4, 5, 5, 4, 4, 2, 5]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True, gridspec_kw={"wspace": 0.08})
    y = range(len(names))[::-1]
    for ax, vals, lim, col, title in ((a, freq, 10, S1, "Вакансиялардағы жиілік (10-нан, төменгі шек)"),
                                      (b, lvl, 5, S2, "Өзін-өзі бағалау (1–5)")):
        ax.barh(list(y), vals, color=col, height=0.55, edgecolor="white", linewidth=1)
        for yi, v in zip(y, vals):
            ax.text(v + lim * 0.015, yi, f"{v}", va="center", fontsize=9, color=INK)
        ax.set_xlim(0, lim * 1.08)
        ax.set_title(title, fontsize=10, color=INK, loc="left")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
    a.set_yticks(list(y), names)
    b.spines["left"].set_visible(False)
    save(fig, "26-competency.png")


def raci():
    cols = ["Студент", "Демеуші", "Қызмет\nбасшылары", "IT-\nқызметі", "DPO /\nзаңгер", "Психолог"]
    rows = [
        ("Жарғы, бизнес-кейс", ["R", "A", "C", "C", "I", ""]),
        ("Бэклог басымдықтары", ["R, A", "C", "C", "I", "I", ""]),
        ("Әзірлеу, код ревью", ["R, A", "", "", "C", "", ""]),
        ("Архитектура, хостинг (ADR)", ["R", "I", "", "A", "C", ""]),
        ("ДД: келісім, сақтау мерзімі", ["R", "I", "", "C", "A", ""]),
        ("Дағдарыс маршруты (CH-33)", ["R", "I", "", "", "C", "A"]),
        ("UAT, R2-ні қабылдау", ["C", "I", "A, R", "C", "C", "C"]),
        ("Пилот бойынша go/no-go", ["R", "A", "C", "C", "C", ""]),
        ("Шығару, кері қайтару", ["R, A", "I", "I", "C", "", ""]),
        ("ДД-мен байланысты инцидент", ["R", "I", "I", "C", "A", ""]),
    ]
    fill = {"": "white", "I": "#efefef", "C": "#cce3fd", "R": "#84b9f3", "A": "#2370cd", "R, A": "#2370cd", "A, R": "#2370cd"}
    fig, ax = plt.subplots(figsize=(10, 5.2))
    n, m = len(rows), len(cols)
    for i, (label, vals) in enumerate(rows):
        yy = n - 1 - i
        ax.text(-0.1, yy + 0.5, label, ha="right", va="center", fontsize=9.5)
        for j, v in enumerate(vals):
            ax.add_patch(plt.Rectangle((j, yy), 1, 1, facecolor=fill[v], edgecolor="white", lw=2))
            ax.text(j + 0.5, yy + 0.5, v or "—", ha="center", va="center", fontsize=10,
                    color="white" if "A" in v else (INK if v else AXIS), fontweight="bold" if "A" in v else "normal")
    for j, c in enumerate(cols):
        ax.text(j + 0.5, n + 0.15, c, ha="center", va="bottom", fontsize=9)
    ax.set_xlim(-4.2, m)
    ax.set_ylim(-1.1, n + 0.9)
    ax.axis("off")
    handles = [Patch(facecolor=fill[k], edgecolor=AXIS, label=t) for k, t in
               (("A", "A — жауап береді"), ("R", "R — орындайды"), ("C", "C — кеңес береді"), ("I", "I — хабардар"))]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.6, -0.04), ncol=4, frameon=False, fontsize=9)
    save(fig, "27-raci.png")


def backlog():
    rel = ["R1 — MVP", "R2 — Пилот", "R3 — Масштабтау"]
    done = [74, 0, 0]
    must = [0, 21, 0]
    rest = [0, 40, 25]
    fig, ax = plt.subplots(figsize=(9, 2.9))
    y = [2, 1, 0]
    left = [0, 0, 0]
    for vals, col, lab in ((done, S1, "Орындалды"), (must, S2, "Must — пилотқа кіреді"), (rest, S3, "Қалған көлем")):
        ax.barh(y, vals, left=left, color=col, height=0.55, edgecolor="white", linewidth=2, label=lab)
        for yi, l, v in zip(y, left, vals):
            if v:
                ax.text(l + v / 2, yi, f"{v} SP", ha="center", va="center", color="white", fontsize=9.5, fontweight="bold")
        left = [a + b for a, b in zip(left, vals)]
    stories = ["21 тарих", "17 тарих", "7 тарих"]
    for yi, tot, s in zip(y, left, stories):
        ax.text(tot + 1.2, yi, f"{tot} SP · {s}", va="center", fontsize=9.5)
    ax.set_yticks(y, rel)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 92)
    ax.set_xlabel("Story points")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.22), ncol=3, frameon=False, fontsize=9.5)
    save(fig, "28-backlog.png")


def ci_runs():
    rows = [("CI · push (main)", 2, 1, 0), ("CI · workflow_dispatch", 1, 0, 0), ("CI · pull_request (Dependabot)", 6, 0, 0),
            ("CD · workflow_run", 3, 0, 1), ("PM status report · schedule", 1, 0, 0), ("Dependabot · dynamic", 5, 0, 0)]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    y = list(range(len(rows)))[::-1]
    left = [0] * len(rows)
    for k, (col, lab) in enumerate(((GOOD, "✓ сәтті"), (CRIT, "✗ сәтсіз"), (SKIP, "○ өткізілді"))):
        vals = [r[k + 1] for r in rows]
        ax.barh(y, vals, left=left, color=col, height=0.55, edgecolor="white", linewidth=2, label=lab)
        for yi, l, v in zip(y, left, vals):
            if v:
                ax.text(l + v / 2, yi, str(v), ha="center", va="center", color="white" if col != SKIP else INK, fontsize=9.5, fontweight="bold")
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(y, [r[0] for r in rows])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 7)
    ax.set_xlabel("Іске қосулар саны (08–12.12.2026, барлығы 20)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=False, fontsize=9.5)
    save(fig, "30-ci-runs.png")


def pyramid():
    fig, ax = plt.subplots(figsize=(9, 4.6))
    levels = [  # (жоғарыдан төмен) атауы, саны, құрал
        ("E2E", "2 тест", "Playwright", "#1b64be"),
        ("Модульдік + интеграциялық", "48 тест", "pytest-django", "#519ced"),
        ("Статикалық + күзет-тесттер", "49 тест", "ruff, i18n гейті, check --deploy, AST", "#b6d5f8"),
    ]
    h = 1.0
    for i, (name, cnt, tool, col) in enumerate(levels):
        top = 3 - i
        y0, y1 = top - 1, top
        hw0, hw1 = 1.6 + (3 - y0) * 1.3, 1.6 + (3 - y1) * 1.3
        poly = Polygon([(-hw0, y0), (hw0, y0), (hw1, y1), (-hw1, y1)], closed=True, facecolor=col, edgecolor="white", lw=3)
        ax.add_patch(poly)
        txtcol = "white" if i < 2 else INK
        ax.text(0, y0 + 0.6, name, ha="center", va="center", fontsize=9.5, color=txtcol, fontweight="bold")
        ax.text(0, y0 + 0.3, f"{cnt} · {tool}", ha="center", va="center", fontsize=9, color=txtcol)
    for k, (t1, t2) in enumerate((("ЖИ сапасы (eval)", "56 мысал · run_eval.py"),
                                  ("Қабылдау прогоны", "10 сценарий · Playwright"),
                                  ("Қауіпсіздік және жүктеме", "gitleaks, pip-audit, Trivy, k6"))):
        yy = 2.55 - k * 0.95
        ax.add_patch(FancyBboxPatch((5.7, yy - 0.36), 5.0, 0.72, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    facecolor="white", edgecolor=AXIS, lw=1.2))
        ax.text(8.2, yy + 0.13, t1, ha="center", va="center", fontsize=9.5, fontweight="bold")
        ax.text(8.2, yy - 0.16, t2, ha="center", va="center", fontsize=8.5, color=INK2)
    ax.text(8.2, 3.15, "Пирамидадан тыс тексерістер", ha="center", fontsize=9.5, color=INK2)
    ax.set_xlim(-5.6, 10.9)
    ax.set_ylim(-0.1, 3.4)
    ax.set_aspect("equal")
    ax.axis("off")
    save(fig, "31-pyramid.png")


def budget():
    items = [("Әзірлеу", 1934615), ("Сүйемелдеу", 725481), ("Инфрақұрылым", 360000), ("Оқыту", 119249)]
    fig, ax = plt.subplots(figsize=(9, 2.6))
    y = list(range(len(items)))[::-1]
    vals = [v for _, v in items]
    ax.barh(y, vals, color=S1, height=0.55, edgecolor="white", linewidth=2)
    tot = sum(vals)
    for yi, v in zip(y, vals):
        ax.text(v + 25000, yi, f"{v:,.0f} ₸ ({v / tot:.0%})".replace(",", " "), va="center", fontsize=9.5)
    ax.set_yticks(y, [n for n, _ in items])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 2_600_000)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x / 1e6:.1f} млн"))
    ax.set_xlabel("1-жыл бюджеті, барлығы " + f"{tot:,.0f} ₸".replace(",", " "))
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    save(fig, "32-budget.png")


if __name__ == "__main__":
    competency(); raci(); backlog(); ci_runs(); pyramid(); budget()
    print("ok")
