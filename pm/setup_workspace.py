"""Настройка рабочего пространства GitHub (ЛЗ 2): метки статусов, типов, эпиков и релизов, вехи R2/R3.

    GITHUB_TOKEN=... python -m pm.setup_workspace OWNER/REPO
Повторный запуск безопасен: существующие метки и вехи пропускаются.
"""

from __future__ import annotations

import csv
import sys
import urllib.error
from pathlib import Path

from pm import gh

LABELS = {
    "status: in progress": ("1d76db", "В работе (WIP ≤ 2)"),
    "status: review": ("fbca04", "Проверка / ревью (WIP ≤ 2)"),
    "blocked": ("b60205", "Заблокировано внешней зависимостью"),
    "incident": ("d93f0b", "Сбой стенда — для DORA"),
    "type: story": ("0e8a16", "История пользователя"),
    "type: bug": ("e11d21", "Дефект"),
    "status-report": ("0e8a16", "Еженедельный статус-отчёт (бот)"),
    "change-request": ("5319e7", "Запрос на изменение объёма/срока/бюджета (docs/14-portfolio/change-management.md)"),
}
# Сроки — из docs/05-wbs-release/milestones.csv: R2 = обещание заказчику по M3 (осторожная оценка по ёмкости),
# R3 — ориентир после решения go/no-go (M4), пересчитывается по фактическому throughput.
MILESTONES = [
    ("R2", "Безопасность, соответствие 94-V, интеграции — пилот (M3)", "2027-02-14T23:59:59Z"),
    ("R3", "Удобство и масштабирование — после go/no-go (M4)", "2027-06-30T23:59:59Z"),
]


def main(repo: str) -> None:
    backlog = Path(__file__).resolve().parents[1] / "docs" / "04-backlog" / "backlog.csv"
    with backlog.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    labels = dict(LABELS)
    for r in rows:
        labels.setdefault(f"epic: {r['epic']}", ("c5def5", "Эпик"))
        labels.setdefault(f"release: {r['release']}", ("bfdadc", "Релиз"))
        labels.setdefault(f"moscow: {r['moscow']}", ("d4c5f9", "Приоритет MoSCoW"))
        labels.setdefault(f"sp: {r['story_points']}", ("ededed", "Story points"))
    existing = {lbl["name"] for lbl in gh.get_all(f"/repos/{repo}/labels")}
    for name, (color, desc) in labels.items():
        if name not in existing:
            gh.post(f"/repos/{repo}/labels", {"name": name, "color": color, "description": desc})
            print("метка:", name)
    have = {m["title"] for m in gh.get_all(f"/repos/{repo}/milestones", {"state": "all"})}
    for title, desc, due in MILESTONES:
        if title not in have:
            try:
                m = gh.post(f"/repos/{repo}/milestones", {"title": title, "description": desc, "due_on": due})
                print(f"веха {title}: №{m['number']}")
            except urllib.error.HTTPError as exc:
                print(f"веха {title}: ошибка {exc.code}")


if __name__ == "__main__":
    main(sys.argv[1])
