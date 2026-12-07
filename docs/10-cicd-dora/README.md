# ЛЗ 10. CI/CD, защита ветки, релизы, DORA

| Часть | Где | Статус |
|---|---|---|
| CI: линтер, тесты, покрытие, переводы, миграции, check --deploy, e2e, сканеры, образ, SBOM | [.github/workflows/ci.yml](../../.github/workflows/ci.yml) | ✅ локально проверено; на GitHub — после пуша |
| CD: публикация образа в GHCR, деплой-хук, смоук | [.github/workflows/cd.yml](../../.github/workflows/cd.yml) | ✅ файл готов; ⛔ нужен репозиторий на GitHub |
| Защита ветки `main` | инструкция ниже | ⛔ включаешь ты в настройках GitHub |
| План релиза и отката | [release-plan.md](../05-wbs-release/release-plan.md) | ✅ |
| DORA-метрики из данных GitHub | `python -m pm.report_metrics dora` | ⛔ появятся после 2–3 недель деплоев |

## Конвейер

```mermaid
flowchart LR
  PR[Pull request] --> L[lint-test<br/>ruff · переводы · миграции<br/>check --deploy · pytest ≥80%]
  PR --> E[e2e<br/>Playwright]
  PR --> S[security<br/>gitleaks · pip-audit OSV · Trivy fs]
  PR --> D[docker<br/>сборка · /healthz смоук<br/>Trivy image · SBOM]
  L & E & S & D --> M{merge в main}
  M --> CI2[CI на main]
  CI2 -- успех --> CD[CD: образ в GHCR :sha и :latest<br/>environment: demo → запись Deployment]
  CD --> H[деплой-хук] --> SM[смоук DEMO_URL/healthz]
```

**Почему именно так:**

- Все Actions закреплены по SHA коммита, а не по тегу. В марте 2026 скомпрометировали теги `aquasecurity/trivy-action` (CVE-2026-33634). Поэтому Trivy ставится бинарником с проверкой SHA256 — подробности в [reports/README.md](../../reports/README.md).
- `environment: demo` в CD превращает каждый деплой в запись GitHub Deployments. Это и есть сырьё для DORA, без ручного учёта.
- Dependabot ([.github/dependabot.yml](../../.github/dependabot.yml)) обновляет pip-пакеты, Actions и базовый образ. Каждое обновление проходит тот же CI.

## Защита ветки `main` (сделать после создания репозитория)

GitHub → Settings → Rules → Rulesets → New branch ruleset → Target: `main`:

- [x] Restrict deletions; [x] Block force pushes
- [x] Require a pull request before merging (одобрений: 0 — ты один; иначе 1)
- [x] Require status checks to pass: `Lint + unit/integration tests`, `E2E (Playwright, Chromium)`, `Secrets + dependency audit`, `Docker image + smoke + SBOM`
- [x] Require branches to be up to date before merging
- [x] Require linear history (squash merge — тогда 1 коммит = 1 PR = 1 элемент для throughput)

Скриншот настроек приложи сюда как `branch-protection.png`: это доказательство для ЛЗ.

## DORA: как посчитать

```bash
python -m pm.export_github ЛОГИН/campushelp
python -m pm.report_metrics dora --snapshot pm/data/github/ЛОГИН_campushelp --since 2026-12-14 --out docs/10-cicd-dora
```

| Метрика | Откуда берётся | Как считается (`pm/metrics.py`) |
|---|---|---|
| Частота деплоев | Deployments API (environment `demo`); если их нет — успешные запуски CD | деплоев в неделю |
| Lead time for changes | коммит → деплой, где он впервые оказался в проде | медиана, часы |
| Change failure rate | неуспешные деплои + issues с меткой `incident`, открытые в течение 48 ч после деплоя | доля деплоев |
| Время восстановления | от открытия до закрытия issue `incident` | медиана, часы |

**Уровни** (Elite / High / Medium / Low) зашиты в `DORA_LEVELS`. Это пороги из отчёта DORA 2024 по вторичным источникам; перед защитой сверь на [dora.dev](https://dora.dev). В отчёте 2024 у Medium CFR оказался ниже, чем у High, поэтому High и Medium по CFR объединены, а не выдуманы.

**Чтобы метрики были честными:** при каждом сбое стенда заводи issue по шаблону «Инцидент» (`.github/ISSUE_TEMPLATE/incident.yml`, метка `incident` ставится автоматически). Закрывай issue, когда сервис восстановлен, а не когда написан постмортем.

## Что уже измерено (без GitHub)

| Проверка | Результат | Источник |
|---|---|---|
| Тесты | 48 unit/integration + 49 статических стражей + 2 e2e — зелёные, покрытие 89 % | локальный прогон, [reports/README.md](../../reports/README.md) |
| pip-audit | 0 известных уязвимостей | [reports/pip-audit.txt](../../reports/pip-audit.txt) |
| Нагрузка | p95 526 мс при 200 клиентах (SQLite, локально) | [reports/load-test.md](../../reports/load-test.md) |
| Найдено и исправлено до релиза | 8 дефектов (открытый редирект, CSRF-403 в прод-режиме, seed_demo на проде и др.) | [reports/README.md](../../reports/README.md) |
