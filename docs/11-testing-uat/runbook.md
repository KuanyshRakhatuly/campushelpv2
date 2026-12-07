# Runbook CampusHelp

Для того, кто **не писал** этот код (контрмера R-04, bus factor = 1). Всё проверено на `docker-compose.yml` из репозитория.

## Архитектура за 30 секунд

`docker compose` описывает три сервиса:

| Сервис | Что это | Данные |
|---|---|---|
| `db` | PostgreSQL 17 | том `pgdata` |
| `web` | Django + gunicorn, порт 8000 | вложения в томе `media` |
| `uptime-kuma` | мониторинг; запускается с профилем: `docker compose --profile monitoring up -d`, далее http://localhost:3001 | том `kuma` |

**Перед продом обязательно** (в репозитории `docker-compose.yml` настроен как демо-стенд): в файле `.env` рядом с compose задать свои `DJANGO_SECRET_KEY` (≥ 50 случайных символов) и `POSTGRES_PASSWORD`. В `web` поставить `DEMO_MODE: "0"` и `DJANGO_SECURE_COOKIES: "1"`. `DJANGO_ALLOWED_HOSTS` и `DJANGO_CSRF_TRUSTED_ORIGINS` — свой домен; HTTPS — на reverse proxy (nginx / Caddy). Проверка: `docker compose exec web python manage.py check --deploy`.

Проверка живости: `GET /healthz` → `{"status":"ok"}`. Если база недоступна — 503 и `{"status":"db_unavailable"}`.

## Ежедневные операции

| Задача | Команда |
|---|---|
| Статус | `docker compose ps` и `curl -fsS https://<домен>/healthz` |
| Логи приложения | `docker compose logs --tail=200 web` |
| Бэкап БД | `docker compose exec -T db pg_dump -U campushelp -Fc campushelp > backup-$(date +%F).dump` |
| Бэкап вложений | `docker run --rm -v campushelp_media:/m -v $PWD:/b alpine tar czf /b/media-$(date +%F).tgz -C /m .` |
| Миграции после выпуска | `docker compose exec web python manage.py migrate` |
| Создать администратора | `docker compose exec web python manage.py createsuperuser` |

⚠️ `seed_demo` на проде **не запускать**: он создаёт учётки с публичным паролем и откажется работать без `DEMO_MODE=1`. `DEMO_MODE=1` ставится только на демо-стенде.

Имя тома (`campushelp_media`) зависит от имени папки проекта; проверь его командой `docker volume ls`.

## Инциденты: что делать

Сначала заведи issue по шаблону «Инцидент» (метка `incident` — для DORA), потом чини.

| Симптом | Проверка | Действие |
|---|---|---|
| `/healthz` = 503 | `docker compose ps db`, `docker compose logs db` | `docker compose restart db`; кончилось место на диске → `df -h`, почистить старые бэкапы |
| 502/504 от прокси | `docker compose ps web`, логи web | `docker compose restart web`; если падает при старте — откат образа (ниже) |
| Медленно (p95 > 800 мс) | логи, `docker stats` | проверить CPU/RAM; временно увеличить число воркеров gunicorn; завести задачу на анализ запросов |
| Массово неверные категории | статистика переадресаций | `AI_PROVIDER=baseline` в `.env` → `docker compose up -d web` |
| Студент пишет о кризисе, а обращение не у психолога | очередь `counselor` | вручную переадресовать **сразу**; сообщить психологу; инцидент высокой серьёзности; проверить CH-33 |
| Подозрение на утечку ПДн | журнал доступа (после CH-25), логи | **сообщить DPO немедленно** (A в RACI); сохранить логи; сменить пароли затронутых сотрудников; не удалять данные до решения DPO |

## Откат выпуска

`docker-compose.yml` собирает `web` из исходников (`build: .`), поэтому откат — это сборка предыдущей версии:

```bash
git log --oneline -5                 # найти последний рабочий коммит
git checkout <sha-предыдущего>
docker compose up -d --build web
curl -fsS https://<домен>/healthz
```

CD также публикует готовые образы `ghcr.io/<логин>/campushelp:<полный SHA коммита>`. Для прода быстрее разворачивать готовый образ, а не собирать его на сервере: замени в `web` строку `build: .` на `image: ghcr.io/<логин>/campushelp:<полный SHA коммита>`. Тогда откат — смена тега и `docker compose up -d web`, ≤ 10 мин (план в [release-plan.md](../05-wbs-release/release-plan.md)).

Миграция испортила данные → режим обслуживания → `pg_restore` из бэкапа, снятого **перед** выпуском:

```bash
docker compose stop web
docker compose exec -T db pg_restore -U campushelp -d campushelp --clean --if-exists < backup-YYYY-MM-DD.dump
docker compose up -d web
```

Время восстановления — по NFR-04 (RTO ≤ 4 ч). Окно потерянных данных (с момента бэкапа) сообщить пользователям.

## Ежемесячно

- [ ] Тест восстановления: развернуть бэкап на отдельной ВМ, открыть 3 обращения, записать время → протокол (NFR-04)
- [ ] Обновления Dependabot смёрджены; Trivy образа без HIGH/CRITICAL с исправлением
- [ ] Бюджет ошибок за месяц ([sla-slo.md](../08-sow-sla-budget/sla-slo.md))
