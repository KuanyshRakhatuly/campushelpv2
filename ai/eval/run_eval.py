"""Замер качества классификатора обращений на eval-наборе (ЛЗ 12).

Тот же код, что работает в приложении (helpdesk/classifier.py), без Django и без БД.

    # базовое решение без ИИ (ключевые слова)
    python ai/eval/run_eval.py --provider baseline

    # локальная модель через Ollama (бесплатно): ollama pull qwen2.5:7b
    python ai/eval/run_eval.py --provider openai_compatible --base-url http://localhost:11434/v1 --model qwen2.5:7b

    # бесплатный тариф API, например Groq (ключ — в переменной окружения, не в командной строке)
    GROQ_API_KEY=... python ai/eval/run_eval.py --provider openai_compatible \
        --base-url https://api.groq.com/openai/v1 --model llama-3.1-8b-instant --api-key-env GROQ_API_KEY --sleep 2.5

Результаты: ai/eval/results/<дата>-<провайдер>-<модель>.json и .md.
Персональные данные вычищаются redact() до отправки модели (см. helpdesk/classifier.py).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.seed_data import CATEGORIES, DEPARTMENTS  # noqa: E402 — после sys.path
from helpdesk.classifier import CategorySpec, classify_text  # noqa: E402

FALLBACK = "general-question"  # так делает приложение, если категория не определена
HERE = Path(__file__).resolve().parent


def load_specs() -> tuple[list[CategorySpec], dict[str, str]]:
    dept_names = {d[0]: d[1] for d in DEPARTMENTS}
    specs, dept_of = [], {}
    for dept, code, name, _kk, _en, _sla, _first, keywords in CATEGORIES:
        specs.append(CategorySpec(code, name, dept_names[dept], tuple(k.strip() for k in keywords.split(",") if k.strip())))
        dept_of[code] = dept
    return specs, dept_of


def load_dataset(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def f1_scores(pairs: list[tuple[str, str]], labels: list[str]) -> dict[str, dict]:
    out = {}
    for label in labels:
        tp = sum(1 for y, p in pairs if y == label and p == label)
        fp = sum(1 for y, p in pairs if y != label and p == label)
        fn = sum(1 for y, p in pairs if y == label and p != label)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[label] = {"precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3), "support": tp + fn}
    return out


def pct(x: float) -> str:
    return f"{x * 100:.1f} %"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=str(HERE / "dataset.jsonl"))
    ap.add_argument("--provider", choices=["baseline", "openai_compatible"], default="baseline")
    ap.add_argument("--base-url", default="http://localhost:11434/v1")
    ap.add_argument("--model", default="qwen2.5:7b")
    ap.add_argument("--api-key-env", default="", help="имя переменной окружения с ключом API")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--threshold", type=float, default=0.6, help="ниже — студент выбирает категорию сам (human-in-the-loop)")
    ap.add_argument("--sleep", type=float, default=0.0, help="пауза между запросами (лимиты бесплатных API)")
    ap.add_argument("--out-dir", default=str(HERE / "results"))
    args = ap.parse_args()

    specs, dept_of = load_specs()
    labels = [s.code for s in specs]
    rows = load_dataset(Path(args.dataset))
    unknown = {r["expected"] for r in rows} - set(labels)
    if unknown:
        sys.exit(f"В eval-наборе неизвестные категории: {unknown}")

    llm_kwargs = {}
    if args.provider == "openai_compatible":
        llm_kwargs = {
            "base_url": args.base_url,
            "model": args.model,
            "api_key": os.environ.get(args.api_key_env, "") if args.api_key_env else "",
            "timeout": args.timeout,
        }

    results = []
    for row in rows:
        pred = classify_text(row["text"], specs, provider=args.provider, **llm_kwargs)
        effective = pred.code or FALLBACK
        results.append(
            {
                **row,
                "predicted": pred.code,
                "effective": effective,
                "confidence": pred.confidence,
                "source": pred.source,
                "latency_ms": pred.latency_ms,
                "correct": effective == row["expected"],
                "dept_correct": dept_of[effective] == dept_of[row["expected"]],
            }
        )
        if args.sleep:
            time.sleep(args.sleep)

    n = len(results)
    covered = [r for r in results if r["predicted"]]
    auto = [r for r in results if r["predicted"] and r["confidence"] >= args.threshold]
    per_class = f1_scores([(r["expected"], r["effective"]) for r in results], labels)
    latencies = [r["latency_ms"] for r in results]
    fallbacks = sum(1 for r in results if r["source"] == "llm_fallback")

    def acc(group):
        return sum(r["correct"] for r in group) / len(group) if group else 0.0

    by_lang = {lang: {"n": len(g), "accuracy": round(acc(g), 3)} for lang, g in _group(results, lambda r: [r["lang"]]).items()}
    by_tag = {tag: {"n": len(g), "accuracy": round(acc(g), 3)} for tag, g in _group(results, lambda r: r["tags"] or ["plain"]).items()}

    summary = {
        "run_at": dt.datetime.now().isoformat(timespec="seconds"),
        "provider": args.provider,
        "model": args.model if args.provider != "baseline" else "keywords",
        "dataset": Path(args.dataset).name,
        "n": n,
        "label_status": dict(Counter(r.get("label_status", "?") for r in rows)),
        "accuracy": round(acc(results), 3),
        "macro_f1": round(statistics.mean(v["f1"] for v in per_class.values() if v["support"]), 3),
        "department_accuracy": round(sum(r["dept_correct"] for r in results) / n, 3),
        "coverage": round(len(covered) / n, 3),
        "accuracy_when_predicted": round(acc(covered), 3),
        "threshold": args.threshold,
        "auto_route_rate": round(len(auto) / n, 3),
        "auto_route_accuracy": round(acc(auto), 3),
        "latency_ms_p50": statistics.median(latencies),
        "latency_ms_p95": sorted(latencies)[max(0, int(round(0.95 * n)) - 1)],
        "llm_fallbacks": fallbacks,
        "by_lang": by_lang,
        "by_tag": by_tag,
        "per_class": per_class,
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9.]+", "-", f"{dt.date.today()}-{args.provider}-{summary['model']}".lower()).strip("-")
    (out_dir / f"{slug}.json").write_text(
        json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / f"{slug}.md").write_text(render_md(summary, results), encoding="utf-8")

    print(f"{summary['provider']} / {summary['model']}: n={n}")
    for key in ("accuracy", "macro_f1", "department_accuracy", "coverage", "auto_route_rate", "auto_route_accuracy"):
        print(f"  {key:22s} {pct(summary[key])}")
    print(f"  latency p50/p95        {summary['latency_ms_p50']} / {summary['latency_ms_p95']} ms;  LLM fallbacks: {fallbacks}")
    print(f"→ {out_dir / slug}.md")
    if fallbacks:
        print("ВНИМАНИЕ: часть запросов ушла в fallback (модель недоступна/ответ не разобран) — это не замер LLM.")


def _group(rows, keys):
    out = defaultdict(list)
    for r in rows:
        for k in keys(r):
            out[k].append(r)
    return dict(sorted(out.items()))


def render_md(s: dict, results: list[dict]) -> str:
    lines = [
        f"# Eval: {s['provider']} / {s['model']}",
        "",
        f"Дата прогона: {s['run_at']} · набор: `{s['dataset']}` · примеров: {s['n']} · статус разметки: {s['label_status']}",
        "",
        "| Метрика | Значение |",
        "|---|---|",
        f"| Accuracy (категория, с fallback на «Общий вопрос») | {pct(s['accuracy'])} |",
        f"| Macro-F1 по категориям | {pct(s['macro_f1'])} |",
        f"| Верное подразделение (бизнес-метрика маршрутизации) | {pct(s['department_accuracy'])} |",
        f"| Покрытие (модель дала ответ) | {pct(s['coverage'])} |",
        f"| Accuracy, когда ответ есть | {pct(s['accuracy_when_predicted'])} |",
        f"| Автомаршрутизация при уверенности ≥ {s['threshold']} | {pct(s['auto_route_rate'])} обращений, точность {pct(s['auto_route_accuracy'])} |",
        f"| Задержка p50 / p95 | {s['latency_ms_p50']} / {s['latency_ms_p95']} мс |",
        f"| Падений в fallback | {s['llm_fallbacks']} |",
        "",
        "## По языкам",
        "",
        "| Язык | n | Accuracy |",
        "|---|---|---|",
        *[f"| {k} | {v['n']} | {pct(v['accuracy'])} |" for k, v in s["by_lang"].items()],
        "",
        "## По типам примеров",
        "",
        "| Тег | n | Accuracy |",
        "|---|---|---|",
        *[f"| {k} | {v['n']} | {pct(v['accuracy'])} |" for k, v in s["by_tag"].items()],
        "",
        "## Ошибки",
        "",
        "| ID | Яз. | Текст | Эталон | Предсказание | Уверенность |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        if not r["correct"]:
            text = r["text"].replace("|", "/")
            lines.append(
                f"| {r['id']} | {r['lang']} | {text[:90]} | {r['expected']} | {r['predicted'] or '— (нет ответа)'} | {r['confidence']} |"
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
