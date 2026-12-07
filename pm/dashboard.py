"""Дашборд проекта CampusHelp (ЛЗ 14; используется и в ЛЗ 9, 10). Только бесплатные инструменты.

    pip install -r requirements-pm.txt
    streamlit run pm/dashboard.py
    # с реальными данными GitHub:
    GITHUB_TOKEN=... python -m pm.export_github OWNER/REPO && streamlit run pm/dashboard.py

Источники: снимок GitHub (pm/data/github/*), CSV-артефакты из docs/ (вехи, бюджет, RAID,
зависимости, портфель), throughput для Монте-Карло (pm/data/throughput_*.csv).
"""

from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pm import metrics  # noqa: E402
from pm.export_github import load  # noqa: E402
from pm.wsjf import rank  # noqa: E402

DOCS = ROOT / "docs"
FILES = {
    "backlog": DOCS / "04-backlog" / "backlog.csv",
    "milestones": DOCS / "05-wbs-release" / "milestones.csv",
    "dependencies": DOCS / "05-wbs-release" / "dependencies.csv",
    "raid": DOCS / "07-risk-security" / "raid.csv",
    "budget": DOCS / "08-sow-sla-budget" / "budget.csv",
    "portfolio": DOCS / "14-portfolio" / "portfolio.csv",
}


def read_csv(name: str) -> pd.DataFrame | None:
    path = FILES[name]
    return pd.read_csv(path) if path.exists() else None


def latest_snapshot() -> Path | None:
    env = os.environ.get("CAMPUSHELP_SNAPSHOT")
    if env:
        return Path(env)
    dirs = (
        sorted((ROOT / "pm" / "data" / "github").glob("*/"), key=lambda p: p.stat().st_mtime)
        if (ROOT / "pm" / "data" / "github").exists()
        else []
    )
    return dirs[-1] if dirs else None


def missing(what: str, how: str) -> None:
    st.info(f"Нет данных: {what}. {how}")


st.set_page_config(page_title="CampusHelp — дашборд проекта", layout="wide")
st.title("CampusHelp — дашборд проекта")

snap_dir = latest_snapshot()
snap = load(snap_dir) if snap_dir else None
st.caption(
    f"Снимок GitHub: `{snap_dir.name if snap_dir else '—'}` · обновлён {dt.datetime.fromtimestamp(snap_dir.stat().st_mtime):%d.%m.%Y %H:%M}"
    if snap_dir
    else "Снимок GitHub не найден — разделы «Поток» и «DORA» пусты. Выполни: python -m pm.export_github OWNER/REPO"
)

tabs = st.tabs(["Вехи и прогноз", "Поток", "DORA", "Бюджет", "Риски", "Зависимости", "Портфель (WSJF)"])

with tabs[0]:
    backlog = read_csv("backlog")
    if backlog is not None:
        c = st.columns(4)
        done = backlog[backlog.status == "Done"]
        c[0].metric("Историй готово", f"{len(done)} / {len(backlog)}")
        c[1].metric("Story points готово", f"{done.story_points.sum()} / {backlog.story_points.sum()}")
        for i, rel in enumerate(["R2", "R3"], start=2):
            part = backlog[backlog.release == rel]
            c[i].metric(f"Осталось в {rel}", f"{(part.status != 'Done').sum()} историй")
        st.progress(len(done) / len(backlog), text="Прогресс бэклога по количеству историй")
    else:
        missing("бэклог", f"Ожидается {FILES['backlog'].relative_to(ROOT)}")
    ms = read_csv("milestones")
    if ms is not None:
        st.subheader("Вехи")
        st.dataframe(ms, hide_index=True, width="stretch")
    throughput_files = sorted((ROOT / "pm" / "data").glob("throughput_*.csv"))
    if backlog is not None and throughput_files:
        from pm.monte_carlo import forecast, load_throughput

        st.subheader("Прогноз Монте-Карло (10 000 прогонов)")
        source = st.selectbox("История throughput", [p.name for p in throughput_files])
        remaining = int(((backlog.release == "R2") & (backlog.status != "Done")).sum())
        start = st.date_input("Старт", dt.date(2026, 12, 14))
        fc = forecast(load_throughput(ROOT / "pm" / "data" / source), remaining, start)
        st.write(f"R2: {remaining} элементов")
        st.dataframe(
            pd.DataFrame([{"вероятность": f"P{p}", "недель": fc.percentile_weeks(p), "дата": fc.date_for(p)} for p in (50, 70, 85, 95)]),
            hide_index=True,
        )

with tabs[1]:
    if snap:
        items = metrics.build_items(snap)
        now = dt.datetime.now(dt.UTC)
        days = st.slider("Окно, дней", 7, 90, 14)
        s = metrics.flow_summary(items, now - dt.timedelta(days=days), now)
        c = st.columns(4)
        c[0].metric("Throughput", s["throughput"])
        c[1].metric("Cycle time P85, дн.", s["cycle_p85_days"] or "—")
        c[2].metric("WIP", s["wip_at_end"])
        c[3].metric("Заблокировано", s["blocked_now"])
        st.subheader("Доска")
        cols = st.columns(3)
        for col, state in zip(cols, ["To Do", "In Progress", "Review"], strict=True):
            col.markdown(f"**{state}**")
            for i in items:
                if not i.closed and i.state_at(now) == state:
                    col.markdown(f"- #{i.number} {i.title}{' 🚫' if i.blocked else ''}")
        st.subheader("CFD")
        cfd = pd.DataFrame(metrics.cfd(items, (now - dt.timedelta(days=days)).date(), now.date())).set_index("day")
        st.area_chart(cfd[list(reversed(metrics.STATES))])
        st.subheader("Стареющие задачи")
        st.dataframe(pd.DataFrame(metrics.aging_wip(items, now), columns=["#", "задача", "дней в работе"]).round(1), hide_index=True)
    else:
        missing("снимок GitHub", "python -m pm.export_github OWNER/REPO")

with tabs[2]:
    if snap:
        since = st.date_input("С даты", dt.date.today() - dt.timedelta(days=30))
        r = metrics.dora(snap, dt.datetime.combine(since, dt.time(), tzinfo=dt.UTC), dt.datetime.now(dt.UTC))
        c = st.columns(4)
        c[0].metric("Деплоев в неделю", r["deploys_per_week"], help=r["levels"]["deploys_per_week"])
        c[1].metric("Lead time, ч (медиана)", r["lead_time_hours_median"] or "—", help=r["levels"]["lead_time_hours"])
        cfr = r["change_failure_rate"]
        c[2].metric("Change failure rate", f"{cfr * 100:.0f} %" if cfr is not None else "—", help=r["levels"]["change_failure_rate"])
        c[3].metric("Восстановление, ч", r["restore_hours_median"] or "—", help=r["levels"]["restore_hours"])
        st.json(r["levels"])
        st.caption("Уровни — ориентиры DORA 2024 по вторичным источникам; сверить на dora.dev/research.")
    else:
        missing("снимок GitHub", "python -m pm.export_github OWNER/REPO")

with tabs[3]:
    budget = read_csv("budget")
    if budget is not None:
        planned, actual = budget.planned_kzt.sum(), budget.actual_kzt.sum()
        c = st.columns(3)
        c[0].metric("План, ₸", f"{planned:,.0f}".replace(",", " "))
        c[1].metric("Факт, ₸", f"{actual:,.0f}".replace(",", " "))
        c[2].metric("Освоение", f"{actual / planned:.0%}" if planned else "—")
        st.bar_chart(budget.set_index("category")[["planned_kzt", "actual_kzt"]])
        st.dataframe(budget, hide_index=True, width="stretch")
    else:
        missing("бюджет", f"Ожидается {FILES['budget'].relative_to(ROOT)}")

with tabs[4]:
    raid = read_csv("raid")
    if raid is not None:
        # score = вероятность × влияние; у Assumption/Issue там «—», поэтому приводим к числу явно,
        # иначе pandas сортирует строки и «9» оказывается выше «16».
        risks = (
            raid[raid.type == "Risk"].assign(score=lambda d: pd.to_numeric(d.score, errors="coerce")).sort_values("score", ascending=False)
        )
        st.metric("Открытых рисков", int((risks.status != "Closed").sum()))
        st.subheader("Топ-5 рисков")
        st.dataframe(
            risks.head(5)[["id", "description", "probability", "impact", "score", "owner", "strategy", "trigger"]],
            hide_index=True,
            width="stretch",
        )
        st.subheader("Весь RAID-лог")
        st.dataframe(raid, hide_index=True, width="stretch")
    else:
        missing("RAID-лог", f"Ожидается {FILES['raid'].relative_to(ROOT)}")

with tabs[5]:
    deps = read_csv("dependencies")
    if deps is not None:
        st.dataframe(deps, hide_index=True, width="stretch")
    else:
        missing("зависимости", f"Ожидается {FILES['dependencies'].relative_to(ROOT)}")

with tabs[6]:
    portfolio = read_csv("portfolio")
    if portfolio is not None:
        ranked = pd.DataFrame(rank(portfolio.astype(str).to_dict("records")))
        st.dataframe(ranked[["rank", "id", "name", "cost_of_delay", "job_size", "wsjf"]], hide_index=True, width="stretch")
        st.bar_chart(ranked.set_index("id")["wsjf"])
    else:
        missing("портфель", f"Ожидается {FILES['portfolio'].relative_to(ROOT)}")
