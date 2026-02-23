# Tusk Manager

## 1. Что это

Tusk Manager — веб-система управления задачами для командной работы.
Проект включает backend (Django + DRF + Channels) и встроенный web UI (Django templates + JS).

Система покрывает:
- workspace и роли;
- проекты, задачи, канбан;
- чаты и уведомления в реальном времени;
- отчёты и экспорт;
- AI-аналитику по задачам/команде;
- расширенную матрицу прав;
- SLA и автоматизации по задачам;
- профиль пользователя, аватар, 2FA и управление сессиями.

## 2. Основные возможности

### 2.1 Workspace и роли
- Роли: `owner`, `admin`, `member`, `viewer`.
- Гибкая матрица прав по action-кодам.
- Шаблоны прав, копирование прав между workspace, симуляция видимости роли.

### 2.2 Проекты и задачи
- Проекты с участниками и ролями.
- Задачи с приоритетом, сроком, исполнителем, статусом.
- Канбан с сохранением порядка карточек и сменой статуса drag-and-drop.
- Управление колонками канбана (добавление/деактивация/возврат).
- Чек-листы, комментарии, вложения, шаблоны задач.

### 2.3 Продвинутый таск-трекинг
- История переходов статусов (`TaskStatusHistory`).
- Зависимости задач (`TaskDependency`) + граф зависимостей и critical path.
- Эпики (`Epic`) и спринты (`Sprint`) + метрики velocity/burndown-базы.
- Типы задач (`feature`, `bug`, `tech_debt`, `refactor`, `docs`, `automation` и др.).
- Story points.
- Blocked/unblocked события (`TaskBlockEvent`).

### 2.4 SLA и автоматизации
- SLA-политики (`TaskSLAPolicy`) с порогами response/resolve и warning.
- SLA-события (`TaskSLAEvent`): warning, breach, escalation.
- Автоэскалация при нарушении SLA (например, повышение приоритета).
- Automation rules (`TaskAutomationRule`): условия + действия.
- Команды для периодического запуска проверок:
  - `run_task_automations`
  - `run_sla_checks`

### 2.5 Файлы и вложения
- Загрузка файлов в задачи.
- Версии вложений (`TaskAttachmentVersion`).
- Базовые проверки безопасности файла (тип, размер, сигнатура EICAR).
- Поддержка локального storage и S3/MinIO через `django-storages`.

### 2.6 Аналитика
- Классическая аналитика: summary/charts/search/export.
- AI-аналитика: Utility Score, breakdown по компонентам, confidence, warnings.
- Ролевые секции AI-аналитики с privacy-ограничениями.

### 2.7 Чаты и уведомления
- Личные и проектные чаты.
- WebSocket-каналы для сообщений и уведомлений.
- Уведомления по событиям задач, SLA, автоматизациям, входам в аккаунт.

### 2.8 Безопасность
- JWT аутентификация + login по username/email.
- 2FA (TOTP + backup codes).
- Управление активными сессиями пользователя.
- Login alert при новом устройстве.
- API rate-limit для чувствительных endpoint’ов (auth/chat/export).

## 3. Технологический стек

- Python 3.11+
- Django 5.1
- Django REST Framework
- Django Channels + Daphne
- PostgreSQL
- Redis (для channel layer и worker)
- JS/CSS (встроенный UI, без отдельного SPA-сборщика)
- Экспорт: `python-docx`, `openpyxl`, `matplotlib`
- Storage (опционально): `django-storages`, `boto3`

## 4. Структура backend

```text
backend/
  accounts/
  analytics/
  audit/
  chat/
  config/
  notifications/
  projects/
  reports/
  siteui/
  tasks/
  workspaces/
  manage.py
  requirements.txt
```

## 5. Требования к окружению

- Python 3.11+
- PostgreSQL 14+
- Redis (рекомендуется для production)

## 6. Локальный запуск

### 6.1 Установка зависимостей

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 6.2 Переменные окружения

Создайте `.env` из шаблона:

```bash
cp .env.example .env
```

Минимальный пример:

```env
DJANGO_SECRET_KEY=dev-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=tusk_manager
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=127.0.0.1
DB_PORT=5432
DB_SCHEMA=tusk

CORS_ALLOWED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
REDIS_URL=redis://127.0.0.1:6379/0
```

### 6.3 Инициализация БД

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 6.4 Запуск

```bash
python manage.py runserver
```

Либо через ASGI:

```bash
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

## 7. Docker

### 7.1 Сборка и запуск контейнера

```bash
docker build -t tusk-manager:latest .
docker run --rm -p 8000:8000 --env-file .env tusk-manager:latest
```

Контейнер при старте:
- ждёт БД (если включено ожидание);
- применяет миграции;
- собирает статику;
- запускает Daphne.

### 7.2 docker-compose

```bash
docker compose up --build
```

Сервисы:
- `web` — Django + Daphne;
- `worker` — channels worker/фоновые команды;
- `db` — PostgreSQL;
- `redis` — broker/cache.

Остановка:

```bash
docker compose down
```

## 8. Запуск фоновых проверок

Периодические задачи:

```bash
python manage.py run_task_automations --workspace-id <id>
python manage.py run_sla_checks --workspace-id <id>
```

Рекомендуется запускать через cron/worker scheduler.

## 9. Тесты

Тестовая конфигурация: `config.settings_test`.

Запуск всех тестов:

```bash
python manage.py test --settings=config.settings_test
```

Запуск отдельных модулей:

```bash
python manage.py test accounts.tests tasks.tests workspaces.tests reports.tests --settings=config.settings_test
```

Проверка отсутствия незакоммиченных миграций:

```bash
python manage.py makemigrations --check --dry-run --settings=config.settings_test
```

## 10. Основные UI-маршруты

- `/dashboard/`
- `/projects/`
- `/tasks/`
- `/tasks/kanban/`
- `/analytics/`
- `/analytics/ai/`
- `/messages/`
- `/notifications/`
- `/settings/`
- `/admin-panel/`

## 11. Основные API-маршруты

Префиксы:
- `/api/auth/`
- `/api/workspaces/`
- `/api/projects/`
- `/api/tasks/`
- `/api/reports/`
- `/api/ai-analytics/`
- `/api/chat/`
- `/api/notifications/`
- `/api/audit/`

### 11.1 Auth / profile / security
- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `POST /api/auth/refresh/`
- `GET/PATCH /api/auth/me/`
- `POST /api/auth/me/avatar/`
- `GET /api/auth/2fa/status/`
- `POST /api/auth/2fa/setup/`
- `POST /api/auth/2fa/enable/`
- `POST /api/auth/2fa/disable/`
- `POST /api/auth/2fa/regenerate-backup/`
- `GET /api/auth/sessions/`
- `DELETE /api/auth/sessions/<session_key>/`

### 11.2 Workspace permissions matrix
- `GET /api/workspaces/<id>/permissions/`
- `PATCH /api/workspaces/<id>/permissions/`
- `GET /api/workspaces/<id>/permissions/templates/`
- `POST /api/workspaces/<id>/permissions/apply-template/`
- `POST /api/workspaces/<id>/permissions/copy-from/`
- `POST /api/workspaces/<id>/permissions/simulate/`

### 11.3 Tasks advanced
- `GET/POST /api/tasks/epics/`
- `GET/POST /api/tasks/sprints/`
- `GET /api/tasks/sprints/<id>/metrics/`
- `GET /api/tasks/sprints/velocity/`
- `GET/POST /api/tasks/dependencies/`
- `GET /api/tasks/dependencies/graph/`
- `GET /api/tasks/status-history/`
- `GET/POST /api/tasks/blocks/`
- `GET/POST /api/tasks/sla-policies/`
- `POST /api/tasks/sla-policies/run-check/`
- `GET /api/tasks/sla-events/`
- `GET/POST /api/tasks/automation-rules/`
- `POST /api/tasks/automation-rules/run-overdue/`
- `POST /api/tasks/attachments/upload/`
- `POST /api/tasks/attachments/<id>/new-version/`
- `GET /api/tasks/attachments/<id>/preview/`

### 11.4 Analytics and export
- `GET /api/reports/summary/`
- `GET /api/reports/charts/`
- `GET /api/reports/search/`
- `GET /api/files/reports/export/`
- `GET /api/reports/export/` (совместимость)
- `GET /api/ai-analytics/?start=YYYY-MM-DD&end=YYYY-MM-DD`

## 12. AI-аналитика: формат и ограничения

Endpoint возвращает JSON в формате `tab + meta` для прямого рендера UI.

Поддерживает:
- период `start/end`;
- `role_view`;
- фильтры `workspace_id`, `project_id`, `user_id`.

Правила приватности:
- при `role_view=user` скрываются персональные score других сотрудников;
- приватные тексты комментариев не выдаются (только агрегаты/счётчики).

Если данных мало/не хватает полей:
- появляются `warnings`;
- заполняется `meta.missing_fields`;
- снижается `confidence_global`.

## 13. Локализация и тема

Поддерживаются языки:
- русский (`ru`)
- английский (`en`)

Язык синхронизируется через:
- профиль пользователя (`user.language`),
- cookie `django_language`,
- endpoint `/i18n/setlang/`.

Тема и кастомные CSS-переменные сохраняются в профиле.

## 14. Хранилище файлов (локально / S3 / MinIO)

По умолчанию используется локальный storage (`MEDIA_ROOT`).

Для S3/MinIO включите:

```env
USE_S3=1
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_STORAGE_BUCKET_NAME=...
AWS_S3_ENDPOINT_URL=http://minio:9000
AWS_S3_REGION_NAME=us-east-1
AWS_S3_ADDRESSING_STYLE=path
AWS_QUERYSTRING_AUTH=0
```

После этого `STORAGES["default"]` переключается на S3 backend.

## 15. Матрица прав: что контролируется

Примеры action-кодов:
- `workspace.members.manage`, `workspace.invites.manage`
- `workspace.roles.permissions.manage`, `workspace.role_templates.manage`
- `project.view`, `project.create`, `project.update`, `project.delete`
- `task.view`, `task.create`, `task.update`, `task.delete`, `task.move`
- `kanban.columns.manage`
- `task.epic.manage`, `task.sprint.manage`, `task.dependency.manage`
- `task.sla.manage`, `task.automation.manage`
- `task.attachment.upload`, `task.attachment.version.manage`
- `reports.view`, `reports.export`, `ai.analytics.view`
- `chat.view`, `chat.create`, `chat.message.send`
- `security.2fa.manage`, `security.sessions.manage`

UI обязан скрывать функции, если у роли нет соответствующего permission.
API дублирует ограничения серверной проверкой прав.

## 16. Кастомные страницы ошибок

Подключены обработчики:
- `400`
- `403`
- `404`
- `500`

Реализация находится в `siteui/error_views.py`.

## 17. Мониторинг и логирование

- В запросы добавляется `X-Request-ID`.
- Логи включают request id.
- Поддерживается интеграция Sentry (через env).

## 18. Частые проблемы

### 18.1 Экспорт даёт 404
Проверьте:
- URL (`/api/files/reports/export/`);
- право `reports.export`;
- query-параметры (`format`, `days`, `project_id`).

### 18.2 Язык не переключается
Проверьте:
- сохранение в `/settings/`;
- cookie `django_language`;
- жёсткое обновление страницы без кеша.

### 18.3 Не работает WebSocket
Проверьте:
- запуск ASGI/Channels;
- доступность Redis (если используется внешний layer);
- пути `/ws/notifications/` и `/ws/chats/<id>/`.

### 18.4 Ошибки миграций
Проверьте:
- переменные `DB_*`;
- существование схемы `DB_SCHEMA`;
- запуск `python manage.py migrate`.

## 19. Документация по коду

- Сводка функций/классов: `docs/CODE_SUMMARY.md`

