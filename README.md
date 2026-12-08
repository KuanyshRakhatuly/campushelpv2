# CampusHelp

Единое окно студенческой поддержки: **обращения со сроками (SLA), база знаний, форум, личные сообщения, объявления и справочник** — на казахском, русском и английском. Учебный проект курса «Управление ИТ-проектами» (15 лабораторных): рабочий сайт плюс портфолио PM-артефактов в [`docs/`](docs/README.md).

| Роль | Что может |
|---|---|
| Студент | найти ответ в базе знаний; подать обращение с вложением (подсказка категории от классификатора); видеть статус и срок; закрыть, переоткрыть, оценить; форум, сообщения, уведомления |
| Сотрудник службы | очередь своего отдела по сроку; ответ, шаблоны, внутренние заметки; переадресация в другой отдел с историей |
| Руководитель / админ | статистика SLA и CSAT, модерация форума, объявления, справочники в админке |

| Студент: новое обращение с подсказкой категории | Сотрудник: очередь по сроку | Интерфейс на казахском |
|---|---|---|
| ![](docs/screenshots/03-new-ticket-ai-hint.png) | ![](docs/screenshots/08-staff-queue.png) | ![](docs/screenshots/10-home-kazakh.png) |

Все скриншоты — в [`docs/screenshots/`](docs/screenshots/).

## Посмотреть сайт без установки (GitHub Codespaces)

На странице репозитория: **Code → Codespaces → Create codespace on main**. Через 2–3 минуты сайт откроется в новой вкладке. Если вкладка не открылась: вкладка **Ports** → порт 8000 → значок глобуса. Логины — ниже, в «Быстром старте». Когда закончишь, останови codespace (меню Codespaces → Stop), чтобы не тратить бесплатный лимит.

**Стек:** Django 5.2 LTS · PostgreSQL (SQLite для разработки) · Docker · GitHub Actions · pytest + Playwright. Почему так — [ADR-002](docs/adr/ADR-002-stack.md).

## Быстрый старт (5 минут)

Нужен Python 3.11+ (проверено на 3.13).

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo          # вымышленные люди и обращения; работает только при DEMO_MODE=1 (по умолчанию в режиме разработки)
python manage.py runserver
```

Открыть http://127.0.0.1:8000. **Демо-учётки** (пароль у всех `campus-demo-2026`, только для демо!):

| Логин | Роль |
|---|---|
| `student`, `aruzhan` | студенты |
| `dean`, `itsupport`, `counselor` | сотрудники деканата, ИТ, психологической службы |
| `admin` | администратор (`/admin/`) |

### Через Docker (PostgreSQL как в проде)

```bash
docker compose up -d --build
docker compose exec web python manage.py seed_demo
# мониторинг: docker compose --profile monitoring up -d → http://localhost:3001
```

`docker-compose.yml` настроен как **демо-стенд**. Что поменять для прода — в [runbook](docs/11-testing-uat/runbook.md).

## Тесты и проверки

```bash
ruff check . && ruff format --check .
pytest                                   # unit + интеграционные, покрытие: pytest --cov
pip install playwright && playwright install chromium && pytest -m e2e   # сквозные в браузере
python scripts/quick_load.py --base http://127.0.0.1:8000 --users 50 --requests 1000
```

CI (`.github/workflows/ci.yml`) делает то же самое и ещё: проверку миграций и переводов, `check --deploy`, gitleaks, pip-audit, Trivy, сборку образа со смоук-тестом и SBOM. Итоги проверок и найденные дефекты — [reports/README.md](reports/README.md).

## ИИ-подсказка категории

По умолчанию работает `baseline`: ключевые слова, бесплатно, данные никуда не уходят. LLM подключается переменными окружения:

```bash
AI_PROVIDER=openai_compatible AI_BASE_URL=http://localhost:11434/v1 AI_MODEL=qwen2.5:3b python manage.py runserver   # Ollama локально
```

Перед отправкой в LLM текст проходит через `redact()`: ИИН, телефоны, e-mail и номера карт удаляются. Если модель недоступна, работает baseline. Качество измеряется на eval-наборе: `python ai/eval/run_eval.py --provider baseline` ([карточка ИИ-функции](docs/12-ai-feature/README.md)).

## Инструменты PM

```bash
pip install -r requirements-pm.txt
streamlit run pm/dashboard.py                                    # дашборд: вехи, прогноз, риски, бюджет, WSJF
python -m pm.monte_carlo --throughput pm/data/throughput_djangoproject.csv --items 17 --start 2026-12-14
python -m pm.wsjf docs/14-portfolio/portfolio.csv
GITHUB_TOKEN=... python -m pm.export_github ЛОГИН/campushelp      # снимок для DORA и метрик потока
```

## Публикация на GitHub

```bash
# 1. Создай пустой репозиторий campushelp на github.com (без README), затем:
git remote add origin https://github.com/ЛОГИН/campushelp.git
git push -u origin main
# 2. Settings → Rules: защита main (docs/10-cicd-dora/README.md)
# 3. Метки, вехи, issues:
GITHUB_TOKEN=... python -m pm.setup_workspace ЛОГИН/campushelp
GITHUB_TOKEN=... python -m pm.backlog_to_issues ЛОГИН/campushelp --only-status "To Do"
```

## Структура

```
accounts/  core/  helpdesk/  knowledge/  community/  messaging/   — Django-приложения
config/            настройки (12-factor: всё через переменные окружения)
templates/ static/ locale/   — интерфейс и переводы (kk/ru/en)
ai/                eval-набор, замеры, модель стоимости ИИ
pm/                Монте-Карло, метрики потока и DORA, статус-бот, WSJF, дашборд
scripts/           финмодель, сборка переводов, нагрузочный тест
tests/             pytest (+ e2e Playwright)
docs/              портфолио по 15 лабораторным — начни с docs/README.md
reports/           результаты проверок качества и безопасности
```

## Честно о проекте

Код и черновики документов сделаны с ИИ-ассистентом. Что именно и что проверено — в [docs/AI-USE.md](docs/AI-USE.md). Что студент делает сам: интервью, UAT, спринты, проверка фактов — в [docs/TODO-STUDENT.md](docs/TODO-STUDENT.md).
