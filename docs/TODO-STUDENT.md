# Что сделать самому — сводный список

Отсортировано по срочности. Оценки времени — ориентир.

## На этой неделе (блокируют всё остальное)

| # | Что | Где | Время |
|---|---|---|---|
| 1 | Создать репозиторий на GitHub и запушить проект | корневой README, раздел «Публикация» | 15 мин |
| 2 | Включить защиту ветки `main`, сделать скриншот | [10-cicd-dora](10-cicd-dora/README.md) | 10 мин |
| 3 | Метки, вехи и issues из бэклога: `python -m pm.setup_workspace`, затем `python -m pm.backlog_to_issues` | [02-delivery-model](02-delivery-model/README.md) | 15 мин |
| 4 | Убедиться, что CI зелёный на GitHub (gitleaks запустится впервые) | вкладка Actions | 10 мин |
| 5 | Отправить запросы по зависимостям D-01, D-02, D-03, D-05 (шаблон письма есть) | [dependencies.md](05-wbs-release/dependencies.md) | 30 мин |
| 6 | Подтвердить свою ёмкость (часы в неделю) и внести сборы и сессию в календарь вех | [capacity.md](05-wbs-release/capacity.md), [milestones.csv](05-wbs-release/milestones.csv) | 20 мин |

## С людьми (курс требует реальных результатов)

| # | ЛЗ | Что | Время |
|---|---|---|---|
| 7 | 1 | 10 вакансий → частотная таблица → карта компетенций | 1,5 ч |
| 8 | 4 | 2 интервью (студент + сотрудник службы) по гайду | 1,5 ч |
| 9 | 6 | Planning poker по 10 историям (≥ 2 оценщика) | 45 мин |
| 10 | 9 | 2+ реальные недели по доске; отчёты по спринтам из `report_metrics` | 2 недели |
| 11 | 11 | UAT с другой командой, 10 сценариев, протокол | 1 ч |
| 12 | 14 | Ролевая игра со спонсором (сдвиг на 4 недели) | 30 мин |
| 13 | 15 | Симуляция собеседования, lessons learned (раздел «Личное») | 1 ч |
| 14 | 3, 8 | Подписи на уставе и SOW (хотя бы у преподавателя в роли спонсора) | — |

## Проверка фактов (то, что не удалось открыть из среды разработки)

| # | Что | Где |
|---|---|---|
| 15 | Номера статей 94-V и 230-VIII на adilet.zan.kz; действие Цифрового кодекса | [compliance-checklist.md](07-risk-security/compliance-checklist.md) |
| 16 | Цены LLM API, GPU, курс USD/KZT → `verified: true` | `ai/cost/prices.json` |
| 17 | Цены хостинга в РК (Yandex Cloud ru-kz, TTC.kz, PS Cloud) | [hosting-options.md](08-sow-sla-budget/hosting-options.md) |
| 18 | Пороги DORA 2024 на dora.dev | `pm/metrics.py::DORA_LEVELS` |
| 19 | Медианная ЗП и коэффициент налоговой нагрузки | лист «Допущения» в `financial-model.xlsx` |
| 20 | Допущения своего вуза: число студентов, сотрудников, обращений | там же; затем пересобрать `python scripts/build_financial_model.py` |

## Качество ИИ-частей

| # | Что | Где |
|---|---|---|
| 21 | Вычитка kk-перевода носителем; правки — в `locale/kk.txt`, затем `python scripts/i18n_build.py` | [translation-review-log.md](13-ai-assistant/translation-review-log.md) |
| 22 | Проверить разметку eval-набора (56 примеров), `draft` → `reviewed` | `ai/eval/dataset.jsonl` |
| 23 | Прогнать LLM на eval (Ollama локально — бесплатно) и сравнить с baseline | [12-ai-feature](12-ai-feature/README.md), раздел 5 |
| 24 | Первые 4 статус-отчёта бота: проверить каждый и заполнить журнал проверки | `docs/13-ai-assistant/verification-log.csv` |
