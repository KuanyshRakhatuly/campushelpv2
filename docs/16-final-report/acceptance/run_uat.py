"""Автоматический прогон 10 сценариев приёмки (U-01…U-10) в Chromium через Playwright.

Это НЕ UAT с живыми пользователями: скрипт проверяет, что ожидаемый результат
каждого сценария достижим в интерфейсе. Результаты пишутся в results.json,
скриншоты в shots/.
"""
import json
import re
import sys
import time
import traceback
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
OUT = Path(__file__).parent
SHOTS = OUT / "shots"
SHOTS.mkdir(exist_ok=True)
PASSWORD = "campus-demo-2026"
results = []
state = {}

# маленький PNG (1×1) и «exe» для проверки валидации
PNG = OUT / "kran.png"
PNG.write_bytes(bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000100e221bc330000000049454e44ae426082"))
EXE = OUT / "setup.exe"
EXE.write_bytes(b"MZ" + b"\0" * 1000)
BIG = OUT / "big.pdf"
BIG.write_bytes(b"%PDF-1.4\n" + b"0" * (6 * 1024 * 1024))


def login(page, username):
    page.context.clear_cookies()
    page.goto(f"{BASE}/accounts/login/")
    page.fill("#id_username", username)
    page.fill("#id_password", PASSWORD)
    page.click("form:not(.lang-switch) button[type=submit]")
    page.wait_for_load_state()


def run(code, role, title, fn, page):
    t0 = time.time()
    try:
        r = fn(page) or ""
        status, notes = ("ескертумен", r[1]) if isinstance(r, tuple) else ("өтті", r)
    except AssertionError as e:
        status, notes = "өтпеді", f"assert: {e}"
    except Exception as e:  # noqa: BLE001
        status, notes = "өтпеді", f"{type(e).__name__}: {e}"
        traceback.print_exc()
    shot = SHOTS / f"{code}.png"
    try:
        page.screenshot(path=str(shot), full_page=False)
    except Exception:  # noqa: BLE001
        pass
    results.append(dict(code=code, role=role, title=title, status=status, seconds=round(time.time() - t0, 1), notes=notes, shot=shot.name))
    print(code, status, notes)


def u01(page):
    login(page, "student")
    page.goto(f"{BASE}/kb/?q=справка")
    links = [a.inner_text() for a in page.locator("main a[href^='/kb/']").all() if re.fullmatch(r"/kb/[\w-]+/", a.get_attribute("href") or "")]
    links = [t for t in links if t.strip()]
    assert links, "база знаний ничего не нашла по «справка»"
    return f"білім қорынан {len(links)} мақала табылды, біріншісі: «{links[0].strip()[:60]}»"


def u02(page):
    login(page, "student")
    page.goto(f"{BASE}/tickets/new/")
    page.fill("#id_subject", "Сломался кран в комнате 312 общежития №3")
    page.fill("#id_description", "В комнате 312 общежития №3 сломался кран в умывальнике, вода течёт постоянно. Фото прикладываю.")
    page.set_input_files("#id_attachment", str(PNG))
    page.click("form[data-ticket-form] button[type=submit]")
    page.wait_for_url(re.compile(r".*/tickets/CH-\d{4}-\d{5}/$"))
    number = re.search(r"CH-\d{4}-\d{5}", page.url).group(0)
    state["t2"] = number
    body = page.locator("main").inner_text()
    assert "kran.png" in body, "файл не виден в обращении"
    cat = re.search(r"Категория\s*\n?\s*(.+)", body)
    cat_text = cat.group(1).strip() if cat else "?"
    assert re.search(r"общежит|ремонт|сантех", body, re.I), f"категория не про общежитие: {cat_text}"
    msg = f"{number} құрылды, санат: «{cat_text[:60]}», файл kran.png көрінеді (санатты студент таңдаған жоқ)"
    if not re.search(r"ремонт|сантех|жөндеу", cat_text, re.I):
        return ("warn", msg + "; бөлім дұрыс (жатақхана), бірақ ішкі санат қате — «Ремонт» күтілген")
    return msg


def u03(page):
    login(page, "student")
    notes = []
    for f, label in [(EXE, ".exe"), (BIG, "6 МБ PDF")]:
        page.goto(f"{BASE}/tickets/new/")
        page.fill("#id_subject", "Проверка вложения")
        page.fill("#id_description", "Пробую приложить недопустимый файл к обращению.")
        page.set_input_files("#id_attachment", str(f))
        page.click("form[data-ticket-form] button[type=submit]")
        page.wait_for_load_state()
        assert "/tickets/new/" in page.url, f"{label}: обращение создано, хотя файл недопустим"
        err = page.locator(".errorlist, .error, .field-error, [role=alert]").all_inner_texts()
        err = " ".join(e.strip() for e in err if e.strip())
        assert err, f"{label}: нет текста ошибки"
        assert page.input_value("#id_subject") == "Проверка вложения", f"{label}: тема потерялась"
        notes.append(f"{label}: «{err[:70]}»")
    return "; ".join(notes) + "; тақырып пен мәтін сақталды"


def u04(page):
    login(page, "dorm")
    page.goto(f"{BASE}/tickets/")
    h = page.locator("main a[href*='/tickets/CH-']").first.get_attribute("href")
    page.goto(BASE + h)
    dorm_has = page.locator("button[data-canned]").count()
    state["dorm_canned"] = dorm_has
    r = _u04(page, "itsupport")
    if not dorm_has:
        return ("warn", "«Студенческий дом» қызметкерінде жауап шаблоны жоқ (демо-деректерде шаблон тек деканат пен IT үшін); IT қызметкерімен тексерілді: " + r)
    return r


def _u04(page, user):
    login(page, user)
    page.goto(f"{BASE}/tickets/")
    rows = page.locator("main a[href*='/tickets/CH-']")
    assert rows.count() > 0, "очередь пуста"
    first_href = rows.first.get_attribute("href")
    first_text = page.locator("main li, main tr").filter(has=page.locator(f"a[href='{first_href}']")).first.inner_text()
    page.goto(BASE + first_href)
    chips = page.locator("button[data-canned]")
    assert chips.count() > 0, "нет шаблонов ответа"
    chip_title = chips.first.inner_text().strip()
    chips.first.click()
    body = page.locator("textarea[name=body]").input_value()
    assert body.strip(), "шаблон не подставился в поле ответа"
    page.locator("form[action$='/reply/'] button[type=submit]").click()
    page.wait_for_load_state()
    assert "Сообщение отправлено" in page.locator("body").inner_text(), "нет подтверждения отправки"
    state["t4"] = re.search(r"CH-\d{4}-\d{5}", first_href).group(0)
    return f"кезектің бірінші жолы: «{' '.join(first_text.split())[:90]}»; шаблон «{chip_title[:40]}» қойылып, жіберілді"


def u06(page):
    login(page, "dorm")
    page.goto(f"{BASE}/tickets/{state['t2']}/")
    page.fill("textarea[name=body]", "ВНУТР: проверить, не протекает ли этаж ниже (312 → 212).")
    page.check("input[name=is_internal]")
    page.locator("form[action$='/reply/'] button[type=submit]").click()
    page.wait_for_load_state()
    page.fill("textarea[name=body]", "Сантехник придёт завтра с 10:00 до 12:00.")
    page.locator("form[action$='/reply/'] button[type=submit]").click()
    page.wait_for_load_state()
    assert "ВНУТР" in page.locator("main").inner_text(), "сотрудник не видит свою заметку"
    login(page, "student")
    page.goto(f"{BASE}/tickets/{state['t2']}/")
    txt = page.locator("main").inner_text()
    assert "ВНУТР" not in txt, "СТУДЕНТ ВИДИТ ВНУТРЕННЮЮ ЗАМЕТКУ"
    assert "Сантехник придёт" in txt, "студент не видит публичный ответ"
    return "ішкі жазбаны студент көрмейді, ашық жауапты көреді"


def u05(page):
    login(page, "dorm")
    page.goto(f"{BASE}/tickets/{state['t2']}/")
    sel = page.locator("form[action$='/update/'] select[name=category]")
    opts = sel.locator("option").all_inner_texts()
    it = [o for o in opts if re.search(r"^ИТ|IT|Wi-?Fi|интернет", o, re.I)]
    assert it, f"нет ИТ-категории среди {opts[:5]}"
    sel.select_option(label=it[0])
    page.locator("form[action$='/update/'] button[type=submit]").click()
    page.wait_for_load_state()
    msg = page.locator("body").inner_text()
    login(page, "itsupport")
    page.goto(f"{BASE}/tickets/?view=all")
    assert page.locator(f"text={state['t2']}").count() >= 1, "обращения нет в очереди ИТ"
    page.goto(f"{BASE}/tickets/{state['t2']}/")
    txt = page.locator("main").inner_text()
    assert "Сантехник придёт" in txt, "история переписки потерялась"
    return f"санат → «{it[0][:50]}»; өтініш IT кезегінде, хат алмасу тарихы сақталды" + ("" if "сохранены" in msg else " (растау хабарламасы көрінбеді)")


def u07(page):
    login(page, "student")
    page.goto(f"{BASE}/tickets/{state['t2']}/")
    page.locator("form[action$='/action/'] input[value=close] ~ button").click()
    page.wait_for_load_state()
    page.locator("input[name=rating][value='5']").check(force=True)
    page.fill("input[name=rating_comment], textarea[name=rating_comment]", "Быстро пришли, спасибо")
    page.locator("form:has(input[value=rate]) button[type=submit]").click()
    page.wait_for_load_state()
    txt = page.locator("main").inner_text()
    assert "★★★★★" in txt, "оценка не отображается"
    assert re.search(r"Закрыт", txt), "статус не «Закрыто»"
    return "мәртебе «Закрыто», 5★ баға тұр"


def u08(page):
    login(page, "student")
    page.goto(f"{BASE}/")
    page.click("form.lang-switch button[value=kk]")
    page.wait_for_load_state()
    page.goto(f"{BASE}/tickets/new/")
    assert page.locator("html").get_attribute("lang") == "kk", "lang != kk"
    labels = " | ".join(t.strip() for t in page.locator("main label").all_inner_texts() if t.strip())
    ru_left = [w for w in ["Тема", "Опишите ситуацию", "Срочность", "Категория"] if re.search(rf"\b{w}\b", labels)]
    page.fill("#id_subject", "Стипендия түспеді")
    page.fill("#id_description", "Желтоқсан айының стипендиясы әлі картаға түскен жоқ. Не істеу керек?")
    page.click("form[data-ticket-form] button[type=submit]")
    page.wait_for_url(re.compile(r".*/tickets/CH-\d{4}-\d{5}/$"))
    page.click("form.lang-switch button[value=ru]")
    page.wait_for_load_state()
    assert not ru_left, f"орысша қалған жолдар: {ru_left}"
    return f"html lang=kk; форма белгілері: {labels[:110]}"


def u09(page):
    login(page, "student")
    page.goto(f"{BASE}/community/")
    sec = page.locator("main a[href^='/community/s/']").first
    sec_href = sec.get_attribute("href")
    page.goto(BASE + sec_href + "new/")
    page.fill("#id_title", "Где взять конспекты по матанализу за 1 курс?")
    page.fill("#id_body", "Подскажите, у кого остались конспекты по математическому анализу за первый курс?")
    page.locator("main form button[type=submit]").click()
    page.wait_for_url(re.compile(r".*/community/t/\d+/$"))
    topic_url = page.url
    login(page, "aruzhan")
    page.goto(topic_url)
    page.fill("#id_body", "У меня есть, напиши в личку — скину фото.")
    page.locator("main section.card form button[type=submit]").click()
    page.wait_for_load_state()
    login(page, "student")
    page.goto(topic_url)
    page.locator("form[action*='/report/'] button").last.click()
    page.wait_for_load_state()
    assert "Жалоба отправлена" in page.locator("body").inner_text(), "нет подтверждения жалобы"
    login(page, "admin")
    page.goto(f"{BASE}/admin/community/report/")
    txt = page.locator("#result_list").inner_text()
    assert "матанализу" in txt or "user report" in txt, "жалобы нет в списке модерации"
    return "тақырып құрылды, басқа студент жауап берді, шағым модератор тізімінде (/admin/community/report/)"


def u10(page):
    login(page, "admin")
    page.goto(f"{BASE}/tickets/stats/")
    txt = page.locator("main").inner_text()
    assert re.search(r"CSAT|удовлетвор", txt, re.I), "нет показателя удовлетворённости"
    state["stats_text"] = txt
    return "статистика беті ашылды; сандар ORM-мен салыстырылады (төменде)"


SCEN = [
    ("U-01", "Студент", "ХҚКО анықтамасы: жауапты білім қорынан табу", u01),
    ("U-02", "Студент", "Жатақханадағы кран туралы фотосымен өтініш", u02),
    ("U-03", "Студент", ".exe және 5 МБ-тан үлкен файл", u03),
    ("U-04", "Қызметкер", "Кезектің басындағы өтінішке шаблонмен жауап", u04),
    ("U-06", "Қызметкер", "Ішкі жазба студентке көрінбейді", u06),
    ("U-05", "Қызметкер", "Өтінішті IT-ға қайта бағыттау", u05),
    ("U-07", "Студент", "Өтінішті жабу және баға қою", u07),
    ("U-08", "Студент", "Қазақша интерфейспен өтініш", u08),
    ("U-09", "Студент", "Форум: сұрақ, жауап, шағым", u09),
    ("U-10", "Басшы", "Статистика: мерзімі өткендер, CSAT", u10),
]

with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/opt/pw-browsers/chromium")
    page = b.new_page(locale="ru-RU", viewport={"width": 1280, "height": 860})
    for code, role, title, fn in SCEN:
        run(code, role, title, fn, page)
    b.close()

(OUT / "results.json").write_text(json.dumps(dict(results=results, state=state), ensure_ascii=False, indent=1))
