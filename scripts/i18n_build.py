"""Сборка locale/<lang>/LC_MESSAGES/django.po/.mo из msgids.json и <lang>.txt.

Перевод: черновик DeepL (машинный) → ручная вычитка → этот файл.
Журнал правок: docs/13-ai-assistant/translation-review-log.md.

Запуск: python scripts/i18n_build.py   (нужен пакет polib)
"""

import json
import re
import sys
from pathlib import Path

import polib

ROOT = Path(__file__).resolve().parent.parent
LOCALE = ROOT / "locale"
NATIVE = ("Қазақша", "Русский", "English")  # названия языков не переводятся; кортеж, а не set — порядок в .po стабилен
PLACEHOLDER = re.compile(r"%\(\w+\)s")

msgids = [m for m in json.loads((LOCALE / "msgids.json").read_text(encoding="utf-8")) if m not in NATIVE]
errors = 0
for lang in ("kk", "en"):
    lines = (LOCALE / f"{lang}.txt").read_text(encoding="utf-8").splitlines()
    if len(lines) != len(msgids):
        sys.exit(f"{lang}: {len(lines)} строк перевода, а msgid — {len(msgids)}")
    po = polib.POFile()
    po.metadata = {
        "Project-Id-Version": "CampusHelp",
        "Language": lang,
        "MIME-Version": "1.0",
        "Content-Type": "text/plain; charset=UTF-8",
        "Content-Transfer-Encoding": "8bit",
        "Plural-Forms": "nplurals=2; plural=(n != 1);",
    }
    for msgid, msgstr in zip(msgids, lines, strict=True):
        if sorted(PLACEHOLDER.findall(msgid)) != sorted(PLACEHOLDER.findall(msgstr)):
            print(f"[{lang}] плейсхолдеры не совпадают: {msgid!r} → {msgstr!r}", file=sys.stderr)
            errors += 1
        po.append(polib.POEntry(msgid=msgid, msgstr=msgstr))
    for name in NATIVE:
        po.append(polib.POEntry(msgid=name, msgstr=name))
    out = LOCALE / lang / "LC_MESSAGES"
    out.mkdir(parents=True, exist_ok=True)
    po.save(str(out / "django.po"))
    po.save_as_mofile(str(out / "django.mo"))
    print(f"{lang}: {len(po)} строк → {out}")
sys.exit(1 if errors else 0)
