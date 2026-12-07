"""WSJF-приоритизация портфеля (ЛЗ 14). Weighted Shortest Job First (SAFe):

    Cost of Delay = ценность для бизнеса + срочность + снижение риска / новые возможности
    WSJF = Cost of Delay / размер работы
Оценки — относительные, по шкале Фибоначчи (1, 2, 3, 5, 8, 13, 20), каждая колонка оценивается отдельно.

    python -m pm.wsjf docs/14-portfolio/portfolio.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def rank(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        cod = int(r["business_value"]) + int(r["time_criticality"]) + int(r["risk_reduction"])
        out.append({**r, "cost_of_delay": cod, "wsjf": round(cod / int(r["job_size"]), 2)})
    out.sort(key=lambda r: (-r["wsjf"], int(r["job_size"])))  # при равенстве — меньшая работа раньше
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def to_markdown(ranked: list[dict]) -> str:
    head = "| # | Инициатива | BV | TC | RR/OE | CoD | Размер | **WSJF** |\n|---|---|---|---|---|---|---|---|\n"
    body = "".join(
        f"| {r['rank']} | {r['id']} · {r['name']} | {r['business_value']} | {r['time_criticality']} | {r['risk_reduction']} "
        f"| {r['cost_of_delay']} | {r['job_size']} | **{r['wsjf']}** |\n"
        for r in ranked
    )
    return head + body


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--out", default=None, help="куда записать ранжированный CSV")
    a = ap.parse_args()
    with open(a.csv, encoding="utf-8") as f:
        ranked = rank(list(csv.DictReader(f)))
    print(to_markdown(ranked))
    out = Path(a.out or Path(a.csv).with_name("portfolio-ranked.csv"))
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ranked[0].keys()))
        w.writeheader()
        w.writerows(ranked)
    print(f"→ {out}")
