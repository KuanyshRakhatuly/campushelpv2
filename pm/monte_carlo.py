"""Вероятностный прогноз «когда будет готово» методом Монте-Карло (ЛЗ 6).

Идея: будущие недели похожи на прошлые. В каждом из 10 000 прогонов выбираем случайные
недели из истории (с возвращением) и считаем, за сколько недель закроем N элементов бэклога.
Получаем распределение сроков вместо одной даты.

    python -m pm.monte_carlo --throughput pm/data/throughput_djangoproject.csv --items 17 --start 2026-12-14
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PERCENTILES = (50, 70, 85, 95)


@dataclass
class Forecast:
    items: int
    runs: int
    weeks: np.ndarray  # число недель в каждом прогоне
    start: dt.date

    def percentile_weeks(self, p: int) -> int:
        return int(np.percentile(self.weeks, p, method="higher"))

    def date_for(self, p: int) -> dt.date:
        # Неделя k заканчивается в воскресенье k-й недели от старта.
        return self.start + dt.timedelta(weeks=self.percentile_weeks(p)) - dt.timedelta(days=1)

    def probability_by(self, weeks: float) -> float:
        return float((self.weeks <= weeks).mean())


def load_throughput(path: str | Path, last_weeks: int | None = None) -> np.ndarray:
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(line for line in f if not line.startswith("#"))]
    values = np.array([int(r["throughput"]) for r in rows])
    return values[-last_weeks:] if last_weeks else values


def simulate(history: np.ndarray, items: int, runs: int = 10_000, seed: int = 42, max_weeks: int = 520) -> np.ndarray:
    if history.sum() == 0:
        raise ValueError("В истории нет ни одного завершённого элемента — прогноз невозможен")
    rng = np.random.default_rng(seed)
    # Матрица случайных недель: runs × max_weeks; накопленная сумма → первая неделя, где ≥ items.
    samples = rng.choice(history, size=(runs, max_weeks), replace=True)
    done = samples.cumsum(axis=1) >= items
    if not done[:, -1].all():
        raise ValueError(f"Часть прогонов не завершилась за {max_weeks} недель — увеличь max_weeks")
    return done.argmax(axis=1) + 1


def forecast(history: np.ndarray, items: int, start: dt.date, runs: int = 10_000, seed: int = 42) -> Forecast:
    return Forecast(items=items, runs=runs, weeks=simulate(history, items, runs, seed), start=start)


def plot(fc: Forecast, history: np.ndarray, out_png: str | Path, title: str = "") -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))
    ax0, ax1, ax2 = axes

    ax0.bar(range(len(history)), history, color="#64748b")
    ax0.axhline(history.mean(), color="#0f766e", ls="--", label=f"среднее {history.mean():.1f}")
    ax0.set_title("История: элементов в неделю")
    ax0.set_xlabel("неделя")
    ax0.legend()

    bins = np.arange(fc.weeks.min(), fc.weeks.max() + 2) - 0.5
    ax1.hist(fc.weeks, bins=bins, color="#1d4ed8", alpha=0.85)
    ax1.set_title(f"Распределение срока, {fc.runs:,} прогонов".replace(",", " "))
    ax1.set_xlabel("недель до завершения")
    ax1.set_ylabel("прогонов")

    xs = np.sort(fc.weeks)
    ys = np.arange(1, len(xs) + 1) / len(xs)
    ax2.plot(xs, ys * 100, color="#1d4ed8")
    for p, color in zip(PERCENTILES, ("#16a34a", "#ca8a04", "#ea580c", "#dc2626"), strict=True):
        w = fc.percentile_weeks(p)
        ax2.axvline(w, color=color, ls=":", lw=1.2)
        ax2.text(w + 0.1, p - 6, f"P{p}: {w} нед.\n{fc.date_for(p):%d.%m.%Y}", fontsize=8, color=color)
    ax2.set_title("Кумулятивная вероятность")
    ax2.set_xlabel("недель")
    ax2.set_ylabel("вероятность завершения, %")
    ax2.set_ylim(0, 102)
    fig.suptitle(title or f"Прогноз для {fc.items} элементов")
    fig.tight_layout()
    fig.savefig(out_png, dpi=130)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--throughput", required=True)
    ap.add_argument("--items", type=int, required=True)
    ap.add_argument("--start", default=dt.date.today().isoformat())
    ap.add_argument("--runs", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--last-weeks", type=int, default=None, help="брать только последние K недель истории")
    ap.add_argument("--png", default=None)
    args = ap.parse_args()

    history = load_throughput(args.throughput, args.last_weeks)
    fc = forecast(history, args.items, dt.date.fromisoformat(args.start), args.runs, args.seed)
    print(
        f"История: {len(history)} нед., среднее {history.mean():.2f}, медиана {np.median(history):.0f}, нулевых недель {(history == 0).sum()}"
    )
    print(f"N = {args.items}, прогонов {args.runs}, старт {args.start}")
    for p in PERCENTILES:
        print(f"  P{p}: ≤ {fc.percentile_weeks(p)} нед. → к {fc.date_for(p):%d.%m.%Y}")
    naive = args.items / history.mean()
    print(
        f"«Детерминированно» N/среднее = {naive:.1f} нед.; вероятность уложиться в {np.ceil(naive):.0f} нед. = {fc.probability_by(np.ceil(naive)):.0%}"
    )
    if args.png:
        plot(fc, history, args.png)
        print(f"→ {args.png}")


if __name__ == "__main__":
    main()
