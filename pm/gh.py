"""Минимальный клиент GitHub REST API на стандартной библиотеке (без зависимостей).

Токен берётся из переменной окружения GITHUB_TOKEN (в Actions выдаётся автоматически).
Для публичного репозитория чтение работает и без токена, но с лимитом 60 запросов в час.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

API = "https://api.github.com"
NEXT_RE = re.compile(r'<([^>]+)>;\s*rel="next"')


def _request(url: str, method: str = "GET", body: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "campushelp-pm"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    if not url.startswith(API):
        raise ValueError("Разрешены только запросы к api.github.com")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)  # noqa: S310 — схема/хост проверены
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return json.loads(resp.read() or b"null"), resp.headers.get("Link", "")


def get_all(path: str, params: dict | None = None, key: str | None = None, max_pages: int = 20) -> list:
    """GET с пагинацией по заголовку Link. key — имя массива, если ответ — объект (например, workflow_runs)."""
    url = f"{API}{path}?" + urllib.parse.urlencode({"per_page": 100, **(params or {})})
    items: list = []
    for _ in range(max_pages):
        data, link = _request(url)
        items.extend(data[key] if key else data)
        match = NEXT_RE.search(link)
        if not match:
            break
        url = match.group(1)
    return items


def post(path: str, body: dict):
    data, _ = _request(f"{API}{path}", method="POST", body=body)
    return data
