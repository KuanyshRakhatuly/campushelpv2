"""Классификатор обращений: в какую категорию и подразделение направить.

Два режима (ADR-003):
1. baseline — правила по ключевым словам. Без ИИ, бесплатно, предсказуемо.
   Это обязательный ориентир: ИИ имеет смысл, только если заметно лучше его.
2. openai_compatible — LLM через OpenAI-совместимый API (Ollama локально,
   Groq / OpenRouter / Google AI Studio на бесплатных тарифах).
   При любой ошибке или таймауте — откат на baseline (деградация без отказа).

Перед отправкой во внешнюю модель текст обезличивается: ИИН, телефоны,
e-mail и номера карт заменяются маркерами (закон РК № 94-V, минимизация).

Модуль не зависит от Django в функциях classify_text/redact — их использует
скрипт замера качества ai/eval/run_eval.py.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

logger = logging.getLogger("campushelp.ai")

TOKEN_RE = re.compile(r"[\w\-]+", re.UNICODE)

REDACTIONS = [
    (re.compile(r"\b\d{12}\b"), "[ИИН]"),
    (re.compile(r"\b(?:\d[ -]?){16}\b"), "[КАРТА]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"(?:\+7|8)[\s\-(]*\d{3}[\s\-)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}"), "[ТЕЛЕФОН]"),
]


def redact(text: str) -> str:
    """Удаляет персональные данные перед отправкой текста во внешнюю модель."""
    for pattern, marker in REDACTIONS:
        text = pattern.sub(marker, text)
    return text


@dataclass(frozen=True)
class CategorySpec:
    code: str
    name: str
    department: str
    keywords: tuple[str, ...]


@dataclass(frozen=True)
class Prediction:
    code: str | None
    confidence: float
    source: str  # "baseline" | "llm" | "llm_fallback" | "none"
    latency_ms: int = 0


def _normalize(text: str) -> list[str]:
    return [t.lower().replace("ё", "е") for t in TOKEN_RE.findall(text)]


def classify_baseline(text: str, categories: list[CategorySpec]) -> Prediction:
    """Ключевые слова как префиксы основ: «стипенд» совпадёт со «стипендию», «стипендиясы».

    Фразы из нескольких слов ищутся подстрокой. Уверенность — доля «очков»
    лучшей категории от суммы очков всех категорий.
    """
    started = time.perf_counter()
    tokens = _normalize(text)
    joined = " ".join(tokens)
    scores: dict[str, float] = {}
    for cat in categories:
        score = 0.0
        for raw in cat.keywords:
            kw = raw.strip().lower().replace("ё", "е")
            if not kw:
                continue
            if " " in kw:
                if kw in joined:
                    score += 2.0
            elif any(tok.startswith(kw) for tok in tokens):
                score += 1.0
        if score:
            scores[cat.code] = score
    latency = int((time.perf_counter() - started) * 1000)
    if not scores:
        return Prediction(None, 0.0, "baseline", latency)
    best = max(scores, key=scores.get)
    confidence = scores[best] / sum(scores.values())
    return Prediction(best, round(confidence, 2), "baseline", latency)


SYSTEM_PROMPT = (
    "Ты — диспетчер службы поддержки студентов университета в Казахстане. "
    "Определи, в какую категорию направить обращение. Обращение может быть на казахском, "
    "русском или английском. Отвечай ТОЛЬКО JSON без пояснений: "
    '{"category": "<код категории или null>", "confidence": <число от 0 до 1>}. '
    "Если обращение не относится ни к одной категории, верни null."
)


def build_prompt(text: str, categories: list[CategorySpec]) -> str:
    lines = [f"- {c.code}: {c.name} (подразделение: {c.department})" for c in categories]
    return "Категории:\n" + "\n".join(lines) + "\n\nОбращение:\n" + redact(text)[:2000]


def classify_llm(
    text: str,
    categories: list[CategorySpec],
    *,
    base_url: str,
    model: str,
    api_key: str = "",
    timeout: float = 8.0,
) -> Prediction:
    started = time.perf_counter()
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(text, categories)},
        ],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("AI_BASE_URL must be http(s)")
    request = urllib.request.Request(  # noqa: S310 — схема проверена выше
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 — URL из настроек
            data = json.loads(response.read())
        content = data["choices"][0]["message"]["content"]
        match = re.search(r"\{.*\}", content, re.S)
        parsed = json.loads(match.group(0)) if match else {}
        code = parsed.get("category")
        valid = {c.code for c in categories}
        if code not in valid:
            code = None
        confidence = float(parsed.get("confidence") or 0)
        latency = int((time.perf_counter() - started) * 1000)
        return Prediction(code, round(max(0.0, min(confidence, 1.0)), 2), "llm", latency)
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("LLM classification failed, falling back to baseline: %s", exc)
        fallback = classify_baseline(text, categories)
        return Prediction(fallback.code, fallback.confidence, "llm_fallback", int((time.perf_counter() - started) * 1000))


def classify_text(text: str, categories: list[CategorySpec], provider: str = "baseline", **llm_kwargs) -> Prediction:
    if provider == "openai_compatible":
        return classify_llm(text, categories, **llm_kwargs)
    return classify_baseline(text, categories)


# --- Django-обвязка --------------------------------------------------------


def load_categories() -> list[CategorySpec]:
    from .models import Category

    return [
        CategorySpec(
            code=c.code,
            name=c.name,
            department=c.department.name,
            keywords=tuple(k for k in c.keywords.replace("\n", ",").split(",") if k.strip()),
        )
        for c in Category.objects.filter(is_active=True).select_related("department")
    ]


def suggest_category(text: str):
    """Возвращает (Category | None, Prediction) по настройкам проекта."""
    from django.conf import settings

    from .models import Category

    prediction = classify_text(
        text,
        load_categories(),
        provider=settings.AI_PROVIDER,
        base_url=settings.AI_BASE_URL,
        model=settings.AI_MODEL,
        api_key=settings.AI_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
    )
    category = Category.objects.filter(code=prediction.code).first() if prediction.code else None
    return category, prediction
