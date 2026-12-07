"""Расчёт метрик потока (ЛЗ 9) и DORA (ЛЗ 10) по снимку GitHub из pm/export_github.py.

Чистые функции без сети: их проверяют тесты (tests/test_pm.py), и их же вызывают отчёты и дашборд.

Рабочий процесс на доске задаётся метками issues (история меток есть в REST API, а история
поля Status в GitHub Projects — нет):
    без метки → To Do;  «status: in progress» → In Progress;  «status: review» → Review;
    закрыто (кроме «not planned») → Done;  «blocked» — флаг блокировки.
"""

from __future__ import annotations

import datetime as dt
import math
import statistics
from collections import Counter
from dataclasses import dataclass, field

IN_PROGRESS, REVIEW, BLOCKED, INCIDENT = "status: in progress", "status: review", "blocked", "incident"
STATES = ("To Do", "In Progress", "Review", "Done")
LABEL_STATE = {IN_PROGRESS: "In Progress", REVIEW: "Review"}

# Ориентиры DORA (отчёт 2024, по вторичным источникам — сверить на https://dora.dev/research/).
DORA_LEVELS = {
    "deploys_per_week": [(7, "Elite"), (1, "High"), (0.25, "Medium"), (0, "Low")],  # ≥ порога
    "lead_time_hours": [(24, "Elite"), (24 * 7, "High"), (24 * 30, "Medium"), (float("inf"), "Low")],  # ≤ порога
    # В отчёте 2024 у Medium CFR ниже, чем у High (немонотонно), поэтому High и Medium объединены.
    "change_failure_rate": [(0.05, "Elite"), (0.20, "High/Medium"), (1.0, "Low")],  # ≤ порога
    "restore_hours": [(1, "Elite"), (24, "High/Medium"), (24 * 30, "Low"), (float("inf"), "Low")],  # ≤ порога
}


def ts(value: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def p85(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[math.ceil(0.85 * len(s)) - 1]  # nearest-rank


def week_start(d: dt.datetime) -> dt.date:
    day = d.date()
    return day - dt.timedelta(days=day.weekday())


# ---------------------------------------------------------------- поток ----


@dataclass
class Item:
    number: int
    title: str
    created: dt.datetime
    started: dt.datetime | None = None
    closed: dt.datetime | None = None
    transitions: list[tuple[dt.datetime, str]] = field(default_factory=list)
    blocked: bool = False
    labels: tuple[str, ...] = ()

    @property
    def cycle_days(self) -> float | None:
        return (self.closed - self.started).total_seconds() / 86400 if self.closed and self.started else None

    @property
    def lead_days(self) -> float | None:
        return (self.closed - self.created).total_seconds() / 86400 if self.closed else None

    def state_at(self, moment: dt.datetime) -> str | None:
        if moment < self.created:
            return None
        state = "To Do"
        for when, new_state in self.transitions:
            if when <= moment:
                state = new_state
        return state


def build_items(snapshot: dict) -> list[Item]:
    events_by_issue: dict[int, list[dict]] = {}
    for ev in snapshot.get("issue_events", []):
        num = (ev.get("issue") or {}).get("number")
        if num is not None:
            events_by_issue.setdefault(num, []).append(ev)

    items = []
    for issue in snapshot.get("issues", []):
        if issue.get("state_reason") == "not_planned":
            continue  # отменённая работа не входит в поток
        item = Item(
            number=issue["number"],
            title=issue["title"],
            created=ts(issue["created_at"]),
            labels=tuple(lbl["name"] for lbl in issue.get("labels", [])),
        )
        item.blocked = BLOCKED in item.labels and issue["state"] == "open"
        active: list[str] = []  # метки статуса, висящие сейчас
        for ev in sorted(events_by_issue.get(issue["number"], []), key=lambda e: e["created_at"]):
            when, kind = ts(ev["created_at"]), ev["event"]
            name = (ev.get("label") or {}).get("name")
            if kind == "labeled" and name in LABEL_STATE:
                active.append(name)
                item.started = item.started or when
                item.transitions.append((when, LABEL_STATE[name]))
            elif kind == "unlabeled" and name in LABEL_STATE:
                active = [a for a in active if a != name]
                item.transitions.append((when, LABEL_STATE[active[-1]] if active else "To Do"))
            elif kind == "closed":
                item.transitions.append((when, "Done"))
            elif kind == "reopened":
                item.transitions.append((when, LABEL_STATE[active[-1]] if active else "To Do"))
        if issue["state"] == "closed":
            item.closed = ts(issue["closed_at"])
            if not item.transitions or item.transitions[-1][1] != "Done":
                item.transitions.append((item.closed, "Done"))
            item.started = item.started or item.created  # закрыли, не проведя через «в работе»
        items.append(item)
    return items


def flow_summary(items: list[Item], start: dt.datetime, end: dt.datetime) -> dict:
    done = [i for i in items if i.closed and start <= i.closed < end]
    cycle = [i.cycle_days for i in done if i.cycle_days is not None]
    wip_end = [i for i in items if i.state_at(end - dt.timedelta(seconds=1)) in ("In Progress", "Review")]
    return {
        "throughput": len(done),
        "cycle_mean_days": round(statistics.mean(cycle), 2) if cycle else None,
        "cycle_p85_days": round(p85(cycle), 2) if cycle else None,
        "lead_mean_days": round(statistics.mean([i.lead_days for i in done]), 2) if done else None,
        "wip_at_end": len(wip_end),
        "blocked_now": sum(1 for i in items if i.blocked),
        "done_numbers": [i.number for i in done],
    }


def cfd(items: list[Item], start: dt.date, end: dt.date) -> list[dict]:
    """Накопительная диаграмма потока: число элементов в каждом состоянии на конец каждого дня."""
    rows, day = [], start
    while day <= end:
        moment = dt.datetime.combine(day, dt.time(23, 59, 59), tzinfo=dt.UTC)
        counts = Counter(i.state_at(moment) for i in items)
        rows.append({"day": day.isoformat(), **{s: counts.get(s, 0) for s in STATES}})
        day += dt.timedelta(days=1)
    return rows


def time_in_state(items: list[Item], end: dt.datetime) -> dict[str, float]:
    """Сумма дней, проведённых элементами в каждом состоянии — где копится работа (узкое место)."""
    total: Counter = Counter()
    for i in items:
        points = [(i.created, "To Do"), *i.transitions]
        for (t0, s0), (t1, _s1) in zip(points, [*points[1:], (end, None)], strict=True):
            if s0 != "Done" and t1 > t0:
                total[s0] += (t1 - t0).total_seconds() / 86400
    return {s: round(total.get(s, 0.0), 1) for s in STATES if s != "Done"}


def aging_wip(items: list[Item], now: dt.datetime) -> list[tuple[int, str, float]]:
    out = [(i.number, i.title, (now - i.started).total_seconds() / 86400) for i in items if i.started and not i.closed]
    return sorted(out, key=lambda x: -x[2])


# ----------------------------------------------------------------- DORA ----


@dataclass
class Deploy:
    at: dt.datetime
    ok: bool
    sha: str


def deployments(snapshot: dict) -> list[Deploy]:
    """Деплои из Deployments API (статус последней записи), иначе — из запусков CD-workflow."""
    out = []
    for d in snapshot.get("deployments", []):
        states = [s["state"] for s in d.get("statuses", [])]  # API отдаёт от новых к старым
        final = next((s for s in states if s in ("success", "failure", "error")), None)
        if final:
            out.append(Deploy(ts(d["created_at"]), final == "success", d["sha"]))
    if not out:
        for r in snapshot.get("cd_runs", []):
            if r.get("conclusion") in ("success", "failure"):
                out.append(Deploy(ts(r["created_at"]), r["conclusion"] == "success", r["head_sha"]))
    return sorted(out, key=lambda d: d.at)


def dora(snapshot: dict, start: dt.datetime, end: dt.datetime) -> dict:
    deps = [d for d in deployments(snapshot) if start <= d.at < end]
    ok = [d for d in deps if d.ok]
    weeks = max((end - start).days / 7, 1 / 7)

    # Lead time: коммит в main → первый успешный деплой не раньше коммита.
    lead_hours = []
    all_ok = [d for d in deployments(snapshot) if d.ok]
    for c in snapshot.get("commits", []):
        committed = ts(c["commit"]["committer"]["date"])
        if not (start <= committed < end):
            continue
        nxt = next((d for d in all_ok if d.at >= committed), None)
        if nxt:
            lead_hours.append((nxt.at - committed).total_seconds() / 3600)

    incidents = [i for i in snapshot.get("issues", []) if INCIDENT in {lbl["name"] for lbl in i.get("labels", [])}]
    incidents = [i for i in incidents if start <= ts(i["created_at"]) < end]
    caused = set()
    for inc in incidents:  # инцидент в течение 48 ч после успешного деплоя — деплой считается неудачным изменением
        t = ts(inc["created_at"])
        prev = [d for d in ok if d.at <= t and (t - d.at) <= dt.timedelta(hours=48)]
        if prev:
            caused.add(prev[-1].at)
    failures = sum(1 for d in deps if not d.ok) + len(caused)

    restore = [(ts(i["closed_at"]) - ts(i["created_at"])).total_seconds() / 3600 for i in incidents if i.get("closed_at")]
    for idx, d in enumerate(deps):  # провал деплоя → следующий успешный
        if not d.ok:
            nxt = next((x for x in deps[idx + 1 :] if x.ok), None)
            if nxt:
                restore.append((nxt.at - d.at).total_seconds() / 3600)

    result = {
        "period_days": (end - start).days,
        "deploys_total": len(deps),
        "deploys_ok": len(ok),
        "deploys_per_week": round(len(ok) / weeks, 2),
        "lead_time_hours_median": round(statistics.median(lead_hours), 1) if lead_hours else None,
        "lead_time_samples": len(lead_hours),
        "change_failure_rate": round(failures / len(deps), 3) if deps else None,
        "restore_hours_median": round(statistics.median(restore), 1) if restore else None,
        "incidents": len(incidents),
    }
    result["levels"] = {
        "deploys_per_week": level("deploys_per_week", result["deploys_per_week"]),
        "lead_time_hours": level("lead_time_hours", result["lead_time_hours_median"]),
        "change_failure_rate": level("change_failure_rate", result["change_failure_rate"]),
        "restore_hours": level("restore_hours", result["restore_hours_median"]),
    }
    return result


def level(metric: str, value: float | None) -> str:
    if value is None:
        return "нет данных"
    for threshold, name in DORA_LEVELS[metric]:
        if (metric == "deploys_per_week" and value >= threshold) or (metric != "deploys_per_week" and value <= threshold):
            return name
    return "Low"
