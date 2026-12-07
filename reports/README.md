# Отчёты проверок (ЛЗ 10–11)

Все цифры получены реальными прогонами 07.12.2026 на машине разработки. Это **не** продакшен-стенд.
CI в GitHub Actions (`.github/workflows/ci.yml`) повторяет эти проверки на каждый push и PR.

| Проверка | Инструмент | Результат | Файл |
|---|---|---|---|
| Линт и форматирование | ruff | 0 замечаний | — |
| Unit/интеграционные тесты | pytest + pytest-django | **40 passed** | — |
| Покрытие кода (без тестов и миграций) | pytest-cov | **89 %** (порог в CI — 80 %) | — |
| E2E в браузере | Playwright (Chromium) + live_server | **2 passed** | скриншоты в `test-results/e2e/` (не в git) |
| Уязвимые зависимости | pip-audit 2.x | 0 известных уязвимостей | [pip-audit.txt](pip-audit.txt) |
| Секреты в истории git | gitleaks | **локально не запускался**, проверка в CI (job `security`) | — |
| Уязвимости, секреты, мисконфиги | Trivy 0.76.2 (fs + image) | **локально не запускался**, проверка в CI (jobs `security`, `docker`) | артефакты `trivy-*-report` |
| Нагрузка | `scripts/quick_load.py` | p95 = 526 мс при 200 параллельных | [load-test.md](load-test.md) |
| Настройки безопасности | `manage.py check --deploy` | 0 ошибок, 2 принятых предупреждения (W005, W021) | ниже |

## Покрытие по модулям

| Модуль | Покрытие |
|---|---|
| messaging/views.py | 100 % |
| community/views.py | 99 % |
| core/views.py | 96 % |
| helpdesk/models.py | 92 % |
| helpdesk/services.py | 87 % |
| accounts/views.py | 85 % |
| helpdesk/classifier.py | 84 % |
| knowledge/views.py | 72 % |
| helpdesk/views.py | **67 %** ← слабое место: статистика и вложения покрыты частично |

## Дефекты, найденные тестами (до релиза)

| # | Дефект | Как найден | Исправление |
|---|---|---|---|
| 1 | После первой переадресации обращение больше нельзя было назначить исполнителю | тест `test_reroute...` | локальный флаг `rerouted_now` вместо постоянного `ticket.rerouted` |
| 2 | Скрытый из справочника студент был доступен по прямой ссылке | тест `test_hidden_profile_not_public` | фильтр видимости в `public_profile` |
| 3 | Open redirect: `/\evil.com` проходил проверку `startswith("/")`; `next` в «прочитать все» не проверялся | новые тесты в `test_portal.py` / `test_social.py` | `url_has_allowed_host_and_scheme` (Django) |
| 4 | Закреплённые темы не поднимались наверх: с Django 3.1 `Meta.ordering` не работает в запросах с `annotate(Count)` | тест на пагинацию с `-W error::UnorderedObjectListWarning` | явный `order_by` |
| 5 | Логин в prod-режиме по http://localhost давал CSRF 403 (Secure-cookie) | ручной прогон через gunicorn | переменная `DJANGO_SECURE_COOKIES` |

## Принятые предупреждения `check --deploy`

- **W005** `SECURE_HSTS_INCLUDE_SUBDOMAINS` и **W021** `SECURE_HSTS_PRELOAD` не включены намеренно.
  У учебного стенда нет своего домена. Включать preload для чужого (например, `*.onrender.com`) нельзя.
  Решение пересматривается при переходе на домен вуза. См. `docs/` → модель угроз.

## Чего здесь нет и почему

- **Gitleaks локально.** В песочнице разработки запуск скачанного бинарника был заблокирован политикой среды. Проверка выполняется в CI (`gitleaks/gitleaks-action`, вся история, `fetch-depth: 0`). Результат смотри во вкладке Actions после первого push.
- **pip-audit через OSV.** `api.osv.dev` недоступен из песочницы, локально использована база PyPI. В CI стоит `--vulnerability-service osv --strict`.
- **Trivy через `aquasecurity/trivy-action` не используется — сознательно.**
  19–20 марта 2026 злоумышленник с украденными учётными данными перезаписал почти все теги этого action на вредоносные коммиты (CVE-2026-33634, GHSA-69fq-xp46-6x23). CI, где action был подключён по тегу, отдал секреты.
  Поэтому Trivy ставится бинарником фиксированной версии, а SHA-256 захардкожен в workflow. Остальные actions закреплены по SHA коммита.
  Источники:
  - https://www.aquasec.com/blog/trivy-supply-chain-attack-what-you-need-to-know/
  - https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23
  - https://socket.dev/blog/trivy-under-Attack-again-github-actions-compromise
- **Trivy локально** не запускался по той же причине, что и gitleaks. Команды для своего ноутбука:
  `trivy fs --scanners vuln,secret,misconfig .` и `trivy image campushelp:latest`.
