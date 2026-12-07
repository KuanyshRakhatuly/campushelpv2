"""Сбор переводимых строк без GNU gettext (его может не быть на ноутбуке студента).

Ищет {% translate "..." %} в шаблонах и _("...") / gettext("...") в Python-коде.
Результат — JSON-список msgid, который затем переводится (DeepL) и
собирается в .po/.mo скриптом scripts/i18n_build.py.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = re.compile(r"""\{%\s*translate\s+(["'])(.+?)\1""")
PY = re.compile(r"""(?<![\w.])(?:_|gettext|gettext_lazy)\(\s*(["'])(.+?)(?<!\\)\1""")

found: dict[str, None] = {}
for path in sorted(ROOT.rglob("*.html")):
    if "staticfiles" in path.parts:
        continue
    for m in TPL.finditer(path.read_text(encoding="utf-8")):
        found[m.group(2)] = None
for path in sorted(ROOT.rglob("*.py")):
    if any(p in path.parts for p in ("migrations", "scripts", ".venv", "venv", "staticfiles", "tests")):
        continue
    for m in PY.finditer(path.read_text(encoding="utf-8")):
        found[m.group(2)] = None

out = ROOT / "locale" / "msgids.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(list(found), ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(found)} strings → {out}", file=sys.stderr)
