"""Статические проверки, добавленные по итогам постмортема (docs/11-testing-uat/postmortem.md).

Дефект: адрес для редиректа брался из данных пользователя (`?next=`, `note.url`) и проверялся
самописным `startswith("/")`, который пропускал `/\\evil.com`. Исправление — `_safe_next`
(`url_has_allowed_host_and_scheme`). Этот тест не даёт вернуть ошибку в новом коде:
любой redirect, адрес которого зависит от запроса или поля `url`, обязан идти через `_safe_next`.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APPS = ("accounts", "core", "helpdesk", "knowledge", "community", "messaging")
REDIRECTS = {"redirect", "HttpResponseRedirect", "HttpResponsePermanentRedirect"}
TAINTED_ATTRS = {"GET", "POST", "META", "COOKIES", "url"}


def _name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_tainted(expr: ast.AST) -> bool:
    # request.GET / POST / META / COOKIES и поле *.url — то, что задаёт пользователь;
    # request.user — нет, поэтому сам по себе `request` не считается «грязным».
    return any(isinstance(node, ast.Attribute) and node.attr in TAINTED_ATTRS for node in ast.walk(expr))


def _violations(path: Path, root: Path = ROOT) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _name(node.func) in REDIRECTS and node.args:
            target = node.args[0]
            if isinstance(target, ast.Call) and _name(target.func) == "_safe_next":
                continue
            if _is_tainted(target):
                found.append(f"{path.relative_to(root)}:{node.lineno}")
    return found


def _app_modules() -> list[Path]:
    return [p for app in APPS for p in (ROOT / app).rglob("*.py") if "migrations" not in p.parts]


@pytest.mark.parametrize("path", _app_modules(), ids=lambda p: str(p.relative_to(ROOT)))
def test_redirect_targets_from_user_input_go_through_safe_next(path):
    assert not _violations(path), "редирект на адрес из запроса без _safe_next"


def test_guard_catches_the_original_bug(tmp_path):
    bad = tmp_path / "views.py"
    bad.write_text("def v(request):\n    return redirect(request.GET.get('next') or '/')\n", encoding="utf-8")
    good = tmp_path / "ok.py"
    good.write_text("def v(request):\n    return redirect(_safe_next(request, request.GET.get('next'), '/'))\n", encoding="utf-8")
    assert _violations(bad, tmp_path) == ["views.py:2"]
    assert _violations(good, tmp_path) == []
