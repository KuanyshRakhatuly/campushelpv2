"""Перенос бэклога из docs/04-backlog/backlog.csv в GitHub Issues (ЛЗ 4: «бэклог в трекере»).

    GITHUB_TOKEN=... python pm/backlog_to_issues.py OWNER/REPO --dry-run   # сначала посмотреть
    GITHUB_TOKEN=... python pm/backlog_to_issues.py OWNER/REPO --only-status "To Do"

Создаёт issue на каждую историю: метки эпика, релиза, MoSCoW и «sp: N», текст — критерии приёмки.
Повторный запуск пропускает истории, issue для которых уже есть (поиск по префиксу «CH-NN»).
Вехи (R2, R3) создай заранее в Issues → Milestones и укажи --milestone-map "R2=1,R3=2".
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from pm import gh

BACKLOG = Path(__file__).resolve().parents[1] / "docs" / "04-backlog" / "backlog.csv"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo")
    ap.add_argument("--csv", default=str(BACKLOG))
    ap.add_argument("--only-status", default=None, help="например «To Do»")
    ap.add_argument("--milestone-map", default="", help="R2=1,R3=2 — номера вех GitHub")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    milestones = dict(pair.split("=") for pair in a.milestone_map.split(",") if pair)
    existing = set()
    if not a.dry_run:
        existing = {i["title"].split(" ")[0] for i in gh.get_all(f"/repos/{a.repo}/issues", {"state": "all"})}
    with open(a.csv, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if a.only_status and row["status"] != a.only_status:
                continue
            if row["id"] in existing:
                print(f"пропуск {row['id']} — уже есть")
                continue
            body = {
                "title": f"{row['id']} {row['story']}",
                "body": f"**Критерии приёмки:** {row['acceptance']}\n\nЭпик: {row['epic']} · Релиз: {row['release']} · MoSCoW: {row['moscow']} · SP: {row['story_points']}",
                "labels": [f"epic: {row['epic']}", f"release: {row['release']}", f"moscow: {row['moscow']}", f"sp: {row['story_points']}"],
            }
            if row["release"] in milestones:
                body["milestone"] = int(milestones[row["release"]])
            if a.dry_run:
                print(f"[dry-run] {body['title']} {body['labels']}")
            else:
                issue = gh.post(f"/repos/{a.repo}/issues", body)
                print(f"создан #{issue['number']} {row['id']}")


if __name__ == "__main__":
    main()
