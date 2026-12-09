# TaskFlow

TaskFlow — минимальный учебный веб-сервис для управления задачами.

## Возможности
- просмотр списка задач;
- создание задачи с обязательным названием и необязательным описанием;
- редактирование названия и описания;
- изменение статуса: «Новая», «В работе», «Выполнена»;
- удаление задачи;
- проверка состояния сервиса по адресу `/health`.

В проекте предусмотрена одна роль — пользователь. Регистрация и разграничение прав в начальную версию не входят.

## Технологии
Python 3.11+, FastAPI, SQLAlchemy 2, Jinja2. Для локального запуска по умолчанию используется SQLite. Подключение PostgreSQL поддерживается через `DATABASE_URL`.

## Локальный запуск (Ubuntu/Linux)

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Откройте http://127.0.0.1:8000. Проверка состояния: http://127.0.0.1:8000/health. Остановить сервер: `Ctrl+C`.

Файл `taskflow.db` создаётся автоматически в каталоге проекта. Для подключения PostgreSQL измените `DATABASE_URL` в `.env`, например:

```dotenv
DATABASE_URL=postgresql+psycopg://taskflow:change_me@localhost:5432/taskflow
```

Замените демонстрационные реквизиты на собственные. Файл `.env` не добавляйте в Git.

## Структура

```text
TaskFlow/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── main.py
│   ├── templates/index.html
│   └── static/style.css
├── db/schema.sql
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Ручная проверка
1. Откройте главную страницу.
2. Создайте задачу «Подготовить отчёт».
3. Измените описание и статус на «В работе».
4. Перезагрузите страницу и убедитесь, что изменения сохранились.
5. Удалите задачу.
6. Проверьте `/health`: ожидается `{"status":"ok"}`.

## Границы начальной версии
Пока не реализованы авторизация, Docker/Compose, CI/CD, автоматизированный набор тестов и миграции БД. Эти части будут добавляться отдельно в соответствующих лабораторных работах.

## Непрерывная интеграция

Конфигурация TeamCity «TaskFlow Docker CI» собирает Docker-образ и проверяет Python-файлы для всех веток. Ветки dev и prod публикуются в Docker Hub alenadaa/taskflow с тегами ветки и ci-<номер сборки>.

Изменения в GitHub автоматически обнаруживаются VCS Trigger TeamCity. Для рабочей ветки feature/lab4-check выполняются сборка и проверка Python-файлов.

## Автоматизированные тесты

Используются pytest, TestClient и отдельная PostgreSQL taskflow_test.
Модульные тесты помечены unit, интеграционные — integration.
Для запуска задайте одноразовый TASKFLOW_TEST_PASSWORD и выполните:
`docker compose -p taskflow-tests-local -f compose.test.yaml run --build --rm tests`.
После запуска удалите только этот временный проект:
`docker compose -p taskflow-tests-local -f compose.test.yaml down -v`.
Не используйте рабочую БД: запуск тестов требует TASKFLOW_TEST_DB=1
и имени базы taskflow_test. Runtime-образ не содержит pytest и tests.

## Версионирование схемы (ЛР8)

Актуальная версия — 0.3.0: добавлен приоритет 0/1/2.
Схемой PostgreSQL управляет Liquibase 4.33.0: db/changelog.xml и db/migrations.
Перед запуском приложения примените миграции; автоматическое create_all отключено.
Штатные снимки pg_dump и структурные JSON хранятся в db/schema.
Тестовый Compose сам применяет миграции перед pytest в отдельной БД.
SQLFluff проверяет синтаксис PostgreSQL; scripts/check_sql.py дополнительно
запрещает опасные операции по явной политике проекта. Это ограниченная
статическая проверка, а не доказательство отсутствия всех SQL-уязвимостей.

### Автоматическая доставка схемы

Миграция003 добавляет индекс по приоритету. CI сверяет структурные каталоги
TEST/STAGE и затем STAGE/PROD, исключая служебный журнал Liquibase и данные.
Неизвестный дрейф схемы останавливает доставку. Перед Liquibase создаётся
полная архивная копия pg_dump -Fc и проверяется pg_restore --list.
После update схемы повторно сравниваются; приложение обновляется только при
совпадении. Скрипты scripts/migrate.sh и scripts/deploy.sh версионируются
вместе с SQL. PROD имеет отдельную конфигурацию TeamCity и БД.

Идентификаторы выпусков ci-<global-build-id> уникальны между конвейерами.
Проверка идентификатора использует ASCII-диапазон [0-9] в PowerShell.
Шаблон шага сверки схем сохранён в scripts/migration_step.ps1.
