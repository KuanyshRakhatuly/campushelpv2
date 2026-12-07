"""Недельный throughput из истории git (для ЛЗ 6 и сверки с ЛЗ 9).

Единица работы — коммит в основной ветке, кроме автоматических обновлений зависимостей
(Dependabot, pre-commit-ci, «Bump ...») и merge-коммитов. В репозиториях со squash-merge
один такой коммит = один влитый PR = один завершённый элемент работы.

    git clone --bare --filter=blob:none https://github.com/django/djangoproject.com.git /tmp/dp.git
    python -m pm.throughput_from_git /tmp/dp.git --since 2025-12-01 --until 2026-11-30 \
        --out pm/data/throughput_djangoproject.csv
    # для своего репозитория после спринтов:
    python -m pm.throughput_from_git . --since 2026-11-01 --out pm/data/throughput_campushelp.csv
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import subprocess
from collections import Counter
from pathlib import Path

DEFAULT_EXCLUDE = r"^(Bump |\[pre-commit\.ci\]|pre-commit autoupdate|Merge (branch|pull request))"
BOT_AUTHORS = re.compile(r"(dependabot|pre-commit-ci|renovate|github-actions)\[?bot\]?", re.I)


def read_commits(repo: str, since: str, until: str | None) -> list[tuple[dt.date, str, str]]:
    cmd = ["git", "-C", repo, "log", "--first-parent", f"--since={since}", "--format=%cs%x1f%an%x1f%s"]
    if until:
        cmd.append(f"--until={until}")
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout  # noqa: S603 — аргументы не от пользователя веб-интерфейса
    rows = []
    for line in out.splitlines():
        day, author, subject = line.split("\x1f", 2)
        rows.append((dt.date.fromisoformat(day), author, subject))
    return rows


def weekly(rows, since: dt.date, until: dt.date, exclude: re.Pattern) -> list[tuple[dt.date, int]]:
    counts = Counter()
    for day, author, subject in rows:
        if exclude.search(subject) or BOT_AUTHORS.search(author):
            continue
        counts[day - dt.timedelta(days=day.weekday())] += 1
    start = since - dt.timedelta(days=since.weekday())
    weeks, week = [], start
    while week <= until:
        weeks.append((week, counts.get(week, 0)))  # недели без работы — честные нули
        week += dt.timedelta(days=7)
    return weeks


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--since", required=True)
    ap.add_argument("--until", default=None)
    ap.add_argument("--exclude", default=DEFAULT_EXCLUDE)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    until = dt.date.fromisoformat(args.until) if args.until else dt.date.today()
    rows = read_commits(args.repo, args.since, args.until)
    weeks = weekly(rows, dt.date.fromisoformat(args.since), until, re.compile(args.exclude))
    head = subprocess.run(["git", "-C", args.repo, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        f.write(f"# source={args.repo} head={head} since={args.since} until={until} exclude={args.exclude!r}\n")
        w = csv.writer(f)
        w.writerow(["week_start", "throughput"])
        w.writerows((d.isoformat(), n) for d, n in weeks)
    total = sum(n for _, n in weeks)
    print(f"{len(weeks)} недель, {total} элементов, среднее {total / len(weeks):.2f}/нед → {args.out}")


if __name__ == "__main__":
    main()
