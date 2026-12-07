"""Отчёты по метрикам потока (ЛЗ 9) и DORA (ЛЗ 10) из снимка GitHub, с графиками.

    python -m pm.report_metrics flow --snapshot pm/data/github/OWNER_REPO \
        --sprint "Спринт 1:2026-12-08:2026-12-14" --sprint "Спринт 2:2026-12-15:2026-12-21" --out docs/09-sprints
    python -m pm.report_metrics dora --snapshot pm/data/github/OWNER_REPO --since 2026-11-01 --out docs/10-cicd-dora
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from pm import metrics
from pm.export_github import load

COLORS = {"To Do": "#cbd5e1", "In Progress": "#3b82f6", "Review": "#f59e0b", "Done": "#16a34a"}


def day_start(s: str) -> dt.datetime:
    return dt.datetime.combine(dt.date.fromisoformat(s), dt.time(), tzinfo=dt.UTC)


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def flow_report(snapshot_dir: str, sprints: list[str], out: Path) -> str:
    snap = load(snapshot_dir)
    items = metrics.build_items(snap)
    parsed = []
    for s in sprints:
        name, a, b = s.split(":")
        parsed.append((name, day_start(a), day_start(b) + dt.timedelta(days=1)))
    rows = [
        (name, metrics.flow_summary(items, a, b), metrics.time_in_state([i for i in items if i.created < b], b)) for name, a, b in parsed
    ]

    first, last = parsed[0][1].date(), (parsed[-1][2] - dt.timedelta(days=1)).date()
    cfd = metrics.cfd(items, first, last)
    plt = _plt()
    fig, ax = plt.subplots(figsize=(10, 4.5))
    days = [r["day"][5:] for r in cfd]
    bottom = [0] * len(cfd)
    for state in reversed(metrics.STATES):  # Done снизу
        vals = [r[state] for r in cfd]
        ax.fill_between(
            range(len(cfd)), bottom, [b + v for b, v in zip(bottom, vals, strict=True)], color=COLORS[state], label=state, step="post"
        )
        bottom = [b + v for b, v in zip(bottom, vals, strict=True)]
    for _name, a, _b in parsed[1:]:
        ax.axvline((a.date() - first).days, color="black", ls="--", lw=1)
    ax.set_xticks(range(len(cfd)), days, rotation=45, fontsize=8)
    ax.set_ylabel("элементов")
    ax.set_title("Накопительная диаграмма потока (CFD)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "cfd.png", dpi=130)
    plt.close(fig)

    md = [
        "# Метрики потока по спринтам",
        "",
        f"Источник: снимок GitHub `{snapshot_dir}` (выгружен `pm/export_github.py`). Пересчитать: `python -m pm.report_metrics flow ...`.",
        "",
        "| Спринт | Throughput | Cycle time, ср. (дн.) | Cycle time P85 (дн.) | Lead time, ср. (дн.) | WIP на конец | Где копится работа (дн. в состоянии) |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, s, tis in rows:
        bottleneck = max(tis, key=tis.get) if any(tis.values()) else "—"
        md.append(
            f"| {name} | {s['throughput']} | {s['cycle_mean_days'] or '—'} | {s['cycle_p85_days'] or '—'} | {s['lead_mean_days'] or '—'} "
            f"| {s['wip_at_end']} | {bottleneck}: {tis.get(bottleneck, '—')} |"
        )
    md += [
        "",
        "![CFD](cfd.png)",
        "",
        "Закрытые задачи по спринтам: " + "; ".join(f"{n}: {', '.join(f'#{x}' for x in s['done_numbers']) or '—'}" for n, s, _ in rows),
    ]
    text = "\n".join(md) + "\n"
    (out / "flow-metrics.md").write_text(text, encoding="utf-8")
    (out / "flow-metrics.json").write_text(
        json.dumps([{"sprint": n, **s, "time_in_state": t} for n, s, t in rows], ensure_ascii=False, indent=1)
    )
    return text


def dora_report(snapshot_dir: str, since: str, out: Path) -> str:
    snap = load(snapshot_dir)
    start, end = day_start(since), dt.datetime.now(dt.UTC)
    r = metrics.dora(snap, start, end)
    deps = [d for d in metrics.deployments(snap) if start <= d.at < end]

    plt = _plt()
    fig, ax = plt.subplots(figsize=(10, 3.8))
    weeks: dict[dt.date, list[int]] = {}
    for d in deps:
        weeks.setdefault(metrics.week_start(d.at), [0, 0])[0 if d.ok else 1] += 1
    xs = sorted(weeks)
    ax.bar([x.isoformat() for x in xs], [weeks[x][0] for x in xs], color="#16a34a", label="успешные")
    ax.bar([x.isoformat() for x in xs], [weeks[x][1] for x in xs], bottom=[weeks[x][0] for x in xs], color="#dc2626", label="неудачные")
    ax.set_title("Деплои по неделям")
    ax.legend()
    plt.setp(ax.get_xticklabels(), rotation=45, fontsize=8)
    fig.tight_layout()
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "dora-deploys.png", dpi=130)
    plt.close(fig)

    def fmt(v, unit=""):
        return "нет данных" if v is None else f"{v}{unit}"

    cfr = None if r["change_failure_rate"] is None else f"{r['change_failure_rate'] * 100:.0f} %"
    md = [
        "# DORA: четыре ключевые метрики поставки",
        "",
        f"Период: с {since} по {end:%Y-%m-%d} ({r['period_days']} дн.). Данные: GitHub Deployments и запуски `cd.yml`, коммиты main, issues с меткой `incident`.",
        "",
        "| Метрика | Значение | Уровень (ориентир DORA 2024) |",
        "|---|---|---|",
        f"| Частота деплоев | {r['deploys_per_week']} в неделю ({r['deploys_ok']} успешных из {r['deploys_total']}) | {r['levels']['deploys_per_week']} |",
        f"| Lead time for changes (медиана, коммит → деплой) | {fmt(r['lead_time_hours_median'], ' ч')} по {r['lead_time_samples']} коммитам | {r['levels']['lead_time_hours']} |",
        f"| Change failure rate | {cfr or 'нет данных'} | {r['levels']['change_failure_rate']} |",
        f"| Время восстановления (медиана) | {fmt(r['restore_hours_median'], ' ч')} | {r['levels']['restore_hours']} |",
        "",
        "![деплои](dora-deploys.png)",
        "",
        "Пороги уровней — ориентиры отчёта DORA 2024 по вторичным источникам; сверить на https://dora.dev/research/.",
        "Неудачное изменение = неуспешный деплой или инцидент в течение 48 ч после деплоя.",
    ]
    text = "\n".join(md) + "\n"
    (out / "dora.md").write_text(text, encoding="utf-8")
    (out / "dora.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return text


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("flow")
    f.add_argument("--snapshot", required=True)
    f.add_argument("--sprint", action="append", required=True, help="«Имя:YYYY-MM-DD:YYYY-MM-DD»")
    f.add_argument("--out", default="docs/09-sprints")
    d = sub.add_parser("dora")
    d.add_argument("--snapshot", required=True)
    d.add_argument("--since", required=True)
    d.add_argument("--out", default="docs/10-cicd-dora")
    a = ap.parse_args()
    if a.cmd == "flow":
        print(flow_report(a.snapshot, a.sprint, Path(a.out)))
    else:
        print(dora_report(a.snapshot, a.since, Path(a.out)))
