"""ИИ-ассистент PM: еженедельный статус-отчёт из данных GitHub (ЛЗ 13).

Конвейер: снимок GitHub → ФАКТЫ (считаются кодом, без ИИ) → черновик резюме от LLM →
АВТОМАТИЧЕСКАЯ проверка: каждое число и номер задачи в тексте модели должны быть в фактах →
отчёт + строка в журнале проверки. Без LLM отчёт строится только из фактов.

    python -m pm.status_bot --snapshot pm/data/github/OWNER_REPO --days 7
    python -m pm.status_bot --snapshot ... --llm-base-url http://localhost:11434/v1 --llm-model qwen2.5:7b
    GITHUB_TOKEN=... python -m pm.status_bot ... --post-issue OWNER/REPO   # опубликовать как issue

Что НЕЛЬЗЯ передавать модели — см. docs/13-ai-assistant/README.md (раздел «Данные»). Сюда попадают
только номера и заголовки задач, статусы CI и счётчики; содержимое обращений студентов — никогда.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import time
import urllib.request
from pathlib import Path

from pm import metrics
from pm.export_github import load

ROOT = Path(__file__).resolve().parents[1]
PROMPT = (Path(__file__).parent / "prompts" / "status_report.md").read_text(encoding="utf-8")
JOURNAL = ROOT / "docs" / "13-ai-assistant" / "verification-log.csv"
NUM_RE = re.compile(r"(?<![\w#])\d+(?:[.,]\d+)?")
ISSUE_RE = re.compile(r"#(\d+)")


def build_facts(snap: dict, start: dt.datetime, end: dt.datetime, stale_days: int = 5) -> dict:
    items = metrics.build_items(snap)
    flow = metrics.flow_summary(items, start, end)
    by_num = {i.number: i for i in items}
    in_window = lambda value: value and start <= metrics.ts(value) < end  # noqa: E731
    ci = [r for r in snap.get("ci_runs", []) if in_window(r.get("created_at")) and r.get("conclusion")]
    ci_ok = sum(1 for r in ci if r["conclusion"] == "success")
    pulls = [p for p in snap.get("pulls", []) if in_window(p.get("merged_at"))]
    dora = metrics.dora(snap, start, end)
    milestones = {}
    for issue in snap.get("issues", []):
        m = issue.get("milestone")
        if m:
            milestones[m["title"]] = {"open": m["open_issues"], "closed": m["closed_issues"], "due": (m.get("due_on") or "")[:10] or None}
    return {
        "period": f"{start:%d.%m.%Y}–{(end - dt.timedelta(seconds=1)):%d.%m.%Y}",
        "closed_count": flow["throughput"],
        "closed": [{"number": n, "title": by_num[n].title} for n in flow["done_numbers"]],
        "opened_count": sum(1 for i in items if start <= i.created < end),
        "wip_count": flow["wip_at_end"],
        "cycle_time_p85_days": flow["cycle_p85_days"],
        "blocked": [{"number": i.number, "title": i.title} for i in items if i.blocked],
        "stale_in_progress": [
            {"number": n, "title": title, "days": round(days, 1)} for n, title, days in metrics.aging_wip(items, end) if days >= stale_days
        ],
        "prs_merged": len(pulls),
        "ci_runs": len(ci),
        "ci_success_percent": round(100 * ci_ok / len(ci)) if ci else None,
        "deploys_ok": dora["deploys_ok"],
        "deploys_failed": dora["deploys_total"] - dora["deploys_ok"],
        "incidents": dora["incidents"],
        "milestones": milestones,
    }


def allowed_numbers(facts) -> set[str]:
    out: set[str] = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, bool) or v is None:
            return
        elif isinstance(v, int | float):
            for form in {v, round(v), round(v, 1), round(v * 100), round(v * 100, 1)} if 0 < v <= 1 else {v, round(v), round(v, 1)}:
                out.add(str(form).rstrip("0").rstrip(".") if "." in str(form) else str(form))
        else:
            out.update(m.lstrip("0") or "0" for m in NUM_RE.findall(str(v)))

    walk(facts)
    return out


def unverified_numbers(text: str, facts) -> list[str]:
    """Числа из текста модели, которых нет в фактах (галлюцинации и самовольные вычисления)."""
    allowed = allowed_numbers(facts)
    bad = []
    for raw in NUM_RE.findall(text):
        norm = raw.replace(",", ".")
        norm = norm.rstrip("0").rstrip(".") if "." in norm else norm.lstrip("0") or "0"
        if norm not in allowed:
            bad.append(raw)
    return bad


def unverified_issue_refs(text: str, snap: dict) -> list[str]:
    known = {str(i["number"]) for i in snap.get("issues", [])} | {str(p["number"]) for p in snap.get("pulls", [])}
    return [f"#{n}" for n in ISSUE_RE.findall(text) if n not in known]


def ask_llm(facts: dict, base_url: str, model: str, api_key: str = "", timeout: float = 120) -> tuple[str, float]:
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("LLM base URL must be http(s)")
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [{"role": "user", "content": PROMPT.replace("{facts_json}", json.dumps(facts, ensure_ascii=False, indent=1))}],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    started = time.perf_counter()
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(payload).encode(), headers=headers)  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 — схема проверена выше
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"].strip(), time.perf_counter() - started


def render(facts: dict, summary: str | None, model: str | None, bad_numbers: list[str], bad_refs: list[str]) -> str:
    def lst(items, fmt):
        return "\n".join(fmt(x) for x in items) or "—"

    lines = [f"# Статус-отчёт CampusHelp · {facts['period']}", ""]
    if summary:
        lines += [f"> Резюме сгенерировано моделью `{model}` по фактам ниже и **проверено автоматически**."]
        if bad_numbers or bad_refs:
            lines += [f"> ⚠️ Не найдено в фактах: {', '.join(bad_numbers + bad_refs)} — **исправить вручную перед отправкой**."]
        else:
            lines += ["> ✅ Все числа и номера задач в резюме совпадают с фактами. Смысл и формулировки проверяет PM."]
        lines += ["", summary, ""]
    ms = facts["milestones"]
    lines += [
        "## Факты (посчитаны кодом из GitHub, без ИИ)",
        "",
        "| Показатель | Значение |",
        "|---|---|",
        f"| Закрыто задач | {facts['closed_count']} |",
        f"| Открыто новых | {facts['opened_count']} |",
        f"| В работе на конец периода | {facts['wip_count']} |",
        f"| Cycle time P85, дней | {facts['cycle_time_p85_days'] if facts['cycle_time_p85_days'] is not None else 'нет данных'} |",
        f"| Влито PR | {facts['prs_merged']} |",
        f"| Запусков CI / успешных | {facts['ci_runs']} / {facts['ci_success_percent'] if facts['ci_success_percent'] is not None else '—'} % |",
        f"| Деплоев успешных / неудачных | {facts['deploys_ok']} / {facts['deploys_failed']} |",
        f"| Инцидентов | {facts['incidents']} |",
        "",
        "**Закрыто:**",
        lst(facts["closed"], lambda x: f"- #{x['number']} {x['title']}"),
        "",
        "**Заблокировано:**",
        lst(facts["blocked"], lambda x: f"- #{x['number']} {x['title']}"),
        "",
        "**Долго в работе (≥ 5 дней):**",
        lst(facts["stale_in_progress"], lambda x: f"- #{x['number']} {x['title']} — {x['days']} дн."),
        "",
        "**Вехи:**",
        lst(ms.items(), lambda kv: f"- {kv[0]}: закрыто {kv[1]['closed']}, открыто {kv[1]['open']}, срок {kv[1]['due'] or '—'}"),
    ]
    return "\n".join(lines) + "\n"


def log_verification(
    model: str, summary: str, bad_numbers: list[str], bad_refs: list[str], seconds: float, journal: Path = JOURNAL
) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    new = not journal.exists()
    with journal.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(
                ["date", "model", "numbers_in_summary", "auto_flagged", "llm_seconds", "manual_errors_found", "review_minutes", "notes"]
            )
        w.writerow(
            [
                dt.date.today().isoformat(),
                model,
                len(NUM_RE.findall(summary)),
                "; ".join(bad_numbers + bad_refs),
                round(seconds, 1),
                "",
                "",
                "",
            ]
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--end", default=None, help="ISO-дата конца периода (по умолчанию сегодня)")
    ap.add_argument("--llm-base-url", default=os.environ.get("LLM_BASE_URL", ""))
    ap.add_argument("--llm-model", default=os.environ.get("LLM_MODEL", "qwen2.5:7b"))
    ap.add_argument("--llm-api-key-env", default="LLM_API_KEY")
    ap.add_argument("--out-dir", default=str(ROOT / "reports" / "status"))
    ap.add_argument("--journal", default=str(JOURNAL), help="CSV-журнал проверки ответов модели")
    ap.add_argument("--post-issue", default=None, help="OWNER/REPO — опубликовать отчёт как issue")
    args = ap.parse_args()

    end_day = dt.date.fromisoformat(args.end) if args.end else dt.date.today()
    end = dt.datetime.combine(end_day + dt.timedelta(days=1), dt.time(), tzinfo=dt.UTC)
    start = end - dt.timedelta(days=args.days)
    snap = load(args.snapshot)
    facts = build_facts(snap, start, end)

    summary, bad_numbers, bad_refs = None, [], []
    if args.llm_base_url:
        summary, seconds = ask_llm(facts, args.llm_base_url, args.llm_model, os.environ.get(args.llm_api_key_env, ""))
        bad_numbers, bad_refs = unverified_numbers(summary, facts), unverified_issue_refs(summary, snap)
        log_verification(args.llm_model, summary, bad_numbers, bad_refs, seconds, Path(args.journal))

    report = render(facts, summary, args.llm_model if summary else None, bad_numbers, bad_refs)
    out = Path(args.out_dir) / f"{end_day.isoformat()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    (out.with_suffix(".facts.json")).write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(report)
    print(f"→ {out}")
    if args.post_issue:
        from pm import gh

        issue = gh.post(
            f"/repos/{args.post_issue}/issues", {"title": f"Статус-отчёт {facts['period']}", "body": report, "labels": ["status-report"]}
        )
        print(f"issue: {issue.get('html_url')}")


if __name__ == "__main__":
    main()
