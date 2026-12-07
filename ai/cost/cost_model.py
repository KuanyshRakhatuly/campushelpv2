"""Стоимость эксплуатации ИИ-классификатора «на бумаге» (ЛЗ 12, п. 4).

Токены считаются открытым токенизатором tiktoken (o200k_base) по НАСТОЯЩИМ промптам:
тот же SYSTEM_PROMPT и build_prompt(), что в приложении, на текстах eval-набора.

    pip install tiktoken
    python ai/cost/cost_model.py                    # отчёт → ai/cost/cost-report.md
    python ai/cost/cost_model.py --students 25000   # свой вуз

Если tiktoken не может скачать словарь (закрытая сеть), укажи TIKTOKEN_CACHE_DIR с готовыми файлами.
Ограничение: у Gemini и Llama свои токенизаторы, o200k_base — приближение. Для точного счёта
используй count_tokens у провайдера или токенизатор модели из transformers.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai.eval.run_eval import load_dataset, load_specs  # noqa: E402
from helpdesk.classifier import SYSTEM_PROMPT, build_prompt  # noqa: E402

HERE = Path(__file__).resolve().parent
TYPICAL_ANSWER = '{"category": "tuition-payment", "confidence": 0.86}'


def count_tokens(encoding_name: str) -> dict:
    import tiktoken

    enc = tiktoken.get_encoding(encoding_name)
    specs, _ = load_specs()
    rows = load_dataset(ROOT / "ai" / "eval" / "dataset.jsonl")
    # +4 токена на служебную разметку каждого сообщения чата (system/user) — приближение
    inputs = [len(enc.encode(SYSTEM_PROMPT)) + len(enc.encode(build_prompt(r["text"], specs))) + 8 for r in rows]
    by_lang = {}
    for lang in sorted({r["lang"] for r in rows}):
        by_lang[lang] = statistics.mean(len(enc.encode(r["text"])) for r in rows if r["lang"] == lang)
    return {
        "encoding": encoding_name,
        "n": len(rows),
        "input_mean": statistics.mean(inputs),
        "input_max": max(inputs),
        "output": len(enc.encode(TYPICAL_ANSWER)),
        "ticket_text_tokens_by_lang": by_lang,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--students", type=int, default=10_000, help="ДОПУЩЕНИЕ: число студентов вуза")
    ap.add_argument("--tickets-per-student", type=float, default=0.3, help="ДОПУЩЕНИЕ: обращений на студента в месяц")
    ap.add_argument("--calls-per-ticket", type=float, default=2.0, help="ДОПУЩЕНИЕ: вызовов модели на обращение (подсказка + отправка)")
    ap.add_argument("--encoding", default="o200k_base")
    ap.add_argument("--prices", default=str(HERE / "prices.json"))
    ap.add_argument("--out", default=str(HERE / "cost-report.md"))
    args = ap.parse_args()

    prices = json.loads(Path(args.prices).read_text(encoding="utf-8"))
    tok = count_tokens(args.encoding)
    fx = prices["fx"]["usd_kzt"]
    gpu = prices["self_hosted"]
    ops = prices["ops"]
    admin_usd = ops["admin_hours_per_month"] * ops["kzt_salary_month"] / 168 / fx
    gpu_month_usd = gpu["usd_per_month"] + gpu["usd_setup"] / 12  # установка амортизируется за 12 мес.
    gpu_total_usd = gpu_month_usd + admin_usd

    fixed_share = 1 - statistics.mean(tok["ticket_text_tokens_by_lang"].values()) / tok["input_mean"]
    base_tickets = args.students * args.tickets_per_student
    scenarios = [("База", base_tickets), ("Рост ×10", base_tickets * 10), ("Рост ×100", base_tickets * 100)]

    def api_cost(model, tickets):
        calls = tickets * args.calls_per_ticket
        return calls * (tok["input_mean"] * model["usd_per_1m_input"] + tok["output"] * model["usd_per_1m_output"]) / 1e6

    lines = [
        "# Стоимость эксплуатации ИИ-классификатора",
        "",
        "Сгенерировано `ai/cost/cost_model.py`. Цифры тарифов — из `ai/cost/prices.json`. Там же источник каждой цифры и флаг сверки.",
        "",
        "## 1. Токены (измерено)",
        "",
        f"Токенизатор: tiktoken `{tok['encoding']}`. Промпты — реальные (`SYSTEM_PROMPT` + `build_prompt`) по {tok['n']} текстам eval-набора.",
        "",
        "| Показатель | Токенов |",
        "|---|---|",
        f"| Вход на вызов, среднее (системный промпт + список 19 категорий + текст) | {tok['input_mean']:.0f} |",
        f"| Вход на вызов, максимум | {tok['input_max']} |",
        f"| Выход на вызов (JSON-ответ) | {tok['output']} |",
        *[f"| Только текст обращения, язык `{k}` (среднее) | {v:.1f} |" for k, v in tok["ticket_text_tokens_by_lang"].items()],
        "",
        f"Вывод: ≈{fixed_share:.0%} входа — неизменная часть (инструкция + список категорий), сам текст обращения — малая доля. "
        "Кэширование промпта у провайдера (если есть) снизит стоимость; в расчёте ниже кэш **не** учтён.",
        "",
        "## 2. Допущения (заменить данными своего вуза)",
        "",
        "| Параметр | Значение | Статус |",
        "|---|---|---|",
        f"| Студентов | {args.students:,} | допущение |".replace(",", " "),
        f"| Обращений на студента в месяц | {args.tickets_per_student} | допущение; после запуска — из `/tickets/stats/` |",
        f"| Вызовов модели на обращение | {args.calls_per_ticket} | допущение: подсказка при наборе (с дедупликацией) + отправка |",
        f"| Курс USD/KZT | {fx} | {prices['fx']['source']} |",
        "",
        "## 3. API: стоимость в месяц",
        "",
        "| Сценарий | Обращений/мес | " + " | ".join(m["id"] for m in prices["api"]) + " |",
        "|---|---|" + "---|" * len(prices["api"]),
    ]
    for name, tickets in scenarios:
        cells = []
        for m in prices["api"]:
            usd = api_cost(m, tickets)
            cells.append(f"${usd:,.2f} (≈{usd * fx:,.0f} ₸)".replace(",", " "))
        lines.append(f"| {name} | {tickets:,.0f} | ".replace(",", " ") + " | ".join(cells) + " |")

    lines += [
        "",
        "## 4. Self-hosted открытая модель",
        "",
        "| Статья | $/мес |",
        "|---|---|",
        f"| Аренда GPU-сервера {gpu['id']} ({gpu['hardware']}) | {gpu['usd_per_month']:.2f} |",
        f"| Установка ${gpu['usd_setup']:.0f}, амортизация 12 мес. | {gpu['usd_setup'] / 12:.2f} |",
        f"| Администрирование: {ops['admin_hours_per_month']} ч × (медианная ЗП {ops['kzt_salary_month']:,} ₸ / 168 ч) | {admin_usd:.2f} |".replace(
            ",", " "
        ),
        f"| **Итого** | **{gpu_total_usd:.2f}** (≈{gpu_total_usd * fx:,.0f} ₸) |".replace(",", " "),
        "",
        "## 5. Точка безубыточности: когда свой сервер дешевле API",
        "",
        "| Модель API | $ за 1 обращение | Обращений/мес для безубыточности | Это студентов при текущей частоте |",
        "|---|---|---|---|",
    ]
    for m in prices["api"]:
        per_ticket = api_cost(m, 1)
        breakeven = gpu_total_usd / per_ticket
        lines.append(
            f"| {m['id']} | ${per_ticket:.6f} | {breakeven:,.0f} | {breakeven / args.tickets_per_student:,.0f} |".replace(",", " ")
        )
    lines += [
        "",
        "## 6. Вывод",
        "",
        "- При любом реалистичном объёме вуза API на порядки дешевле своего GPU-сервера. Безубыточность сервера наступает на миллионах обращений в месяц, то есть миллионы студентов. Это больше любого отдельного вуза.",
        "- Self-hosted оправдан не ценой, а **данными**: если юрист вуза запретит передавать тексты обращений внешнему провайдеру даже после `redact()`. Тогда открытая модель запускается на имеющемся сервере вуза, а GPU-аренда в расчёт не входит.",
        "- Самый дешёвый вариант — базовое решение без ИИ: $0. Значит, ИИ оправдан, только если по eval-набору он заметно лучше baseline. См. ADR-003 и `ai/eval/results/`.",
        "",
        "## Источники тарифов",
        "",
        *[f"- {m['id']}: {m['source']} (сверено: {'да' if m['verified'] else '**нет**'})" for m in prices["api"]],
        f"- {gpu['id']}: {gpu['source']} (сверено: {'да' if gpu['verified'] else '**нет**'})",
        f"- Зарплата: {ops['source']}",
    ]
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
