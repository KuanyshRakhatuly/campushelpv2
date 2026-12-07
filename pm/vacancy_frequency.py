"""ЛЗ 1: частотная таблица требований по 10 вакансиям PM / Delivery / PO / BA-PM.

1. Сохрани текст каждой вакансии в docs/01-market-and-case/vacancies/NN-компания.txt
   (первая строка — ссылка на вакансию и дата).
2. python -m pm.vacancy_frequency → docs/01-market-and-case/frequency.md

Список навыков — SKILLS ниже; дополни своими, если в вакансиях встречается что-то ещё.
"""

from __future__ import annotations

import re
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "docs" / "01-market-and-case"
SKILLS = {
    "Agile/Scrum": r"scrum|agile|аджайл",
    "Kanban": r"kanban|канбан",
    "Waterfall/PMBOK/PM²": r"waterfall|водопад|pmbok|pmp|prince2|pm²|pm2",
    "Jira/YouTrack/трекер": r"jira|youtrack|confluence|трекер",
    "Бюджет/финансы": r"бюджет|budget|p&l|финанс",
    "Риски": r"риск|risk",
    "Стейкхолдеры/заказчик": r"стейкхолдер|stakeholder|заказчик|client",
    "Требования/BA": r"требован|requirement|user stor|bpmn|uml",
    "SQL/данные": r"\bsql\b|данн[ыо]|аналитик",
    "CI/CD/DevOps": r"ci/cd|devops|деплой|релиз",
    "Английский": r"английск|english|upper|intermediate|b2|c1",
    "Казахский": r"казахск|қазақ",
    "Команда/лидерство": r"команд|team|лидер|lead",
    "Метрики/KPI/OKR": r"метрик|kpi|okr",
    "ИИ/LLM": r"\bии\b|\bai\b|llm|machine learning|нейросет",
    "Отчётность": r"отчёт|отчет|report",
    "Документация/ТЗ": r"\bтз\b|документац|specification",
    "Госзакупки/тендеры": r"закуп|тендер|госзаказ",
}


def main() -> None:
    files = sorted((DIR / "vacancies").glob("*.txt"))
    if not files:
        raise SystemExit("Нет файлов в docs/01-market-and-case/vacancies/ — сначала собери вакансии")
    texts = {f.stem: f.read_text(encoding="utf-8").lower() for f in files}
    rows = []
    for skill, pattern in SKILLS.items():
        hits = [name for name, t in texts.items() if re.search(pattern, t)]
        rows.append((skill, len(hits) / len(texts), hits))
    rows.sort(key=lambda r: -r[1])
    band = lambda share: "≥ 50 %" if share >= 0.5 else ("20–50 %" if share >= 0.2 else "< 20 %")  # noqa: E731
    lines = [
        f"# Частота требований в {len(texts)} вакансиях",
        "",
        "| Навык | Доля вакансий | Группа | Где встречается |",
        "|---|---|---|---|",
    ]
    lines += [f"| {s} | {share:.0%} | {band(share)} | {', '.join(h)} |" for s, share, h in rows]
    lines += ["", "Источники — первая строка каждого файла в `vacancies/`."]
    (DIR / "frequency.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
