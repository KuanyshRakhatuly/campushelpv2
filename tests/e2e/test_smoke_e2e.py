"""E2E-смоук в настоящем браузере (Playwright + live_server pytest-django).

Запуск:  pip install playwright && playwright install chromium && pytest -m e2e
Без установленного playwright тесты пропускаются, поэтому обычный `pytest` их не требует.
PLAYWRIGHT_CHROMIUM_EXECUTABLE — путь к уже установленному Chromium (необязательно).
"""

import os
import re
from pathlib import Path

import pytest
from django.core.management import call_command

sync_api = pytest.importorskip("playwright.sync_api")

# Playwright держит event loop в основном потоке; ORM Django в таком потоке по умолчанию запрещён.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

pytestmark = pytest.mark.e2e
PASSWORD = "campus-demo-2026"
SHOTS = Path("test-results/e2e")


@pytest.fixture
def browser_page():
    with sync_api.sync_playwright() as p:
        exe = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None
        browser = p.chromium.launch(executable_path=exe)
        page = browser.new_page(locale="ru-RU", viewport={"width": 1280, "height": 900})
        yield page
        browser.close()


@pytest.fixture
def seeded(transactional_db):
    call_command("seed_demo", verbosity=0)


def login(page, base, username):
    page.goto(f"{base}/accounts/login/")
    page.fill("#id_username", username)
    page.fill("#id_password", PASSWORD)
    page.click("form:not(.lang-switch) button[type=submit]")
    page.wait_for_url(re.compile(r".*/$"))


def test_student_creates_ticket_and_staff_sees_it(live_server, seeded, browser_page):
    page, base = browser_page, live_server.url
    SHOTS.mkdir(parents=True, exist_ok=True)

    # 1. Студент создаёт обращение, не выбирая категорию (её подскажет классификатор).
    login(page, base, "student")
    page.goto(f"{base}/tickets/new/")
    page.fill("#id_subject", "Не подключается eduroam в общежитии")
    page.fill("#id_description", "Ноутбук видит сеть eduroam, но пароль не принимает. Wifi в корпусе тоже не работает.")
    page.click("form[data-ticket-form] button[type=submit]")
    page.wait_for_url(re.compile(r".*/tickets/CH-\d{4}-\d{5}/$"))
    number = re.search(r"CH-\d{4}-\d{5}", page.url).group(0)
    assert page.locator("h1").inner_text() == "Не подключается eduroam в общежитии"
    page.screenshot(path=str(SHOTS / "01-student-ticket.png"), full_page=True)

    # 2. Сотрудник ИТ-поддержки видит его в своей очереди (обращение ушло в ИТ-отдел).
    page.context.clear_cookies()
    login(page, base, "itsupport")
    page.goto(f"{base}/tickets/?view=all")
    assert page.locator(f"text={number}").count() >= 1
    page.screenshot(path=str(SHOTS / "02-staff-queue.png"), full_page=True)


def test_healthz_and_language_switch(live_server, seeded, browser_page):
    page, base = browser_page, live_server.url
    assert page.goto(f"{base}/healthz").status == 200
    page.goto(f"{base}/accounts/login/")
    page.click("form.lang-switch button[value=kk]")
    page.wait_for_load_state()
    assert page.locator("html").get_attribute("lang") == "kk"
