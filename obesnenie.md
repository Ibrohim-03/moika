# МойкаУчёт: полная техническая документация проекта

> Документ составлен по исходному коду проекта (состояние на 01.12.2026). Исходный код, настройки и база данных при анализе не изменялись. Фактическая схема БД прочитана из `moika.db` в режиме только для чтения. Секреты (содержимое `.env`, хеши паролей, токены) в документ не включены. Номера строк указаны в формате `файл:строка`.

## Оглавление

1. [Общая информация о проекте](#1-общая-информация-о-проекте)
2. [Технологический стек](#2-технологический-стек-tech-stack)
3. [Архитектура проекта](#3-архитектура-проекта)
4. [Структура проекта](#4-структура-проекта)
5. [База данных и её архитектура](#5-база-данных-и-её-архитектура)
6. [Полный анализ функциональностей](#6-полный-анализ-функциональностей)
7. [Библиотеки, зависимости и инструменты](#7-библиотеки-зависимости-и-инструменты)
8. [Redis, кеширование и управление состоянием](#8-redis-кеширование-и-управление-состоянием)
9. [Celery и фоновые задачи](#9-celery-и-фоновые-задачи)
10. [AI, MCP и интеллектуальные функциональности](#10-ai-mcp-и-интеллектуальные-функциональности)
11. [API и Endpoints](#11-api-и-endpoints)
12. [Авторизация и безопасность](#12-авторизация-и-безопасность)
13. [Асинхронность и производительность](#13-асинхронность-и-производительность)
14. [Frontend и пользовательский интерфейс](#14-frontend-и-пользовательский-интерфейс)
15. [Сторонние интеграции](#15-сторонние-интеграции)
16. [DevOps и инфраструктура](#16-devops-и-инфраструктура)
17. [Тестирование](#17-тестирование)
18. [Анализ качества кода](#18-анализ-качества-кода)
19. [Масштабирование проекта](#19-масштабирование-проекта)
20. [Предложения по улучшению](#20-предложения-по-улучшению)
21. [Технический словарь](#21-технический-словарь)
22. [Итоговая техническая оценка](#22-итоговая-техническая-оценка)
23. [Проверка полноты и достоверности](#23-проверка-полноты-и-достоверности)

---

## 1. Общая информация о проекте

### Название и назначение

**МойкаУчёт** (`app/main.py:18`, `FastAPI(title="МойкаУчёт")`) — веб-приложение для учёта работы автомоек. Админ мойки записывает каждую помытую машину, а система сама считает выручку, долю каждого мойщика, авансы, расходы и прибыль владельца.

Приложение работает как SaaS: один сайт обслуживает несколько моек. Хозяин сайта (суперадмин) создаёт мойки и их админов, а данные каждой мойки изолированы полем `wash_id`.

### Какие проблемы решает

| Проблема без системы | Как решает МойкаУчёт |
|---|---|
| Учёт в тетради, ошибки в расчётах | Цена и процент подставляются автоматически (`app/services/records.py:22`) |
| Споры с мойщиками «сколько я помыл» | Мойщик видит свои машины и заработок с телефона (`GET /api/reports/me`) |
| Задним числом меняют записи | После закрытия смены записи удалять нельзя (`app/services/records.py:47-54`) |
| При смене цен «плывут» старые расчёты | В записи копируются название, цена и процент на момент мойки (`app/models/models.py:61-76`) |
| Авансы забываются | Авансы вычитаются из суммы «к выплате» (`app/services/reports.py:54`) |
| Непонятна чистая прибыль | Прибыль = доля админа − расходы (`app/services/reports.py:77`) |

### Основная бизнес-логика

1. Утром админ **открывает смену** («Начать день»).
2. По каждой машине админ выбирает **мойщика** и **услугу** и может ввести госномер. Создаётся запись `Record` с копией цены и процента мойщика.
3. Доля мойщика = `цена × процент / 100` (по умолчанию 60 %), доля владельца = остаток (40 %).
4. В течение дня админ может выдавать **авансы** и записывать **расходы** (химия, вода, свет).
5. Вечером админ **закрывает смену**: записи блокируются, а сервер возвращает готовый расчёт «кому сколько».
6. Есть **отчёты** за день, неделю, месяц и отдельную смену.

### Целевая аудитория

* Владельцы и администраторы небольших автомоек. Судя по демо-данным (`seed.py`), это Таджикистан: валюта «сом.», номера формата `1234 AB 01`, телефоны `+992`.
* Мойщики, которые смотрят свой заработок с телефона.
* Владелец сервиса (суперадмин), который подключает и отключает мойки, например при неоплате (`CarWash.is_active`, `app/models/models.py:15`).

### Основные модули

| Модуль | Файлы | Назначение |
|---|---|---|
| Авторизация | `app/api/auth.py`, `app/auth/*`, `app/services/auth.py` | Вход по логину и паролю, JWT, роли |
| Мойки (суперадмин) | `app/api/washes.py`, `app/services/washes.py` | Создание моек и админов, включение и отключение |
| Мойщики | `app/api/washers.py`, `app/services/washers.py` | Создание и изменение мойщиков, процент, пароль, увольнение |
| Услуги и цены | `app/api/prices.py`, `app/services/prices.py` | Прайс-лист, мягкое удаление |
| Смены | `app/api/shifts.py`, `app/services/shifts.py` | Открытие, закрытие, история |
| Записи (машины) | `app/api/records.py`, `app/services/records.py` | Учёт каждой машины |
| Авансы | `app/api/advances.py`, `app/services/advances.py` | Выдача и удаление авансов |
| Расходы | `app/api/expenses.py`, `app/services/expenses.py` | Расходы мойки |
| Отчёты | `app/api/reports.py`, `app/services/reports.py`, `app/repositories/reports.py` | Расчёт долей, авансов, прибыли |
| Frontend | `frontend/index.html`, `app.js`, `style.css` | SPA-интерфейс на чистом JavaScript |
| Демо и обслуживание | `seed.py`, `create_superadmin.py` | Демо-данные, создание суперадмина |
| Промо | `promo/*` | Скрипты рекламного видеоролика, не часть приложения |

### Роли пользователей и их возможности

Роль хранится строкой в `users.role` (`app/models/models.py:29`).

| Роль | Кто это | Возможности | Проверка в коде |
|---|---|---|---|
| `superadmin` | Хозяин сайта | Список моек со статистикой за месяц, создание мойки вместе с админом, переименование, отключение мойки, добавление, изменение и отключение админов | `require_superadmin`, `app/auth/dependencies.py:50` |
| `admin` | Администратор мойки | Смены, записи, мойщики, цены, авансы, расходы, отчёты своей мойки | `require_admin`, `app/auth/dependencies.py:40` |
| `washer` | Мойщик | Только свой заработок за сегодня и за месяц, авансы, свои машины за сегодня | любой `CurrentUser`, `app/api/reports.py:23` |

Регистрации нет (`app/api/auth.py:12`): суперадмина создаёт скрипт `create_superadmin.py`, админов создаёт суперадмин, мойщиков создаёт админ.

### Текущая степень реализации

| Функциональность | Статус |
|---|---|
| Вход, JWT, роли, мультиарендность (несколько моек) | ✅ Реализовано |
| Смены, записи, мойщики, цены, авансы, расходы | ✅ Реализовано |
| Отчёты (день, неделя, месяц, смена), личный кабинет мойщика | ✅ Реализовано |
| Панель суперадмина | ✅ Реализовано |
| Выход из системы | ⚠️ Частично: токен удаляется только на клиенте, на сервере не отзывается |
| Смена пароля самим пользователем | ❌ Отсутствует (меняет только вышестоящая роль) |
| Обновление токена (refresh token) | ❌ Отсутствует |
| Произвольный диапазон дат в отчётах, экспорт в Excel/PDF | ❌ Отсутствует |
| Редактирование записи (не удаление) | ❌ Отсутствует |
| Удаление мойки или мойщика из БД | ❌ Намеренно отсутствует, есть только отключение (`is_active`) |
| Миграции БД (Alembic) | ❌ Отсутствуют, в коде есть пометка «в production — Alembic» (`app/main.py:14`) |
| Автотесты | ❌ Отсутствуют |
| Постоянное хранение данных на Render | ❌ Диск временный, база пересоздаётся (`render.yaml:8`) |
| Файл `mn.py` | Пустой файл (0 байт), не используется |

---

## 2. Технологический стек (Tech Stack)

### Сводная таблица

Версии в столбце «Версия» взяты из `.venv` (`pip list`). В `requirements.txt` версии **не закреплены**, поэтому на Render установятся последние доступные.

| Слой | Технология | Версия (.venv) | Зачем в проекте | Где используется |
|---|---|---|---|---|
| Язык | Python | 3.15.2 | Весь backend | `app/`, скрипты |
| Язык | JavaScript (ES2020+) | — | Весь интерфейс | `frontend/app.js` |
| Язык | HTML5 / CSS3 | — | Разметка, стили, адаптивность | `frontend/index.html`, `style.css` |
| Backend-фреймворк | FastAPI | 0.165.0 | Маршруты, валидация, DI, OpenAPI | `app/main.py`, `app/api/*` |
| ASGI-ядро | Starlette | 1.10.0 (транзитивная) | Основа FastAPI, `StaticFiles` | `app/main.py:32` |
| ASGI-сервер | Uvicorn | 0.54.0 | Запуск приложения | `render.yaml:9` |
| ORM | SQLAlchemy | 2.1.9 | Модели, запросы, сессии | `app/models`, `app/repositories`, `app/db` |
| СУБД | SQLite | 3.53.4 | Хранение данных в файле `moika.db` | `app/db/database.py:4` |
| Валидация | Pydantic | 2.14.4 | Схемы запросов и ответов | `app/schemas/*` |
| Настройки | pydantic-settings | 2.16.3 | Чтение `JWT_SECRET_KEY` из `.env` | `app/auth/security.py:8-16` |
| JWT | PyJWT | 2.15.1 | Создание и проверка токенов | `app/auth/security.py:28-46` |
| Хеширование паролей | pwdlib[argon2] + argon2-cffi | 0.4.2 / 25.1.0 | Argon2-хеш паролей | `app/auth/security.py:17-25` |
| Формы | python-multipart | 0.0.34 | Разбор `application/x-www-form-urlencoded` при логине | `app/api/auth.py:16` |
| Хостинг | Render.com (Blueprint) | — | Бесплатный деплой | `render.yaml` |
| Шрифты | Google Fonts (Inter, Rubik) | — | Типографика | `frontend/index.html:10` |
| Промо (вне приложения) | Playwright, imageio-ffmpeg, edge-tts | 1.65.2 / 0.8.1 / 7.3.1 | Съёмка экранов, сборка видео, озвучка | `promo/*.py` |

Категории из промта, которых **нет в проекте** (проверено поиском по коду): Mobile Development, кеширование, очереди сообщений, фоновые задачи, WebSocket, AI и LLM, MCP, Docker, облачные хранилища файлов, тестирование, мониторинг и логирование, платёжные и прочие сторонние сервисы.

### Подробно о каждой технологии

#### Python 3.15
1. **Что это:** интерпретируемый язык общего назначения.
2. **Зачем здесь:** на нём написан весь сервер и служебные скрипты.
3. **Как работает:** современная типизация (`int | None`, `Annotated`, `Mapped[...]`) читается FastAPI, Pydantic и SQLAlchemy для построения валидации и схем.
4. **Где:** весь `app/`, `seed.py`, `create_superadmin.py`, `promo/*.py`.
5. **Взаимодействует с:** всеми backend-библиотеками.
6. **Почему оправдано:** связка FastAPI + SQLAlchemy + Pydantic даёт мало кода и строгую валидацию.
7. **Альтернативы:** Node.js (Express/NestJS), Go, PHP (Laravel).

#### FastAPI
1. **Что это:** ASGI-фреймворк для HTTP API, в котором схемы данных описываются аннотациями типов.
2. **Зачем:** маршрутизация (`APIRouter`), автоматическая валидация тел запросов через Pydantic, внедрение зависимостей (`Depends`), документация Swagger по адресу `/docs`.
3. **Как работает:** при старте FastAPI читает сигнатуры функций-обработчиков. На каждый запрос он вызывает зависимости, валидирует параметры, вызывает функцию и сериализует результат по `response_model`.
4. **Где:** `app/main.py:21-29` подключает 9 роутеров с префиксом `/api`. Зависимости `DB`, `CurrentUser`, `AdminUser`, `SuperAdmin` описаны в `app/auth/dependencies.py`.
5. **Взаимодействует с:** Pydantic (схемы), SQLAlchemy (через `get_db`), PyJWT (через `get_current_user`), Starlette (`StaticFiles`).
6. **Почему оправдано:** минимум шаблонного кода, автодокументация, строгая типизация.
7. **Альтернативы:** Django REST Framework, Flask, Litestar.

#### Starlette (транзитивная зависимость FastAPI)
FastAPI построен поверх Starlette. В проекте он используется явно один раз: `StaticFiles(directory="frontend", html=True)` (`app/main.py:32`) отдаёт `index.html`, `app.js` и `style.css` по корню сайта. Статика подключается **последней**, чтобы маршрут `/` не перехватывал `/api/...`.

#### Uvicorn
1. **Что это:** ASGI-сервер, который принимает HTTP-соединения и передаёт их приложению.
2. **Где:** `render.yaml:9`: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. **Как работает:** event loop на asyncio принимает соединения. Синхронные обработчики (`def`) FastAPI выполняет в пуле потоков AnyIO (по умолчанию до 40 потоков).
4. **Особенность:** запускается один процесс без `--workers`.
5. **Альтернативы:** Gunicorn + UvicornWorker, Hypercorn, Granian.

#### SQLAlchemy 2.x
1. **Что это:** ORM и SQL-конструктор для Python.
2. **Зачем:** модели таблиц (`app/models/models.py`), типобезопасные запросы `select()` (`app/repositories/*`), управление сессиями и транзакциями.
3. **Как работает:** `DeclarativeBase` (`app/db/database.py:12`), `Mapped[...]` и `mapped_column` описывают колонки. `sessionmaker(autoflush=False, expire_on_commit=False)` (`app/db/database.py:16`) создаёт сессии. `get_db()` открывает сессию на один запрос и закрывает её после ответа.
4. **`expire_on_commit=False`:** после `commit()` объекты не «протухают», и их можно сериализовать в ответ без лишних SELECT.
5. **Взаимодействует с:** SQLite (драйвер `sqlite3` из стандартной библиотеки), репозиториями, моделями.
6. **Альтернативы:** SQLModel, Tortoise ORM, Peewee, «сырой» SQL.

#### SQLite
1. **Что это:** встраиваемая СУБД, вся база хранится в одном файле.
2. **Где:** `DATABASE_URL = "sqlite:///./moika.db"` (`app/db/database.py:4`). Адрес задан в коде, а не через переменную окружения. `check_same_thread=False` (`:8`) разрешает использовать соединение из разных потоков пула FastAPI.
3. **Плюсы:** не нужен отдельный сервер, подходит для учёбы и одной небольшой мойки.
4. **Минусы:** в каждый момент времени возможна только одна запись в базу. Внешние ключи не проверяются, пока не включён `PRAGMA foreign_keys=ON` (в проекте он не включён). На Render файл теряется при перезапуске.
5. **Альтернативы:** PostgreSQL (рекомендуется для production), MySQL.

#### Pydantic v2 и pydantic-settings
1. **Что это:** библиотека валидации данных по аннотациям типов (ядро написано на Rust).
2. **Зачем:** входные схемы (`*In`, `*Create`, `*Update`) с ограничениями `Field(gt=0, le=...)`, `pattern`, `Literal`; выходные схемы (`*Out`) с `from_attributes=True` для чтения ORM-объектов.
3. **Пример:** `WasherCreate.username: str = Field(min_length=3, max_length=30, pattern=r"^[a-zA-Z0-9_.]+$")` (`app/schemas/washers.py:8`).
4. **pydantic-settings:** класс `Settings` (`app/auth/security.py:8`) читает `JWT_SECRET_KEY` из окружения или файла `.env`. Если ключа нет, приложение упадёт при импорте. Это правильное поведение fail-fast.
5. **Альтернативы:** marshmallow, attrs + cattrs, dataclasses + ручная проверка.

#### PyJWT
1. **Что это:** реализация JSON Web Token (RFC 7519).
2. **Где:** `create_access_token` (`app/auth/security.py:28`) подписывает `{"sub": user_id, "iat", "exp"}` алгоритмом HS256. `decode_access_token` (`:38`) проверяет подпись, срок и обязательные поля `sub` и `exp`.
3. **Альтернативы:** python-jose, authlib, серверные сессии в cookie.

#### pwdlib[argon2]
1. **Что это:** современная обёртка для хеширования паролей. `PasswordHash.recommended()` выбирает Argon2id.
2. **Где:** `app/auth/security.py:17-25`. Используется при создании пользователей, смене пароля и входе.
3. **Почему Argon2:** победитель Password Hashing Competition, требует много памяти, поэтому устойчив к перебору на GPU. Соль генерируется автоматически и хранится внутри строки хеша.
4. **Альтернативы:** passlib + bcrypt, `hashlib.scrypt`.

#### python-multipart
Без неё FastAPI не может разобрать форму `OAuth2PasswordRequestForm` в `POST /api/auth/login`. Фронтенд отправляет логин как `URLSearchParams` (`frontend/app.js:200`).

#### Frontend: HTML, CSS и чистый JavaScript
Фреймворков и сборщика нет. Один файл `app.js` (1234 строки) рисует весь интерфейс через шаблонные строки и `innerHTML`, а запросы делает через `fetch`. Подробно в [разделе 14](#14-frontend-и-пользовательский-интерфейс).

#### Render.com
PaaS-хостинг. Файл `render.yaml` описывает Python-сервис на бесплатном плане: сборку, команду запуска и переменные окружения. Подробно в [разделе 16](#16-devops-и-инфраструктура).

---

## 3. Архитектура проекта

### Тип архитектуры

* **Монолит:** один процесс, одно приложение FastAPI, которое отдаёт и API, и статику фронтенда (`app/main.py:32`).
* **Слоистая архитектура (Layered Architecture)** с явным разделением:

| Слой | Папка | Ответственность | Чего не делает |
|---|---|---|---|
| Presentation (API) | `app/api/` | HTTP: маршрут, параметры, коды ответа, выбор роли | Не содержит бизнес-логики и SQL |
| Service (бизнес-логика) | `app/services/` | Правила: «нет открытой смены → 400», «смена закрыта → нельзя удалять», расчёт долей | Не пишет SQL напрямую |
| Repository (доступ к данным) | `app/repositories/` | Запросы SQLAlchemy, `commit`, `refresh` | Не знает про HTTP |
| Domain/Model | `app/models/` | ORM-модели и вычисляемые свойства (`washer_share`) | — |
| Schemas (DTO) | `app/schemas/` | Контракты ввода и вывода API | — |
| Infrastructure | `app/db/`, `app/auth/` | Подключение к БД, JWT, хеширование, зависимости | — |

MVC, MVT и DDD в чистом виде не применяются. Это близко к Clean Architecture по направлению зависимостей (API → Service → Repository → Model), но без интерфейсов и абстракций репозиториев. Сервисы напрямую выбрасывают `fastapi.HTTPException`, то есть бизнес-слой знает про HTTP. Это осознанное упрощение, разобрано в [разделе 18](#18-анализ-качества-кода).

### Применяемые паттерны

| Паттерн | Где | Пример |
|---|---|---|
| Dependency Injection | `app/auth/dependencies.py` | `def add_record(data: RecordIn, admin: AdminUser, db: DB)`: FastAPI сам создаёт сессию и проверяет роль |
| Repository | `app/repositories/*` | `shifts_repo.get_open_shift(db, wash_id)` |
| Service Layer | `app/services/*` | `records_service.add_record(...)` |
| DTO | `app/schemas/*` | `RecordIn` и `RecordOut` |
| Multi-tenancy (общая БД, столбец-арендатор) | каждая таблица имеет `wash_id` | все запросы фильтруются `... == admin.wash_id` |
| Snapshot (денормализация на момент события) | `Record.service_name/price/percent` | цена в старых записях не меняется |
| Soft Delete | `Service.is_active`, `User.is_active`, `CarWash.is_active` | `delete_service` только скрывает услугу (`app/services/prices.py:31-35`) |
| RBAC | `require_admin`, `require_superadmin` | `AdminUser = Annotated[User, Depends(require_admin)]` |
| Unit of Work (через сессию) | `get_db()` | одна сессия на запрос |
| Guard Clause / `get_or_404` | `services/washers.py:15`, `prices.py:13`, `washes.py` | ранний выход с 404 |
| SPA | `frontend/app.js` | словарь `PAGES` и функция `go(page)` |

### Общая архитектурная диаграмма

```mermaid
flowchart LR
    subgraph Client["Браузер (телефон / ПК)"]
        UI["index.html + app.js + style.css<br/>SPA без фреймворков"]
        LS[("localStorage<br/>token, page, selWasher")]
        UI <--> LS
    end

    subgraph Server["Процесс Uvicorn (один)"]
        direction TB
        SF["StaticFiles '/'<br/>отдаёт frontend/"]
        subgraph FA["FastAPI app (app/main.py)"]
            R["Routers /api/*<br/>app/api"]
            D["Dependencies<br/>get_db, get_current_user,<br/>require_admin, require_superadmin"]
            S["Services<br/>app/services"]
            RP["Repositories<br/>app/repositories"]
            M["ORM Models<br/>app/models"]
            SC["Pydantic Schemas<br/>app/schemas"]
            SEC["security.py<br/>JWT HS256, Argon2"]
        end
        R --> D
        D --> SEC
        R --> S --> RP --> M
        R -. валидация/сериализация .-> SC
    end

    DB[("SQLite<br/>moika.db")]
    ENV[/".env / переменные окружения<br/>JWT_SECRET_KEY"/]

    UI -- "GET / (HTML, JS, CSS)" --> SF
    UI -- "fetch /api/... + Bearer JWT" --> R
    RP -- "SQLAlchemy Session" --> DB
    SEC -. читает .-> ENV
    UI -. шрифты .-> GF["Google Fonts"]
```

### Взаимодействие компонентов

* **Frontend ↔ Backend:** один домен и один порт. Фронтенд вызывает относительный путь `/api/...` (`frontend/app.js:2`), поэтому CORS не нужен и не настроен.
* **Backend ↔ БД:** синхронный движок SQLAlchemy, одна сессия на запрос (`get_db`, `app/db/database.py:19`).
* **Внутренние сервисы:** вызывают друг друга напрямую как Python-функции. Например, `services/shifts.close_shift` вызывает `services/reports.shift_report`.
* **Внешние сервисы:** со стороны backend их нет. Браузер загружает только шрифты с Google Fonts.

### Полный жизненный цикл запроса (на примере «Записать машину»)

```mermaid
sequenceDiagram
    autonumber
    actor A as Админ
    participant UI as app.js
    participant U as Uvicorn
    participant F as FastAPI router<br/>POST /api/records
    participant Dep as Dependencies
    participant Svc as records service
    participant Rep as repositories
    participant DB as SQLite

    A->>UI: Нажал кнопку услуги «Легковая»
    UI->>UI: addRecord(serviceId) — проверка, выбран ли мойщик
    UI->>U: fetch POST /api/records<br/>Authorization: Bearer JWT<br/>{"washer_id":3,"service_id":2,"car_number":"1234 ab 01"}
    U->>F: ASGI-вызов
    F->>F: Pydantic: RecordIn (car_number ≤ 20)
    F->>Dep: get_db() → Session
    F->>Dep: oauth2_scheme → токен из заголовка
    Dep->>Dep: decode_access_token (подпись, exp)
    Dep->>DB: SELECT user WHERE id=sub
    Dep->>Dep: user.is_active? wash.is_active? role=="admin"?
    F->>Svc: add_record(db, admin, data)
    Svc->>Rep: get_open_shift(wash_id)
    Rep->>DB: SELECT shifts WHERE closed_at IS NULL
    Svc->>Rep: get_washer / get_service (с фильтром wash_id)
    Svc->>Rep: create_record(... price, percent копируются ...)
    Rep->>DB: INSERT INTO records; COMMIT
    Rep-->>Svc: Record
    Svc-->>F: Record
    F->>F: RecordOut (from_attributes: washer_name, washer_share)
    F-->>UI: 201 Created JSON
    UI->>UI: toast("Записано…"), renderShift()
    UI->>U: GET /shifts/current, /washers, /prices, /records, /reports?period=shift
```

Шаги подробно:
1. **UI:** `addRecord` (`frontend/app.js:537`) вызывает `api()` (`:193`), который добавляет заголовок `Authorization` и сериализует JSON.
2. **Uvicorn** передаёт запрос в приложение. Синхронный обработчик `def add_record` выполняется в пуле потоков.
3. **Валидация:** при ошибке FastAPI сам вернёт `422` с описанием поля.
4. **Зависимости:** `get_current_user` (`app/auth/dependencies.py:17`) → `require_admin` (`:40`). Ошибки дают `401` или `403`.
5. **Сервис:** `add_record` (`app/services/records.py:22`) проверяет смену, мойщика и услугу, нормализует номер (`strip().upper()`).
6. **Репозиторий:** `create_record` (`app/repositories/records.py:33`) выполняет `add`, `commit` и `refresh`.
7. **Сериализация:** `response_model=RecordOut` читает свойства ORM-модели (`washer_name`, `washer_share`, `admin_share`).
8. **Сессия закрывается** после ответа (`with SessionLocal()` в `get_db`).
9. **UI** показывает уведомление и перерисовывает экран смены пятью GET-запросами.

---

## 4. Структура проекта

`.venv/`, `__pycache__/` и бинарные медиа в `promo/` не описываются подробно.

```text
moika/
├── app/                          # Backend-пакет (FastAPI)
│   ├── __init__.py
│   ├── main.py                   # Точка входа: создаёт FastAPI, lifespan (создание таблиц), подключает роутеры и статику
│   ├── api/                      # СЛОЙ HTTP: только маршруты, параметры и роли
│   │   ├── auth.py               #   POST /auth/login, GET /auth/me
│   │   ├── washes.py             #   /washes — панель суперадмина
│   │   ├── washers.py            #   /washers — мойщики (админ)
│   │   ├── prices.py             #   /prices — услуги и цены
│   │   ├── shifts.py             #   /shifts — открыть, закрыть, текущая, история
│   │   ├── records.py            #   /records — машины в смене
│   │   ├── advances.py           #   /advances — авансы
│   │   ├── expenses.py           #   /expenses — расходы
│   │   └── reports.py            #   /reports — отчёты; /reports/me — для мойщика
│   ├── auth/
│   │   ├── security.py           # Settings (.env), Argon2-хеширование, создание и проверка JWT
│   │   └── dependencies.py       # DI: DB, CurrentUser, AdminUser, SuperAdmin (RBAC)
│   ├── db/
│   │   └── database.py           # engine, SessionLocal, get_db, upgrade_sqlite (ручная мини-миграция)
│   ├── models/
│   │   ├── __init__.py           # Реэкспорт моделей (нужен, чтобы таблицы попали в Base.metadata)
│   │   └── models.py             # 7 ORM-моделей: CarWash, User, Service, Shift, Record, Advance, Expense
│   ├── schemas/                  # Pydantic DTO (вход: *In/*Create/*Update, выход: *Out)
│   │   ├── auth.py  washes.py  washers.py  prices.py
│   │   ├── shifts.py  records.py  advances.py  expenses.py
│   │   └── reports.py            # WasherRow, ServiceRow, DayRow, Totals, ReportOut, MyStats
│   ├── services/                 # БИЗНЕС-ЛОГИКА
│   │   ├── auth.py               #   login: проверка пароля и статуса → JWT
│   │   ├── washes.py             #   мойки и админы (суперадмин)
│   │   ├── washers.py            #   мойщики, get_or_404
│   │   ├── prices.py             #   услуги, мягкое удаление
│   │   ├── shifts.py             #   открыть/закрыть смену; при закрытии строится отчёт
│   │   ├── records.py            #   запись машины, запрет удаления в закрытой смене
│   │   ├── advances.py  expenses.py
│   │   └── reports.py            #   period_range, build_report, my_stats — ядро расчётов
│   └── repositories/             # ДОСТУП К ДАННЫМ (SQLAlchemy select/insert/commit)
│       ├── auth.py  washes.py  washers.py  prices.py  shifts.py
│       ├── records.py  advances.py  expenses.py
│       └── reports.py            #   агрегаты: COUNT, SUM, GROUP BY
├── frontend/                     # Статический SPA, отдаётся тем же сервером по адресу "/"
│   ├── index.html                # Каркас: #nav, #topbar, #app, #modal, #toast
│   ├── app.js                    # Вся логика UI: API-клиент, страницы, модальные окна, SVG-иконки
│   └── style.css                 # Стили, адаптивность (@media 1100/960/860px)
├── promo/                        # Рекламный ролик (НЕ часть приложения)
│   ├── promo.html  screens/      #   HTML-анимация и скриншоты
│   ├── capture.py                #   Playwright снимает реальные экраны (создаёт запись в БД!)
│   ├── render.py                 #   Покадровая съёмка promo.html → MP4 через ffmpeg
│   ├── music.py                  #   Синтез музыки в WAV на чистом Python
│   ├── voice.py                  #   Озвучка edge-tts и сведение
│   └── *.mp4 *.wav voice/*.mp3   #   Готовые медиафайлы
├── seed.py                       # Демо-данные: мойка, админ, 4 мойщика, 7 услуг, 21 смена
├── create_superadmin.py          # CLI: создать суперадмина или сменить ему пароль
├── mn.py                         # Пустой файл (0 байт) — мусор
├── moika.db                      # Рабочая база SQLite (в .gitignore)
├── moika_backup_20261126_1617.db # Ручная резервная копия базы
├── render.yaml                   # Blueprint для Render.com
├── requirements.txt              # Зависимости backend (без версий)
├── .env / .env.example           # JWT_SECRET_KEY (реальный .env не коммитится)
├── .gitignore                    # .env, *.db, __pycache__/, .venv/
└── obesnenie.md                  # Этот документ
```

**Почему так разложено.** Каждая сущность (`washers`, `records`, …) имеет файл с одинаковым именем в `api/`, `services/`, `repositories/` и `schemas/`. Поэтому легко найти весь код одной функции: например, «записи» живут в `api/records.py` → `services/records.py` → `repositories/records.py` → `schemas/records.py`.

**Почему `app/models/__init__.py` важен.** `app/main.py:6` делает `from app import models  # noqa: F401`. Без этого импорта классы моделей не будут зарегистрированы в `Base.metadata`, и `create_all` не создаст таблицы.

**Связи между модулями (импорты):**
* `services/records.py` использует `services/prices.py` и `services/washers.py` (`get_or_404`).
* `services/shifts.py` использует `services/reports.py` (`shift_report` при закрытии).
* `services/advances.py` использует `services/washers.py`.
* `services/washers.py` и `services/washes.py` используют `repositories/auth.py` для проверки занятости логина.
* Циклических импортов нет.

---

## 5. База данных и её архитектура

### Тип, ORM и способ взаимодействия

| Параметр | Значение |
|---|---|
| СУБД | SQLite 3.53.4 (файл `moika.db` в корне проекта) |
| Строка подключения | `sqlite:///./moika.db`, жёстко задана в `app/db/database.py:4` |
| ORM | SQLAlchemy 2.1, декларативные модели с `Mapped[...]` |
| Сессии | `SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)` (`app/db/database.py:16`) |
| Создание схемы | `Base.metadata.create_all(bind=engine)` при старте (`app/main.py:14`), также в `seed.py` и `create_superadmin.py` |
| Миграции | Alembic **нет**. Вместо него ручная функция `upgrade_sqlite()` (`app/db/database.py:24-46`) |

### Три уровня схемы: модели, миграции, фактическая база

| Уровень | Что найдено |
|---|---|
| Модели в коде | `app/models/models.py`: 7 классов |
| Миграции | Отсутствуют. `upgrade_sqlite()` выполняет две ручные «миграции»: (1) добавляет `car_washes.is_active`, если колонки нет; (2) пересоздаёт таблицу `users`, чтобы снять `NOT NULL` с `wash_id` (SQLite не умеет `ALTER COLUMN`) |
| Фактическая база `moika.db` | Прочитана в режиме только для чтения. Совпадает с моделями. Отличие: в `car_washes` колонка `is_active` стоит **последней** и имеет `DEFAULT 1` на уровне SQL. Это след миграции из `upgrade_sqlite` |

Данные в фактической базе на момент анализа: `car_washes` — 1, `users` — 7 (1 superadmin, 1 admin, 5 washer), `services` — 8, `shifts` — 23, `records` — 504, `advances` — 6, `expenses` — 11.

### ERD (Entity Relationship Diagram)

```mermaid
erDiagram
    car_washes {
        INTEGER id PK
        VARCHAR_100 name
        BOOLEAN is_active "default 1"
        DATETIME created_at
    }
    users {
        INTEGER id PK
        INTEGER wash_id FK "NULL у superadmin"
        VARCHAR_30 username UK "индекс ix_users_username"
        VARCHAR_255 hashed_password
        VARCHAR_100 full_name
        VARCHAR_10 role "superadmin|admin|washer"
        INTEGER percent "default 60"
        VARCHAR_30 phone
        BOOLEAN is_active
        DATETIME created_at
    }
    services {
        INTEGER id PK
        INTEGER wash_id FK
        VARCHAR_60 name
        INTEGER price
        VARCHAR_20 kind
        BOOLEAN is_active
    }
    shifts {
        INTEGER id PK
        INTEGER wash_id FK
        DATETIME opened_at
        DATETIME closed_at "NULL = открыта"
    }
    records {
        INTEGER id PK
        INTEGER wash_id FK
        INTEGER shift_id FK
        INTEGER washer_id FK
        INTEGER service_id FK
        VARCHAR_60 service_name "снимок"
        VARCHAR_20 service_kind "снимок"
        INTEGER price "снимок"
        INTEGER percent "снимок"
        VARCHAR_20 car_number
        DATETIME created_at
    }
    advances {
        INTEGER id PK
        INTEGER wash_id FK
        INTEGER washer_id FK
        INTEGER amount
        VARCHAR_200 note
        DATETIME created_at
    }
    expenses {
        INTEGER id PK
        INTEGER wash_id FK
        VARCHAR_100 title
        INTEGER amount
        DATETIME created_at
    }

    car_washes ||--o{ users : "сотрудники"
    car_washes ||--o{ services : "прайс"
    car_washes ||--o{ shifts : "смены"
    car_washes ||--o{ records : "машины"
    car_washes ||--o{ advances : "авансы"
    car_washes ||--o{ expenses : "расходы"
    shifts ||--o{ records : "в смене"
    users ||--o{ records : "помыл"
    services ||--o{ records : "услуга"
    users ||--o{ advances : "получил"
```

### Описание таблиц

Общее для всех таблиц:
* `id INTEGER PRIMARY KEY` — в SQLite это синоним `ROWID`, автоинкремент.
* Все `Mapped[str]` и `Mapped[int]` без `| None` получают `NOT NULL`.
* Значения по умолчанию (`default=...`) задаются **в Python**, а не в SQL (кроме `car_washes.is_active` после миграции). Если вставлять строки сырым SQL, значения по умолчанию не подставятся.
* `created_at` имеет `default=datetime.now`, то есть **локальное время сервера без часового пояса**.

#### `car_washes` — мойки (`CarWash`, `app/models/models.py:9`)

| Поле | Тип | Null | Default | Ключи | Назначение |
|---|---|---|---|---|---|
| id | INTEGER | нет | авто | PK | Идентификатор мойки |
| name | VARCHAR(100) | нет | — | — | Название |
| is_active | BOOLEAN | нет | True (и `DEFAULT 1` в SQL) | — | False — мойка отключена, никто из неё не войдёт |
| created_at | DATETIME | нет | `datetime.now` | — | Дата подключения |

Это «арендатор» (tenant). На неё ссылаются все остальные таблицы.

#### `users` — все пользователи (`User`, `app/models/models.py:19`)

| Поле | Тип | Null | Default | Ключи | Назначение |
|---|---|---|---|---|---|
| id | INTEGER | нет | авто | PK | |
| wash_id | INTEGER | **да** | — | FK → car_washes.id | Мойка; у superadmin пусто |
| username | VARCHAR(30) | нет | — | UNIQUE + INDEX `ix_users_username` | Логин, уникален на весь сайт |
| hashed_password | VARCHAR(255) | нет | — | — | Argon2-хеш |
| full_name | VARCHAR(100) | нет | — | — | Имя |
| role | VARCHAR(10) | нет | `"washer"` | — | Роль: строка, не Enum |
| percent | INTEGER | нет | 60 | — | Доля мойщика в %, у админов 0 |
| phone | VARCHAR(30) | нет | `""` | — | Телефон |
| is_active | BOOLEAN | нет | True | — | Уволен или отключён |
| created_at | DATETIME | нет | `datetime.now` | — | |

Связь `wash: Mapped[CarWash | None] = relationship()` (`:35`) используется в `get_current_user` и `login`, чтобы проверить `wash.is_active`.

**Почему одна таблица на три роли:** у всех ролей одинаковый вход по логину и паролю, а уникальность логина нужна на весь сайт. Поле `role` проще, чем три таблицы. **Enum не используется:** `role` — свободная строка, допустимые значения проверяются только в коде.

#### `services` — услуги и цены (`Service`, `:38`)

| Поле | Тип | Null | Default | Ключи | Назначение |
|---|---|---|---|---|---|
| id | INTEGER | нет | авто | PK | |
| wash_id | INTEGER | нет | — | FK → car_washes.id | |
| name | VARCHAR(60) | нет | — | — | «Легковая», «Джип» и т. п. |
| price | INTEGER | нет | — | — | Цена в целых сомони |
| kind | VARCHAR(20) | нет | `"sedan"` | — | Картинка: sedan/suv/van/truck/foam/interior (ограничено `Literal` в `app/schemas/prices.py:6`) |
| is_active | BOOLEAN | нет | True | — | Мягкое удаление |

#### `shifts` — смены (`Shift`, `:51`)

| Поле | Тип | Null | Default | Ключи | Назначение |
|---|---|---|---|---|---|
| id | INTEGER | нет | авто | PK | |
| wash_id | INTEGER | нет | — | FK → car_washes.id | |
| opened_at | DATETIME | нет | `datetime.now` | — | Начало дня |
| closed_at | DATETIME | **да** | None | — | NULL = смена открыта |

Правило «только одна открытая смена на мойку» проверяется **только в коде** (`app/services/shifts.py:19`). Ограничения в БД нет.

#### `records` — помытые машины (`Record`, `:61`)

| Поле | Тип | Null | Default | Ключи | Назначение |
|---|---|---|---|---|---|
| id | INTEGER | нет | авто | PK | |
| wash_id | INTEGER | нет | — | FK → car_washes.id | Арендатор (дублируется для быстрых фильтров) |
| shift_id | INTEGER | нет | — | FK → shifts.id | Смена |
| washer_id | INTEGER | нет | — | FK → users.id | Кто мыл |
| service_id | INTEGER | нет | — | FK → services.id | Ссылка на услугу |
| service_name | VARCHAR(60) | нет | — | — | **Снимок** названия |
| service_kind | VARCHAR(20) | нет | `"sedan"` | — | **Снимок** картинки |
| price | INTEGER | нет | — | — | **Снимок** цены |
| percent | INTEGER | нет | — | — | **Снимок** процента мойщика |
| car_number | VARCHAR(20) | нет | `""` | — | Госномер (верхний регистр) |
| created_at | DATETIME | нет | `datetime.now` | — | Время мойки |

Вычисляемые свойства (не колонки): `washer_name`, `washer_share = round(price*percent/100, 2)`, `admin_share = price − washer_share` (`:80-90`).

**Почему снимок:** если завтра цена «Легковой» станет 60 или мойщику поднимут процент, вчерашние расчёты не изменятся. Это классическая денормализация ради неизменности финансовой истории.

#### `advances` — авансы (`Advance`, `:93`)

| Поле | Тип | Null | Default | Ключи |
|---|---|---|---|---|
| id | INTEGER | нет | авто | PK |
| wash_id | INTEGER | нет | — | FK → car_washes.id |
| washer_id | INTEGER | нет | — | FK → users.id |
| amount | INTEGER | нет | — | — (1…1 000 000 в схеме) |
| note | VARCHAR(200) | нет | `""` | — |
| created_at | DATETIME | нет | `datetime.now` | — |

#### `expenses` — расходы (`Expense`, `:111`)

| Поле | Тип | Null | Default | Ключи |
|---|---|---|---|---|
| id | INTEGER | нет | авто | PK |
| wash_id | INTEGER | нет | — | FK → car_washes.id |
| title | VARCHAR(100) | нет | — | — |
| amount | INTEGER | нет | — | — (1…10 000 000 в схеме) |
| created_at | DATETIME | нет | `datetime.now` | — |

### Связи между таблицами

| Связь | Тип | Почему так |
|---|---|---|
| car_washes → users, services, shifts, records, advances, expenses | One-to-Many | Мультиарендность: всё принадлежит одной мойке |
| shifts → records | One-to-Many | В смене много машин |
| users (washer) → records | One-to-Many | Мойщик моет много машин |
| services → records | One-to-Many | Одна услуга во многих записях (только как ссылка, данные — снимок) |
| users (washer) → advances | One-to-Many | Несколько авансов у мойщика |
| users → car_washes | Many-to-One, nullable | У суперадмина мойки нет |

One-to-One и Many-to-Many в проекте нет. В ORM объявлены только однонаправленные `relationship()` без `back_populates`: `User.wash`, `Record.washer`, `Advance.washer`. Обратных коллекций (`wash.users`) нет, потому что они не нужны.

### Индексы и ограничения

| Что | Есть? |
|---|---|
| PK на всех таблицах | ✅ |
| `UNIQUE` + индекс на `users.username` | ✅ (`ix_users_username`) |
| Индексы на внешних ключах (`records.wash_id`, `shift_id`, `washer_id`) | ❌ SQLite не создаёт их автоматически |
| Индекс на `records.created_at` (фильтр по датам в отчётах) | ❌ |
| CHECK (`price > 0`, `role IN (...)`, `percent BETWEEN 0 AND 100`) | ❌ Только в Pydantic |
| Уникальность открытой смены | ❌ |
| Enum-типы | ❌ (`role`, `kind` — строки) |

### Каскадное удаление

`ondelete` и `cascade` **не настроены**. Но в API нет удаления моек, пользователей и смен, есть только отключение. Физически удаляются только `records`, `advances` и `expenses`, на которые никто не ссылается. Поэтому каскад не нужен. Услуги не удаляются физически именно потому, что на них ссылаются старые записи (`app/services/prices.py:32`).

### Целостность данных

* **Внешние ключи в SQLite не проверяются**: в проекте нет `PRAGMA foreign_keys=ON`. Например, вставить запись с несуществующим `shift_id` сырым SQL получится. Через API это невозможно, потому что сервисы сначала проверяют объекты (`get_or_404`).
* **Изоляция арендаторов** обеспечивается фильтром `wash_id` в каждом запросе репозитория, например `get_record(db, wash_id, record_id)` (`app/repositories/records.py:29-30`). Даже зная чужой `id`, админ получит 404.
* **Дублирование:** от повторного логина защищает UNIQUE. От двойного клика «записать машину» защиты нет: будет две записи. Фронтенд блокирует кнопку классом `busy` (`frontend/app.js:540`), но сервер этого не гарантирует.

### Транзакции и блокировки

* Каждая операция записи — одна транзакция: `db.add(...)` → `db.commit()` в репозитории.
* Самая сложная транзакция — `create_wash_with_admin` (`app/repositories/washes.py:45-57`): `flush()` получает `wash.id`, затем добавляется админ, затем общий `commit()`. Мойка и админ создаются атомарно.
* Явных блокировок (`SELECT ... FOR UPDATE`) нет. SQLite блокирует **всю базу** на время записи. Для нескольких параллельных админов этого достаточно.
* **Гонка:** два одновременных `POST /shifts/open` могут оба увидеть «смены нет» и создать две открытые смены. После этого `get_open_shift` (`db.scalar`) будет возвращать первую попавшуюся.
* **Гонка логинов:** два одновременных создания с одним логином. Второй упадёт на UNIQUE с `IntegrityError`, и клиент получит 500 вместо 409.

### Сложные запросы (`app/repositories/reports.py`)

```python
# by_washer: сколько машин, сумма и сумма(цена×процент) по каждому мойщику
select(Record.washer_id, func.count(Record.id), func.sum(Record.price),
       func.sum(Record.price * Record.percent)).group_by(Record.washer_id)
```
* Деньги мойщика считаются как `SUM(price*percent)/100` **один раз**, а не суммой округлённых долей. Так нет накопления ошибок округления.
* `_where()` (`:10-15`) — общий фильтр: по `shift_id`, если задана смена, иначе по диапазону `created_at`.
* `by_day` использует `func.date(Record.created_at)`. Это функция SQLite `date()`. В PostgreSQL тоже есть `date()`, но лучше `cast(..., Date)`.
* `list_shifts_with_totals` (`app/repositories/shifts.py:31-45`) — `LEFT OUTER JOIN` + `GROUP BY`, чтобы показать и смены без машин (`COALESCE(SUM, 0)`).
* `totals_since` и `washers_count` (`app/repositories/washes.py:25-42`) — агрегаты по всем мойкам сразу для панели суперадмина. Это один запрос на все мойки, без N+1.

### Проблема N+1

Проект её осознанно избегает:
* `list_by_shift` и `list_by_washer` используют `options(joinedload(Record.washer))`. Без этого `RecordOut.washer_name` делал бы отдельный SELECT на каждую запись.
* `list_advances` — `joinedload(Advance.washer)`.
* В панели суперадмина админы собираются одним запросом `list_admins` и группируются в Python (`app/services/washes.py`).

Остаточный N+1: `create_record` и `create_advance` возвращают объект, и `washer_name` догружается отдельным SELECT. Это один лишний запрос на одну операцию, некритично.

### Потенциальные проблемы структуры базы

1. Нет индексов на `records(wash_id, created_at)` и `records(shift_id)`. При десятках тысяч записей отчёты будут сканировать всю таблицу.
2. Даты без часового пояса (`datetime.now`). Подробно в [разделе 18](#18-анализ-качества-кода).
3. Деньги хранятся как `INTEGER` (целые сомони), без дирамов. Если появятся копейки, понадобится `NUMERIC` или хранение в минимальных единицах.
4. `role` — строка без CHECK.
5. Нет ограничения «одна открытая смена на мойку». В PostgreSQL это решается частичным уникальным индексом `UNIQUE (wash_id) WHERE closed_at IS NULL`, в SQLite такой индекс тоже поддерживается.
6. Ручная миграция `upgrade_sqlite` подменяет текст DDL через `str.replace` (`app/db/database.py:38-40`). Это хрупкий подход.

---

## 6. Полный анализ функциональностей

Общие факты для всех функциональностей:
* **Фоновых процессов нет**: всё выполняется синхронно в рамках HTTP-запроса.
* **Уведомлений (email, SMS, push, Telegram) нет**. «Уведомление» здесь означает только всплывающий `toast()` в интерфейсе (`frontend/app.js:268`).
* Ошибки бизнес-логики выбрасываются как `HTTPException(код, "текст по-русски")`. Фронтенд показывает поле `detail` в toast (`frontend/app.js:210-213`).
* Ошибки валидации возвращаются с кодом `422` (генерирует FastAPI). Фронтенд показывает «Проверьте поле: <имя>».

### 6.1. Вход в систему

| Аспект | Описание |
|---|---|
| Назначение | Получить JWT по логину и паролю |
| Кто | Все роли |
| UI | Форма `renderAuthForm` → `submitAuth` (`frontend/app.js:347-377`) |
| API | `POST /api/auth/login` (form-data `username`, `password`) |
| Цепочка | `api/auth.login` → `services/auth.login` (`app/services/auth.py:8`) → `repositories/auth.get_user_by_username` → `security.verify_password` → `security.create_access_token` |
| Таблицы | `users` (чтение), `car_washes` (через `user.wash`) |
| Данные | Ничего не создаётся в БД. Токен сохраняется в `localStorage["token"]` |
| Проверки | Пользователь существует и пароль верен → иначе 401 «Неверный логин или пароль». `is_active` → иначе 403 «Аккаунт отключён». Мойка активна → иначе 403 «Мойка отключена…» |
| Ограничения | Нет ограничения числа попыток. Нет «запомнить меня» и refresh. Срок токена 7 дней |

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant JS as app.js
    participant API as POST /api/auth/login
    participant S as services/auth.login
    participant DB as SQLite
    U->>JS: логин + пароль
    JS->>API: x-www-form-urlencoded
    API->>S: login(db, username, password)
    S->>DB: SELECT * FROM users WHERE username=?
    alt не найден или пароль неверный
        S-->>JS: 401 «Неверный логин или пароль»
    else аккаунт или мойка отключены
        S-->>JS: 403
    else ок
        S->>S: create_access_token(user.id) — HS256, exp = +7 дней
        S-->>JS: {"access_token": "...", "token_type": "bearer"}
        JS->>JS: localStorage.setItem("token")
        JS->>API: GET /api/auth/me → роль → нужная стартовая страница
    end
```

### 6.2. Определение текущего пользователя и стартовой страницы

| Аспект | Описание |
|---|---|
| API | `GET /api/auth/me` → `MeOut {id, username, full_name, role, percent, wash: {id, name} | null}` |
| Логика UI | `start()` (`frontend/app.js:1218`): нет токена → форма входа. Есть → `/auth/me` → `renderShell()` (меню по роли из `ROLE_PAGES`) → `superadmin` → «Мойки», `admin` → сохранённая страница или «Смена», `washer` → «Мой заработок» |
| Ошибки | 401 → `logout()`. 403 (мойка отключена) → форма входа + toast с причиной |

### 6.3. Панель суперадмина: мойки и админы

| Операция | API | Сервис | Что делает |
|---|---|---|---|
| Список моек | `GET /api/washes` | `washes.list_washes` | Мойки + админы + число активных мойщиков + машины и выручка с 1-го числа месяца. Это 4 запроса на всю панель, независимо от числа моек |
| Создать мойку | `POST /api/washes` | `washes.create_wash` | Проверяет уникальность логина (409) и атомарно создаёт `CarWash` + `User(role="admin")` |
| Изменить мойку | `PATCH /api/washes/{id}` | `washes.update_wash` | Меняет `name` и/или `is_active`. `is_active=false` блокирует вход и **все текущие токены** пользователей мойки (проверка в `get_current_user`) |
| Добавить админа | `POST /api/washes/{id}/admins` | `washes.add_admin` | Второй и последующие админы мойки |
| Изменить админа | `PATCH /api/washes/admins/{id}` | `washes.update_admin` | Имя, пароль (перехешируется), `is_active` |

* **Таблицы:** `car_washes`, `users`, `records` (агрегаты).
* **UI:** `renderWashes`, `washCreateModal`, `adminAddModal` и др. (`frontend/app.js:1016-1215`). Пароль можно сгенерировать (`makePassword`, `:1067`). После создания UI показывает карточку с логином и паролем и кнопкой «Скопировать» (`showCredentials`, `navigator.clipboard`).
* **Валидация:** пароль админа от 6 символов, логин — `^[a-zA-Z0-9_.]+$`, 3–30 символов.
* **Ограничения:** удалить мойку нельзя. Суперадмин не может создать другого суперадмина через API, только скриптом.

### 6.4. Управление мойщиками

| Операция | API | Логика |
|---|---|---|
| Список | `GET /api/washers` | Мойщики своей мойки, сначала активные, затем по имени (`app/repositories/washers.py:7-13`) |
| Создать | `POST /api/washers` | Логин свободен → иначе 409. Пароль хешируется. `role="washer"`, `wash_id` берётся из админа, а не из запроса |
| Изменить | `PATCH /api/washers/{id}` | Частичное обновление (`exclude_unset=True`). Пароль отдельно хешируется. `is_active=false` — «уволить» |

* **Таблица:** `users`.
* **Пограничные случаи:** изменение процента **не влияет** на уже сделанные записи (снимок `percent`). Уволенный мойщик с данными за период остаётся в отчёте. Без данных он скрывается (`app/services/reports.py:42-43`). Записать машину на отключённого мойщика нельзя (400).
* **UI:** `renderWashers`, `washerModal`, `saveWasher` (`frontend/app.js:739-826`). На карточке показан заработок мойщика за месяц из `/reports?period=month`.
* **Валидация:** пароль мойщика от 4 символов (слабее, чем у админа), процент 0–100.

### 6.5. Услуги и цены

| Операция | API | Логика |
|---|---|---|
| Список | `GET /api/prices` | Активные услуги мойки по возрастанию цены. Доступно любой роли |
| Создать | `POST /api/prices` | `name` 2–60, `price` 1–100 000, `kind` из 6 значений |
| Изменить | `PATCH /api/prices/{id}` | Частичное обновление. Старые записи не меняются |
| Удалить | `DELETE /api/prices/{id}` | **Мягкое удаление**: `is_active=False` (`app/services/prices.py:31-35`) |

* **Почему мягкое удаление:** `records.service_id` ссылается на услугу. Физическое удаление сломало бы ссылку.
* **Ограничение:** скрытую услугу нельзя восстановить через API (`get_or_404` её не находит).

### 6.6. Открытие смены («Начать день»)

* **API:** `POST /api/shifts/open` → `201 ShiftOut`.
* **Логика:** `app/services/shifts.py:17-21`: если открытая смена уже есть → 400 «Смена уже открыта». Иначе `INSERT shifts(wash_id, opened_at=now)`.
* **UI:** при отсутствии смены `renderShift` вызывает `renderNoShift`, где показаны приветствие и кнопка «Начать день» (`frontend/app.js:571-602`).
* **Пограничный случай:** гонка при двойном нажатии (см. раздел 5).

### 6.7. Запись машины (ключевая функция)

| Аспект | Описание |
|---|---|
| UI | Экран «Смена»: чипы мойщиков (выбранный запоминается в `localStorage["selWasher"]`), поле госномера, сетка кнопок услуг. Одно нажатие на услугу создаёт запись |
| API | `POST /api/records {washer_id, service_id, car_number}` → `201 RecordOut` |
| Сервис | `app/services/records.py:22-44` |
| Таблицы | Чтение: `shifts`, `users`, `services`. Запись: `records` |

```mermaid
flowchart TD
    A[POST /api/records] --> B{Pydantic RecordIn ок?}
    B -- нет --> E422[422]
    B -- да --> C{токен валиден, роль admin?}
    C -- нет --> E401[401/403]
    C -- да --> D{есть открытая смена?}
    D -- нет --> E400a["400 «Сначала начните день»"]
    D -- да --> F{мойщик своей мойки?}
    F -- нет --> E404a["404 «Мойщик не найден»"]
    F -- да --> G{мойщик активен?}
    G -- нет --> E400b["400 «Этот мойщик отключён»"]
    G -- да --> H{услуга своей мойки и активна?}
    H -- нет --> E404b["404 «Услуга не найдена»"]
    H -- да --> I["INSERT records:<br/>service_name, kind, price ← услуга<br/>percent ← мойщик<br/>car_number ← strip().upper()"]
    I --> J[201 RecordOut]
```

Реальный код (`app/services/records.py:35-44`):
```python
return records_repo.create_record(
    db,
    wash_id=admin.wash_id,
    shift_id=shift.id,
    washer_id=washer.id,
    service_id=service.id,
    service_name=service.name,
    service_kind=service.kind,
    price=service.price,
    percent=washer.percent,
    car_number=data.car_number.strip().upper(),
)
```

Ограничения: номер машины не проверяется по формату (только длина ≤ 20). Нет защиты от дублей на сервере. Цену конкретной машины изменить нельзя (скидка невозможна).

### 6.8. Удаление записи

* **API:** `DELETE /api/records/{id}` → 204.
* **Логика** (`app/services/records.py:47-54`): запись своей мойки → иначе 404. Смена записи закрыта → 400 «Смена закрыта — записи менять нельзя». Иначе запись физически удаляется.
* **UI:** кнопка корзины в списке машин открытой смены, перед удалением показывается окно подтверждения `confirmBox`.
* **Зачем запрет:** «так не будет споров» (текст в `frontend/app.js:605`). Закрытая смена — финансовый документ.

### 6.9. Закрытие смены и расчёт

* **API:** `POST /api/shifts/close` → `ReportOut`.
* **Логика** (`app/services/shifts.py:24-31`): найти открытую смену (иначе 400) → `closed_at = now` → `commit` → `reports_service.shift_report` возвращает расчёт.

```mermaid
sequenceDiagram
    actor A as Админ
    participant JS as app.js (askCloseShift)
    participant API as POST /shifts/close
    participant SS as services/shifts
    participant RS as services/reports
    participant RR as repositories/reports
    participant DB as SQLite
    A->>JS: «Закрыть день» → подтверждение
    JS->>API: POST
    API->>SS: close_shift(db, admin)
    SS->>DB: SELECT открытую смену
    SS->>DB: UPDATE shifts SET closed_at=now; COMMIT
    SS->>RS: shift_report(db, wash_id, shift)
    RS->>RR: advances_by_washer(opened_at..closed_at)
    RS->>RR: by_washer(shift_id)
    RS->>DB: list_washers
    RS->>RR: by_service, by_day, expenses_sum
    RS-->>API: ReportOut (washers, services, days, totals)
    API-->>JS: JSON
    JS->>A: модальное окно «Смена закрыта» + таблица «кому сколько»
```

**Алгоритм `build_report`** (`app/services/reports.py:28-82`):
```mermaid
flowchart TD
    S[start, end, shift_id] --> A1["advances = SUM(amount) по мойщикам за [start, end)"]
    A1 --> A2["sums = COUNT, SUM(price), SUM(price*percent) по мойщикам<br/>(по shift_id или по датам)"]
    A2 --> L{для каждого мойщика мойки}
    L --> C1{уволен и нет машин и авансов?}
    C1 -- да --> SKIP[пропустить]
    C1 -- нет --> ROW["WasherRow:<br/>washer_share = SUM(price*percent)/100<br/>admin_share = total − washer_share<br/>to_pay = washer_share − advances"]
    ROW --> SORT[сортировка по total ↓]
    SORT --> SV[by_service, by_day]
    SV --> EX["expenses = SUM(expenses) за [start, end)"]
    EX --> T["Totals: profit = Σ admin_share − expenses"]
```

**Важно:** в отчёте по смене машины фильтруются по `shift_id`, а авансы и расходы — по времени `opened_at…closed_at`. Аванс, выданный после закрытия смены, попадёт в отчёт другого периода.

### 6.10. История смен и отчёт по прошлой смене

* `GET /api/shifts`: последние 30 смен с числом машин и выручкой (`LEFT JOIN`).
* `GET /api/reports?period=shift&shift_id=N`: отчёт по любой своей смене. Без `shift_id` — по текущей открытой.
* **UI:** страница «Отчёты» → список смен → `openShiftReport(id)` (`frontend/app.js:661`).

### 6.11. Отчёты за период

* `GET /api/reports?period=day|week|month`.
* Периоды (`period_range`, `app/services/reports.py:15-25`): `day` — с 00:00 сегодня; `week` — последние 7 дней включая сегодня; `month` — с 1-го числа. Конец всегда завтра в 00:00.
* **UI:** `renderReports` (`frontend/app.js:672`): переключатель периода, карточки итогов, столбчатая диаграмма по дням (`dayBars`, чистые HTML и CSS), рейтинг услуг, таблица «кому сколько» (`calcTable`).
* **Ограничение:** произвольного диапазона дат и сравнения с прошлым периодом нет. Значение `period` вне списка отклоняется с 422 (`Literal`).

### 6.12. Авансы

* `GET /api/advances` — последние 100. `POST /api/advances {washer_id, amount 1..1 000 000, note ≤ 200}`. `DELETE /api/advances/{id}`.
* Мойщик проверяется через `washers_service.get_or_404`, поэтому аванс чужому мойщику невозможен. Проверки «мойщик активен» **нет**, то есть аванс уволенному выдать можно.
* Удалить аванс можно в любое время, даже за закрытую смену. В отличие от записей, авансы не блокируются.
* **UI:** страница «Финансы» (`renderFinance`, `frontend/app.js:828`).

### 6.13. Расходы

* `GET /api/expenses` — последние 100. `POST /api/expenses {title 2..100, amount 1..10 000 000}`. `DELETE /api/expenses/{id}`.
* В UI есть быстрые кнопки-шаблоны названий (`frontend/app.js:866`).
* Расходы уменьшают `profit` в отчётах. Удалять их можно без ограничений по времени.

### 6.14. Кабинет мойщика

* `GET /api/reports/me` → `MyStats` (`app/services/reports.py:104-125`): сегодня (машины, сумма, заработок), месяц (то же), авансы за месяц, «к выплате за месяц», список своих машин за сегодня, открыта ли смена.
* Данные фильтруются только по `washer_id = текущий пользователь`, поэтому мойщик технически не может увидеть чужие данные.
* **Пограничный случай:** эндпоинт доступен любой роли. Для админа или суперадмина он вернёт нули: это безопасно, но бессмысленно.
* **UI:** `renderMe` (`frontend/app.js:987`).

### 6.15. Служебные скрипты

| Скрипт | Что делает | Важно |
|---|---|---|
| `create_superadmin.py ЛОГИН ПАРОЛЬ` | Создаёт суперадмина или меняет ему пароль. Пароль минимум 8 символов. Если логин занят не суперадмином — ошибка | Пароль передаётся аргументом командной строки (виден в истории shell и списке процессов) |
| `seed.py` | Если пользователя `admin` нет, создаёт демо-мойку, админа, 4 мойщиков, 7 услуг, 21 закрытую смену с машинами, авансами, расходами и открытую смену «сегодня». `random.seed(7)` делает данные повторяемыми | Логины и пароли демо-учёток записаны в docstring `seed.py`. На Render запускается **при каждом старте** |
| `upgrade_sqlite()` | Автоматически при старте приложения подгоняет старую базу под новые модели | См. раздел 5 |
| `promo/*` | Генерация рекламного ролика (Playwright, ffmpeg, edge-tts) | `capture.py` **создаёт реальную запись** в базе сайта, на который его направили. Запускать только на демо-копии (так написано в самом скрипте) |

---

## 7. Библиотеки, зависимости и инструменты

### Изученные файлы конфигурации

| Файл | Есть? | Содержимое |
|---|---|---|
| `requirements.txt` | ✅ | `fastapi`, `uvicorn`, `sqlalchemy>=2`, `pydantic>=2`, `pydantic-settings`, `pyjwt`, `pwdlib[argon2]`, `python-multipart` |
| `pyproject.toml`, `poetry.lock`, `uv.lock` | ❌ | — |
| `package.json`, `package-lock.json` | ❌ | Фронтенд без npm |
| `Dockerfile`, `docker-compose.yml` | ❌ | — |
| `render.yaml` | ✅ | Деплой на Render (раздел 16) |
| `.env.example` | ✅ | Одна переменная `JWT_SECRET_KEY` |
| `.gitignore` | ✅ | `.env`, `*.db`, `__pycache__/`, `.venv/` |

### Классификация зависимостей

| Пакет | Категория | Где реально используется |
|---|---|---|
| fastapi | Прямая, используется | `app/main.py`, `app/api/*`, `app/auth/dependencies.py`, сервисы (`HTTPException`) |
| uvicorn | Прямая, используется | Только команда запуска (`render.yaml:9`), в коде не импортируется |
| sqlalchemy | Прямая, используется | `app/db`, `app/models`, `app/repositories`, скрипты |
| pydantic | Прямая, используется | `app/schemas/*` |
| pydantic-settings | Прямая, используется | `app/auth/security.py:5` |
| pyjwt | Прямая, используется | `app/auth/security.py:3`, `app/auth/dependencies.py:4` |
| pwdlib[argon2] | Прямая, используется | `app/auth/security.py:4` |
| python-multipart | Прямая, используется неявно | Нужна FastAPI для `OAuth2PasswordRequestForm` |
| starlette, anyio, h11, click, annotated-types, pydantic_core, typing_extensions, typing-inspection, annotated-doc | Транзитивные | Зависимости FastAPI, Pydantic и Uvicorn |
| argon2-cffi, argon2-cffi-bindings, cffi, pycparser | Транзитивные | Бэкенд Argon2 для pwdlib |
| greenlet | Транзитивная | Ставится вместе с SQLAlchemy (нужна для async-режима, здесь не используется) |
| python-dotenv | Транзитивная | Нужна pydantic-settings для чтения `.env` |
| playwright, imageio-ffmpeg, edge-tts, aiohttp (+ aiosignal, frozenlist, multidict, yarl, propcache, aiohappyeyeballs, attrs) | Установлены в `.venv`, **нет в requirements.txt** | Только `promo/*.py`. На Render не устанавливаются |
| certifi, idna | Транзитивные | HTTP-зависимости edge-tts/aiohttp |
| opentelemetry-api, tabulate | Установлены, **в коде проекта не используются** | Поиск по `app/`, `promo/` и скриптам не дал совпадений. Вероятно, транзитивные от инструментов разработки |

### Разбор значимых библиотек на примерах из проекта

#### FastAPI: DI и RBAC через `Annotated`
```python
# app/auth/dependencies.py:14,36,46
DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_admin)]

# app/api/records.py:15-17
@router.post("", response_model=RecordOut, status_code=201)
def add_record(data: RecordIn, admin: AdminUser, db: DB):
    return records_service.add_record(db, admin, data)
```
**Проблема, которую это решает:** проверка токена и роли не дублируется в каждом обработчике, достаточно указать тип параметра.

#### SQLAlchemy 2.0: стиль `select()`
```python
# app/repositories/shifts.py:7-10
def get_open_shift(db: Session, wash_id: int) -> Shift | None:
    return db.scalar(
        select(Shift).where(Shift.wash_id == wash_id, Shift.closed_at.is_(None))
    )
```
Параметры передаются связанными переменными (bind parameters), поэтому SQL-инъекция невозможна.

#### Pydantic: частичное обновление
```python
# app/services/washers.py:30-37
changes = data.model_dump(exclude_unset=True, exclude={"password"})
for key, value in changes.items():
    setattr(washer, key, value)
if data.password:
    washer.hashed_password = hash_password(data.password)
```
`exclude_unset=True` берёт только поля, которые клиент реально прислал. Так работает PATCH.

#### pydantic-settings
```python
# app/auth/security.py:8-16
class Settings(BaseSettings):
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    model_config = SettingsConfigDict(env_file=".env")
```
Порядок источников: переменные окружения → `.env`. На Render значение приходит из переменной, сгенерированной Blueprint (`generateValue: true`).

### Технологии из списка промта: статус

| Группа | Технология | Статус в проекте |
|---|---|---|
| Backend | FastAPI, SQLAlchemy, Pydantic, Uvicorn | ✅ Используются |
| Backend | Django, Flask, Gunicorn, HTTPX | ❌ Нет |
| Backend | Alembic | ❌ Нет (есть упоминание в комментарии `app/main.py:14`) |
| Backend | Asyncio | ⚠️ Только косвенно: Uvicorn и FastAPI работают на event loop, а `lifespan` объявлен `async` (`app/main.py:11`). Все обработчики синхронные. В `promo/voice.py` используется `asyncio` для edge-tts |
| Инфраструктура | Redis, Celery, Celery Beat, RabbitMQ, Kafka, APScheduler | ❌ Нет |
| Инфраструктура | Docker, Nginx | ❌ Нет |
| Инфраструктура | WebSocket | ❌ Нет. Обновление данных только по действию пользователя |
| AI | OpenAI, LLM, MCP, LangChain, LangGraph, RAG, Embeddings, Vector DB, Agents, Tool Calling | ❌ Нет (единственная «нейросеть» — голос edge-tts в промо-скрипте) |
| Frontend | React, Next.js, TypeScript, Axios, TanStack Query, Redux, Zustand, Tailwind | ❌ Нет. Чистый JavaScript + `fetch` + собственный CSS |
| Frontend | JavaScript | ✅ |

---

## 8. Redis, кеширование и управление состоянием

**Redis в проекте не используется**: его нет ни в зависимостях, ни в коде, ни в `render.yaml`.

### Что используется вместо этого

| Задача | Как решено сейчас |
|---|---|
| Сессии | Сессий на сервере нет: аутентификация stateless через JWT |
| Кеширование данных | Не используется. Каждый запрос идёт в SQLite. Отчёты пересчитываются при каждом открытии страницы |
| Rate limiting | Отсутствует |
| Брокер сообщений | Отсутствует |
| Состояние на клиенте | Глобальные переменные `app.js` (`me`, `page`, `washers`, `services`, `reportPeriod`) и `localStorage` (`token`, `page`, `selWasher`) |
| Кеширование статики | Браузерный кеш. Версия в URL (`style.css?v=2`, `app.js?v=2`, `frontend/index.html:11-12`) сбрасывает кеш после изменений |

### Нужен ли Redis

Для текущего масштаба (одна или несколько моек, единицы запросов в минуту) — **нет**. Он понадобится, если:
* появится несколько процессов или серверов, и потребуется общий rate limiting для `/auth/login` (например, `slowapi` + Redis);
* понадобится отзыв токенов (чёрный список `jti` с TTL, равным остатку жизни токена);
* отчёт по месяцу станет тяжёлым. Тогда его можно кешировать с ключом `report:{wash_id}:{period}:{date}` и сбрасывать при создании или удалении записи, аванса или расхода.

Сейчас недоступность Redis ни на что не влияет, потому что его нет.

---

## 9. Celery и фоновые задачи

**Celery, Celery Beat, брокер и result backend в проекте отсутствуют.** Фоновых и периодических задач нет. `fastapi.BackgroundTasks` тоже не используется.

Все операции, включая расчёт отчёта при закрытии смены, выполняются **синхронно внутри HTTP-запроса**. Для текущего объёма это нормально: отчёт считается несколькими агрегирующими SQL-запросами за миллисекунды.

### Кандидаты в фоновые задачи (если понадобятся)

| Задача | Тип | Зачем |
|---|---|---|
| Ежедневный бэкап `moika.db` или дамп PostgreSQL | Периодическая (Beat/cron) | Сейчас бэкап делается вручную (`moika_backup_20261126_1617.db`) |
| Автозакрытие забытой смены в 23:59 | Периодическая | Если админ забыл закрыть день |
| Отправка итогов смены владельцу в Telegram | Событийная | Интеграции сейчас нет |
| Генерация PDF или Excel отчёта за месяц | Событийная, долгая | Экспорта сейчас нет |

Как выглядел бы жизненный цикл такой задачи (**теоретическая схема, в проекте не реализована**):
```mermaid
sequenceDiagram
    participant API as FastAPI
    participant B as Broker (Redis)
    participant W as Celery Worker
    participant DB as База
    participant TG as Telegram API
    API->>B: send_shift_summary.delay(shift_id)
    API-->>API: сразу 200 клиенту
    W->>B: забрать задачу
    W->>DB: построить отчёт
    W->>TG: sendMessage
    alt ошибка сети
        W->>B: retry через 60 с (max_retries=3)
    end
    W->>B: результат / статус
```

---

## 10. AI, MCP и интеллектуальные функциональности

**В приложении МойкаУчёт нет AI-функциональности.** Не используются:
* LLM-провайдеры (OpenAI, Anthropic и др.), промпты, обработка ответов моделей;
* AI-агенты, Tool/Function Calling, память агентов;
* RAG, эмбеддинги, векторные базы, семантический поиск;
* MCP (Model Context Protocol): нет ни MCP-серверов, ни MCP-клиентов.

Единственная нейросетевая технология в репозитории — **edge-tts** в `promo/voice.py`. Это бесплатный синтез речи (голос `ru-RU-DmitryNeural`) для озвучки рекламного ролика. Скрипт вызывается вручную разработчиком, в работающем сайте он не участвует, ключи API ему не нужны.

### Справка: что такое MCP (для понимания, в проекте не используется)

MCP — открытый протокол, по которому AI-приложение (**Host**, например Claude Desktop или IDE) через встроенный **Client** подключается к **Server**. Сервер предоставляет модели:
* **Tools** — действия (например, «получить отчёт за смену»);
* **Resources** — данные для чтения;
* **Prompts** — готовые шаблоны.

Транспорт — `stdio` (локальный процесс) или HTTP (Streamable HTTP).

### Возможные AI-функции для этого проекта (идеи, не реализованы)

| Идея | Как | Риски |
|---|---|---|
| MCP-сервер «МойкаУчёт» для владельца | Tools: `get_report(period)`, `list_shifts()`, только чтение, через тот же сервисный слой | Нельзя давать модели права записи без подтверждения. Изоляция `wash_id` обязательна |
| Распознавание госномера с фото | OCR (локально) или vision-модель | Стоимость, приватность номеров |
| Текстовая сводка дня («сегодня 24 машины, на 15 % больше среднего») | LLM по агрегатам из `build_report`, без персональных данных | Стоимость и ошибки модели. Цифры нужно брать из SQL, а не из модели |

```mermaid
flowchart LR
    H["AI Host<br/>(Claude Desktop)"] --> C[MCP Client]
    C -- stdio/HTTP --> S["MCP Server moika<br/>(гипотетический)"]
    S --> SV[app/services/reports.py]
    SV --> DB[(БД)]
```

---

## 11. API и Endpoints

### Общие принципы

| Аспект | Как устроено |
|---|---|
| Базовый путь | `/api` (`app/main.py:21-29`) |
| Версионирование | **Нет** (`/api/v1` не используется). Фронтенд и бэкенд деплоятся вместе, поэтому сейчас это не проблема |
| Формат | JSON. Исключение — логин (`application/x-www-form-urlencoded`, стандарт OAuth2 Password Flow) |
| Аутентификация | Заголовок `Authorization: Bearer <JWT>` |
| Сериализация | `response_model=...`: FastAPI пропускает ответ через Pydantic-схему, поэтому лишние поля (например, `hashed_password`) **никогда** не попадут в ответ |
| Пагинация | Нет. Есть жёсткие лимиты: авансы и расходы — 100 последних, смены — 30 последних |
| Фильтрация | Только `period` и `shift_id` у отчётов, `shift_id` у записей |
| Сортировка | Фиксированная в репозиториях (по дате ↓, по цене ↑, по имени) |
| Документация | Автоматическая: `/docs` (Swagger UI), `/redoc`, `/openapi.json` |
| Ошибки | `{"detail": "текст"}` для `HTTPException`. `{"detail": [{loc, msg, type}, ...]}` для 422 |

**Общие коды ошибок защищённых эндпоинтов:**
* `401 «Войдите заново»` — нет токена, токен неверный или просрочен, пользователь не найден или отключён (+ заголовок `WWW-Authenticate: Bearer`).
* `403 «Мойка отключена…»` — мойка пользователя отключена.
* `403 «Это может делать только админ/суперадмин»` — роль не подходит.
* `422` — ошибка валидации параметров или тела.

### Сводная таблица (29 эндпоинтов)

| # | Метод | URL | Роль | Тело / Параметры | Ответ | Особые ошибки |
|---|---|---|---|---|---|---|
| 1 | POST | `/api/auth/login` | без токена | form: `username`, `password` | 200 `TokenOut` | 401 неверный логин или пароль; 403 аккаунт или мойка отключены |
| 2 | GET | `/api/auth/me` | любая | — | 200 `MeOut` | — |
| 3 | GET | `/api/washes` | superadmin | — | 200 `list[WashCard]` | — |
| 4 | POST | `/api/washes` | superadmin | `WashCreate` | 201 `WashOut` | 409 логин занят |
| 5 | PATCH | `/api/washes/{wash_id}` | superadmin | `WashUpdate` | 200 `WashOut` | 404 |
| 6 | POST | `/api/washes/{wash_id}/admins` | superadmin | `AdminCreate` | 201 `AdminOut` | 404 мойка; 409 логин |
| 7 | PATCH | `/api/washes/admins/{admin_id}` | superadmin | `AdminUpdate` | 200 `AdminOut` | 404 |
| 8 | GET | `/api/washers` | admin | — | 200 `list[WasherOut]` | — |
| 9 | POST | `/api/washers` | admin | `WasherCreate` | 201 `WasherOut` | 409 |
| 10 | PATCH | `/api/washers/{washer_id}` | admin | `WasherUpdate` | 200 `WasherOut` | 404 |
| 11 | GET | `/api/prices` | любая | — | 200 `list[ServiceOut]` | — |
| 12 | POST | `/api/prices` | admin | `ServiceIn` | 201 `ServiceOut` | — |
| 13 | PATCH | `/api/prices/{service_id}` | admin | `ServiceUpdate` | 200 `ServiceOut` | 404 |
| 14 | DELETE | `/api/prices/{service_id}` | admin | — | 204 | 404 |
| 15 | GET | `/api/shifts/current` | любая | — | 200 `ShiftOut` или `null` | — |
| 16 | POST | `/api/shifts/open` | admin | — | 201 `ShiftOut` | 400 смена уже открыта |
| 17 | POST | `/api/shifts/close` | admin | — | 200 `ReportOut` | 400 нет открытой смены |
| 18 | GET | `/api/shifts` | admin | — | 200 `list[ShiftListItem]` (30) | — |
| 19 | GET | `/api/records` | admin | query `shift_id?` | 200 `list[RecordOut]` | — (пустой список, если смены нет) |
| 20 | POST | `/api/records` | admin | `RecordIn` | 201 `RecordOut` | 400 нет смены или мойщик отключён; 404 мойщик или услуга |
| 21 | DELETE | `/api/records/{record_id}` | admin | — | 204 | 404; 400 смена закрыта |
| 22 | GET | `/api/advances` | admin | — | 200 `list[AdvanceOut]` (100) | — |
| 23 | POST | `/api/advances` | admin | `AdvanceIn` | 201 `AdvanceOut` | 404 мойщик |
| 24 | DELETE | `/api/advances/{advance_id}` | admin | — | 204 | 404 |
| 25 | GET | `/api/expenses` | admin | — | 200 `list[ExpenseOut]` (100) | — |
| 26 | POST | `/api/expenses` | admin | `ExpenseIn` | 201 `ExpenseOut` | — |
| 27 | DELETE | `/api/expenses/{expense_id}` | admin | — | 204 | 404 |
| 28 | GET | `/api/reports` | admin | query `period=day\|week\|month\|shift`, `shift_id?` | 200 `ReportOut` | 404 смена не найдена |
| 29 | GET | `/api/reports/me` | любая (для washer) | — | 200 `MyStats` | — |

Плюс служебные `/docs`, `/redoc`, `/openapi.json` (FastAPI) и статика `/` (`index.html`, `app.js`, `style.css`).

### Схемы запросов (валидация)

| Схема | Поля и ограничения | Файл |
|---|---|---|
| `WashCreate` | `wash_name` 2–100, `admin_full_name` 2–100, `username` 3–30 `^[a-zA-Z0-9_.]+$`, `password` 6–128 | `app/schemas/washes.py:8` |
| `WashUpdate` | `name?` 2–100, `is_active?` | `:16` |
| `AdminCreate` / `AdminUpdate` | как выше; в Update всё необязательное + `is_active?` | `:21`, `:27` |
| `WasherCreate` | `full_name` 2–100, `username` (как выше), `password` 4–128, `percent` 0–100 (60), `phone` ≤ 30 | `app/schemas/washers.py:6` |
| `WasherUpdate` | всё необязательное + `is_active?` | `:14` |
| `ServiceIn` / `ServiceUpdate` | `name` 2–60, `price` 1–100 000, `kind` ∈ {sedan, suv, van, truck, foam, interior} | `app/schemas/prices.py` |
| `RecordIn` | `washer_id`, `service_id`, `car_number` ≤ 20 | `app/schemas/records.py:6` |
| `AdvanceIn` | `washer_id`, `amount` 1–1 000 000, `note` ≤ 200 | `app/schemas/advances.py:6` |
| `ExpenseIn` | `title` 2–100, `amount` 1–10 000 000 | `app/schemas/expenses.py:6` |

### Примеры запросов и ответов

Значения ниже иллюстративные; токены сокращены.

**Вход:**
```http
POST /api/auth/login
Content-Type: application/x-www-form-urlencoded

username=admin&password=********
```
```json
{ "access_token": "eyJhbGciOiJIUzI1NiIs...", "token_type": "bearer" }
```

**Кто я:**
```http
GET /api/auth/me
Authorization: Bearer eyJ...
```
```json
{ "id": 2, "username": "admin", "full_name": "Администратор", "role": "admin",
  "percent": 0, "wash": { "id": 1, "name": "Мойка «Чистый блеск»" } }
```

**Записать машину:**
```http
POST /api/records
Authorization: Bearer eyJ...
Content-Type: application/json

{ "washer_id": 3, "service_id": 2, "car_number": " 1234 ab 01 " }
```
```json
{ "id": 505, "shift_id": 23, "washer_id": 3, "washer_name": "Фаридун Саидов",
  "service_name": "Легковая", "service_kind": "sedan", "price": 50, "percent": 60,
  "washer_share": 30.0, "admin_share": 20.0, "car_number": "1234 AB 01",
  "created_at": "2026-12-01T10:42:13.512345" }
```

**Ошибка бизнес-логики:**
```json
{ "detail": "Сначала начните день (откройте смену)" }
```

**Ошибка валидации (422):**
```json
{ "detail": [ { "type": "greater_than", "loc": ["body", "price"],
                "msg": "Input should be greater than 0", "input": 0 } ] }
```

**Отчёт** (`GET /api/reports?period=day`, сокращено):
```json
{
  "period": "day",
  "date_from": "2026-12-01T00:00:00",
  "date_to": "2026-12-02T00:00:00",
  "washers": [
    { "washer_id": 3, "full_name": "Фаридун Саидов", "percent": 60, "cars": 9,
      "total": 520, "washer_share": 312.0, "admin_share": 208.0,
      "advances": 0, "to_pay": 312.0 }
  ],
  "services": [ { "name": "Легковая", "kind": "sedan", "cars": 10, "total": 500 } ],
  "days": [ { "day": "2026-12-01", "cars": 24, "total": 1430 } ],
  "totals": { "cars": 24, "total": 1430, "washer_share": 852.0, "admin_share": 578.0,
              "advances": 100, "expenses": 0, "profit": 578.0 }
}
```

### Маршрутизация и обработка исключений

* Роутеры подключаются в `app/main.py` в порядке: auth, washes, washers, prices, shifts, records, advances, expenses, reports. Статика монтируется **последней** на `/`, поэтому все пути, не совпавшие с API, ищутся в `frontend/`.
* `PATCH /washes/{wash_id}` и `PATCH /washes/admins/{admin_id}` не конфликтуют: path-параметр не может содержать `/`.
* Глобальных обработчиков исключений (`@app.exception_handler`) нет. Непредвиденная ошибка (например, `IntegrityError`) вернёт `500 Internal Server Error` текстом, не JSON. Фронтенд в этом случае упадёт на `res.json()` и покажет общую ошибку.

---

## 12. Авторизация и безопасность

### Аутентификация (кто ты)

| Механизм | Реализация |
|---|---|
| Протокол | OAuth2 Password Flow (упрощённый): `OAuth2PasswordBearer(tokenUrl="/api/auth/login")` (`app/auth/dependencies.py:12`), форма `OAuth2PasswordRequestForm` |
| Токен | JWT, HS256, payload `{sub: "<user_id>", iat, exp}` |
| Срок | 7 дней (`ACCESS_TOKEN_EXPIRE_MINUTES = 60*24*7`, `app/auth/security.py:11`). Выбран, «чтобы с телефона не входить каждый день» |
| Refresh token | ❌ Нет. По истечении срока нужно войти заново |
| Хранение на клиенте | `localStorage["token"]` |
| Передача | Заголовок `Authorization: Bearer` (не cookie, поэтому CSRF не применим) |
| Проверка | `get_current_user` (`app/auth/dependencies.py:17-33`) на **каждом** запросе: подпись и `exp` → `SELECT user` → `is_active` → `wash.is_active` |

**Сильная сторона:** токен stateless, но сервер всё равно проверяет пользователя в БД на каждом запросе. Поэтому отключение пользователя или мойки действует **мгновенно**, без ожидания истечения токена.

### Полные процессы

* **Регистрация:** ❌ не существует (`app/api/auth.py:12`). Цепочка создания: CLI `create_superadmin.py` → суперадмин создаёт мойку и админа → админ создаёт мойщиков.
* **Вход:** раздел 6.1.
* **Обновление токена:** ❌ отсутствует.
* **Выход:** `logout()` (`frontend/app.js:380-387`) удаляет токен из `localStorage`. На сервере токен **остаётся валидным** до `exp`. Если его украли, он работает до 7 дней (пока пользователь активен).
* **Смена пароля:** только «сверху вниз» (суперадмин → админ, админ → мойщик). Старые токены при смене пароля **не аннулируются**.

### Хеширование паролей

```python
# app/auth/security.py:17-25
password_hash = PasswordHash.recommended()   # Argon2id
def hash_password(password: str) -> str: return password_hash.hash(password)
def verify_password(password: str, hashed: str) -> bool: return password_hash.verify(password, hashed)
```
Соль уникальна для каждого пароля и хранится в строке хеша (`$argon2id$v=19$m=...,t=...,p=...$соль$хеш`).

### Авторизация (что тебе можно): RBAC

```mermaid
flowchart TD
    R[Запрос] --> T{токен валиден?}
    T -- нет --> X401[401]
    T -- да --> U{user существует и активен?}
    U -- нет --> X401
    U -- да --> W{wash активна или wash нет?}
    W -- нет --> X403a["403 Мойка отключена"]
    W -- да --> CU[CurrentUser]
    CU --> RA{эндпоинт требует admin?}
    RA -- да --> IA{role == admin?}
    IA -- нет --> X403b[403]
    IA -- да --> OK1[обработчик]
    CU --> RS{требует superadmin?}
    RS -- да --> IS{role == superadmin?}
    IS -- нет --> X403c[403]
    IS -- да --> OK2[обработчик]
    CU --> OK3["обработчик (любая роль)"]
```

**Разграничение доступа к данным (multi-tenancy):** роль проверяется зависимостями, а **принадлежность данных** — тем, что в каждый запрос репозитория передаётся `admin.wash_id` из токена, а не из тела запроса. Пример: `records_repo.get_record(db, admin.wash_id, record_id)`. Если `id` чужой, вернётся 404, и злоумышленник не узнает даже факт существования записи (защита от IDOR).

### Прочие механизмы

| Механизм | Статус | Комментарий |
|---|---|---|
| Middleware | ❌ Нет ни одного | Нет логирования запросов, заголовков безопасности, GZip |
| CORS | ❌ Не настроен, **и не нужен** | Фронтенд и API на одном origin. Браузер по умолчанию запретит чужим сайтам читать ответы API |
| CSRF | Не применим | Токен в заголовке, а не в cookie |
| Rate limiting | ❌ Нет | `/api/auth/login` можно перебирать без ограничений. Argon2 замедляет каждую попытку, но не блокирует атаку |
| SQL Injection | ✅ Защищено | Только ORM-конструкции с bind-параметрами. Сырой SQL только в `upgrade_sqlite` и без пользовательского ввода |
| XSS | ✅ В основном защищено | Все пользовательские строки выводятся через `esc()` (`frontend/app.js:218-222`), который экранирует `& < > " '`. В `onclick` подставляются только числовые `id` |
| Валидация данных | ✅ | Pydantic на всех входах. Логины только `[a-zA-Z0-9_.]` |
| Заголовки безопасности (CSP, X-Frame-Options, HSTS) | ❌ | Нет middleware. HTTPS обеспечивает Render |
| Управление секретами | ⚠️ | `JWT_SECRET_KEY` в `.env` (в `.gitignore`) или в переменной Render с `generateValue: true`. `.env.example` содержит плейсхолдер. При старте нет проверки длины и сложности ключа |
| Безопасность файлов | — | Загрузки файлов нет. `StaticFiles` отдаёт только папку `frontend/` |
| Утечка данных в ответах | ✅ | `response_model` отсекает `hashed_password` |
| Перечисление пользователей | ⚠️ Слабо | Ответ одинаковый «Неверный логин или пароль», но для несуществующего логина Argon2 не вызывается, поэтому ответ быстрее (timing-атака). Отключённый аккаунт отвечает 403 только после верного пароля, это корректно |

### Обнаруженные риски и способы устранения

| # | Риск | Критичность | Где | Решение |
|---|---|---|---|---|
| S1 | На Render при каждом запуске `seed.py` создаёт демо-админа с паролем, опубликованным в коде | 🔴 Critical | `render.yaml:8-9`, `seed.py` | Убрать `seed.py` из `startCommand` для боевого использования или создавать демо только при `DEMO=1` |
| S2 | Нет ограничения попыток входа | 🟠 High | `app/api/auth.py:15` | `slowapi` (5 попыток в минуту на IP и логин) или счётчик неудачных попыток в БД с временной блокировкой |
| S3 | Токен живёт 7 дней и не отзывается при выходе или смене пароля | 🟠 High | `app/auth/security.py:11` | Добавить `users.token_version` и класть его в JWT; при смене пароля и «выйти везде» увеличивать. Либо короткий access + refresh-токен |
| S4 | Токен в `localStorage` доступен любому JS на странице | 🟡 Medium | `frontend/app.js:3` | При строгом `esc()` риск низкий. Можно перейти на `HttpOnly; Secure; SameSite=Strict` cookie (тогда нужна защита от CSRF) |
| S5 | Пароль мойщика от 4 символов | 🟡 Medium | `app/schemas/washers.py:9` | Минимум 6–8 символов |
| S6 | Пароль суперадмина передаётся аргументом CLI | 🟡 Medium | `create_superadmin.py`, `render.yaml:9` | Читать из переменной окружения или `getpass` |
| S7 | Нет заголовков безопасности | 🟡 Medium | `app/main.py` | Middleware с `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy` |
| S8 | Необработанные исключения отдают 500 | 🟢 Low | — | Глобальный `exception_handler` + логирование |
| S9 | Timing-разница при входе | 🟢 Low | `app/services/auth.py:11` | Вызывать `verify_password` с фиктивным хешем, если пользователь не найден |

---

## 13. Асинхронность и производительность

### Синхронный и асинхронный код

| Где | Тип |
|---|---|
| `lifespan` (`app/main.py:11-15`) | `async def`, но внутри синхронные вызовы `upgrade_sqlite()` и `create_all()`. Выполняется один раз при старте, поэтому это нормально |
| Все 29 обработчиков `app/api/*` | **`def` (синхронные)** |
| Зависимости `get_db`, `get_current_user` | Синхронные |
| SQLAlchemy | Синхронный `create_engine`, драйвер `sqlite3` |
| `promo/voice.py` | `asyncio` для edge-tts (вне приложения) |

### Как это работает

* **Event loop** Uvicorn (asyncio) принимает соединения и разбирает HTTP.
* Для синхронной функции FastAPI вызывает `run_in_threadpool`: обработчик выполняется в **пуле потоков** AnyIO (по умолчанию до 40 потоков). Event loop не блокируется, поэтому другие запросы продолжают приниматься.
* **Concurrency:** до примерно 40 запросов могут выполняться одновременно в разных потоках.
* **Parallelism:** из-за GIL Python-код выполняется в одном потоке за раз. Ожидание ввода-вывода (диск SQLite) и вычисление Argon2 (C-расширение argon2-cffi отпускает GIL) идут параллельно.
* **Почему `def`, а не `async def`, — правильный выбор здесь:** драйвер SQLite синхронный. Если бы обработчики были `async def` с синхронными вызовами БД внутри, они блокировали бы весь event loop.

### Connection pooling

Для файловой SQLite SQLAlchemy 2.x использует `QueuePool`. Соединения дешёвые, `check_same_thread=False` разрешает их передачу между потоками. Каждый запрос берёт соединение из пула через сессию и возвращает его по завершении `get_db`.

### Конкурентная запись в SQLite

SQLite разрешает **одного писателя** одновременно. Режим журнала по умолчанию (rollback journal, не WAL): во время записи читатели тоже ждут. Таймаут ожидания блокировки — 5 секунд (по умолчанию в `sqlite3`), затем `database is locked`. Для одной мойки (несколько записей в минуту) этого с избытком хватает. Включение WAL (`PRAGMA journal_mode=WAL`) позволило бы читать во время записи.

### Оптимизации, которые уже есть

1. **Агрегаты в SQL:** `COUNT`, `SUM` и `GROUP BY` вместо загрузки всех записей в Python (`app/repositories/reports.py`).
2. **`joinedload`** против N+1 (раздел 5).
3. **`expire_on_commit=False`:** нет повторных SELECT после commit при сериализации.
4. **Параллельные запросы на фронтенде:** `Promise.all([...])` в `renderShift` (`frontend/app.js:448`) загружает смену, мойщиков и цены одновременно.
5. **Лимиты выборок:** 100 авансов, 100 расходов, 30 смен.
6. **Лёгкий фронтенд:** нет фреймворков и бандла; иконки и машины — inline SVG; шрифты подключены с `display=swap`.

### Потенциальные узкие места

| Узкое место | Когда проявится | Решение |
|---|---|---|
| Нет индексов на `records` | Десятки или сотни тысяч записей (много моек, годы работы) | Индексы `(wash_id, created_at)`, `(shift_id)`, `(washer_id, created_at)` |
| Пересчёт отчёта при каждом открытии | Месячный отчёт по большой мойке | Индексы; при необходимости кеш или материализованные дневные итоги |
| После каждого действия на экране «Смена» уходит 5 GET-запросов | Медленный мобильный интернет | Возвращать обновлённые итоги в ответе `POST /records` |
| Один процесс Uvicorn | Сотни одновременных пользователей | `--workers N` возможен только после перехода на PostgreSQL |
| Argon2 на каждом входе (десятки мс CPU и десятки МБ памяти) | Массовые входы или атака перебором | Rate limiting |
| `upgrade_sqlite` и `create_all` при каждом старте | — | Незначительно |

Нагрузочное тестирование **не проводилось**, поэтому цифры пропускной способности привести нельзя.

---

## 14. Frontend и пользовательский интерфейс

### Архитектура

* **Тип:** SPA (Single Page Application) на чистом JavaScript без фреймворков, сборщиков, TypeScript и npm.
* **Файлы:** `frontend/index.html` (23 строки, только каркас), `frontend/app.js` (1234 строки, вся логика), `frontend/style.css` (559 строк).
* **Отдача:** тем же процессом FastAPI через `StaticFiles(directory="frontend", html=True)`. Запрос `/` возвращает `index.html`.
* **Подход к рендерингу:** функция страницы получает данные через `api()`, собирает HTML шаблонной строкой и присваивает его `app.innerHTML`. Обработчики событий заданы inline (`onclick="go('shift')"`), функции глобальные.

### Каркас страницы (`frontend/index.html`)

```html
<aside id="nav"></aside>      <!-- боковое меню (ПК) / нижняя панель (телефон) -->
<header id="topbar"></header> <!-- верхняя панель на телефоне -->
<main id="app"></main>        <!-- текущая страница -->
<div id="modal"></div>        <!-- модальные окна -->
<div id="toast"></div>        <!-- всплывающие уведомления -->
<script src="app.js?v=2"></script>
```

### Структура `app.js` (логические блоки)

| Строки | Блок | Содержимое |
|---|---|---|
| 1–16 | Глобальное состояние | `API`, `token`, `me`, `page`, `reportPeriod`, `selWasher`, `washers`, `services`, `confirmAction`, ссылки на DOM |
| 18–190 | Графика | `ICONS` (SVG-иконки), `logo()`, `CARS` + `carSvg(kind)` (машины по типу услуги), `heroScene()`, `bubbles()` |
| 193–216 | **API-клиент** | `api(path, options)` |
| 218–266 | Утилиты | `esc()` (XSS), `money()`, форматы дат, `cars()` (склонение «машина/машины/машин»), `avatar()`, `plate()` (госномер с флагом) |
| 268–317 | UI-компоненты | `toast`, `openModal`/`closeModal`, `confirmBox`/`runConfirm` |
| 319–387 | Авторизация | `showAuth`, `renderAuthForm`, `submitAuth`, `logout` |
| 389–446 | Навигация | `ADMIN_PAGES`, `WASHER_PAGES`, `SUPER_PAGES`, `renderShell`, `PAGES`, `go()` |
| 447–614 | Страница «Смена» | `renderShift`, чипы мойщиков, кнопки услуг, `addRecord`, удаление, `renderNoShift`, открытие и закрытие смены |
| 615–737 | Отчёты | `calcTable`, `showReport`, `shiftList`, `renderReports`, `dayBars`, `serviceRows` |
| 739–826 | Мойщики | `renderWashers`, `washerModal`, `saveWasher` |
| 828–916 | Финансы | `renderFinance`, `addAdvance`, `addExpense`, `askDelete` |
| 918–985 | Цены | `renderPrices`, `serviceModal`, `saveService`, `deleteService` |
| 987–1012 | Кабинет мойщика | `renderMe` |
| 1014–1216 | Суперадмин | `renderWashes`, карточки моек, генерация пароля, модальные окна моек и админов |
| 1218–1234 | Старт | `start()` |

### Routing

Используется не URL-роутинг, а **словарь страниц**:
```js
// frontend/app.js:422-430
const PAGES = { shift: renderShift, reports: renderReports, washers: renderWashers,
  finance: renderFinance, prices: renderPrices, me: renderMe, washes: renderWashes };
```
`go(p)` (`:432`) переключает активный пункт меню, показывает индикатор загрузки и вызывает `PAGES[p]()`. Если функция бросила ошибку, вместо страницы показывается карточка «Что-то пошло не так».

**Следствия:** адрес в браузере не меняется. Кнопка «Назад» в браузере не работает внутри приложения, а ссылку на конкретную страницу дать нельзя. Последняя страница админа запоминается в `localStorage["page"]`.

### Меню по ролям (Layouts)

| Роль | Страницы |
|---|---|
| admin | Смена · Отчёты · Мойщики · Финансы · Цены (`ADMIN_PAGES`, `:389`) |
| washer | Мой заработок |
| superadmin | Мойки |

### State management

Глобальные переменные модуля и `localStorage`. Нет реактивности: после каждого изменения страница **перерисовывается целиком** с повторной загрузкой данных. Это просто и надёжно (не бывает рассинхронизации), но даёт лишние запросы.

### API-клиент

```js
// frontend/app.js:193-216
async function api(path, options = {}) {
  options.headers = options.headers || {};
  if (token) options.headers["Authorization"] = "Bearer " + token;
  if (options.json) { options.body = JSON.stringify(options.json);
                      options.headers["Content-Type"] = "application/json"; }
  if (options.form) options.body = new URLSearchParams(options.form);
  const res = await fetch(API + path, options);
  if (res.status === 401 && token) { logout(); throw new Error("Войдите заново"); }
  if (res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) {
    const msg = typeof data.detail === "string" ? data.detail
              : "Проверьте поле: " + data.detail[0].loc.at(-1);
    throw new Error(msg);
  }
  return data;
}
```
* Единая точка: токен, JSON или форма, обработка 401 (автоматический выход), 204, ошибок.
* **Слабое место:** если сервер вернёт не JSON (500 text/plain), `res.json()` бросит `SyntaxError`, и пользователь увидит техническое сообщение.
* Кеширования запросов нет: каждый вызов идёт на сервер.

### Формы и валидация

* HTML5-атрибуты: `required`, `minlength`, `maxlength`, `type="number"`.
* Данные собираются через `new FormData(form)` и `Object.fromEntries`.
* Окончательная валидация на сервере (Pydantic). Ошибка 422 превращается в toast «Проверьте поле: price».
* Защита от двойной отправки: `btn.disabled = true` или класс `busy` на время запроса.

### Авторизация и токены на клиенте

* Вход сохраняет `token` в `localStorage`. При загрузке `start()` проверяет токен через `/auth/me`.
* Любой 401 вызывает `logout()`: токен удаляется и показывается форма входа.
* Отключённая мойка: `/auth/me` вернёт 403, пользователь увидит форму входа и toast с причиной.

### UI-библиотеки и стили

* Сторонних UI-библиотек нет. Иконки — собственный набор inline SVG.
* Шрифты Inter (текст) и Rubik (заголовки) с Google Fonts.
* `style.css` использует CSS-переменные; аватары окрашиваются через `--c`.
* Тема-цвет мобильного браузера: `<meta name="theme-color" content="#0F2A3F">`.

### Адаптивность

* `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`: учитываются вырезы экрана на iPhone.
* Медиазапросы `@media (max-width: 1100px | 960px | 860px)` (`style.css:495-509`). На узких экранах боковое меню превращается в нижнюю панель, а сетки перестраиваются.
* Основной сценарий — **телефон админа на мойке**: крупные кнопки услуг, одно касание на запись.

### Производительность фронтенда

* Нет бандла: 3 файла, общий объём десятки КБ, плюс шрифты.
* `?v=2` в URL сбрасывает кеш после обновлений. Версию нужно увеличивать вручную.
* Полная перерисовка через `innerHTML` на каждом действии. Для таких объёмов (десятки элементов) это незаметно.

### Полный цикл взаимодействия (админ, рабочий день)

```mermaid
flowchart TD
    O[Открыл сайт] --> T{токен в localStorage?}
    T -- нет --> L[Форма входа] --> LG[POST /auth/login] --> ME
    T -- да --> ME[GET /auth/me]
    ME --> SH[renderShell: меню админа]
    SH --> SS[go 'shift']
    SS --> Q{есть открытая смена?}
    Q -- нет --> NS["«Начать день»"] --> OP[POST /shifts/open] --> SS
    Q -- да --> SCR["Экран смены:<br/>мойщики, номер, услуги,<br/>итоги, список машин"]
    SCR --> P[Выбрал мойщика] --> SV[Нажал услугу] --> REC[POST /records] --> SCR
    SCR --> FIN[Финансы: аванс/расход] --> SCR
    SCR --> CL["«Закрыть день»"] --> CF[подтверждение] --> CS[POST /shifts/close] --> REP[Модальное окно с расчётом]
```

---

## 15. Сторонние интеграции

| Тип интеграции | Есть? | Детали |
|---|---|---|
| Платёжные системы | ❌ | Оплата сервиса владельцами моек ведётся вне системы; суперадмин вручную отключает мойку через `is_active` |
| Email | ❌ | — |
| SMS | ❌ | Телефон мойщика используется только как ссылка `tel:` (`frontend/app.js:769`) |
| Telegram | ❌ | — |
| Push-уведомления | ❌ | — |
| AI API | ❌ | (edge-tts только в промо-скрипте) |
| Облачное хранилище | ❌ | — |
| Webhooks | ❌ | — |
| Внешние API с backend | ❌ | Backend не делает исходящих HTTP-запросов |
| **Google Fonts** | ✅ (frontend) | `<link href="https://fonts.googleapis.com/css2?family=Inter...&family=Rubik...">`. Если сервис недоступен, браузер возьмёт системный шрифт (`display=swap`). Браузер пользователя обращается к Google, что раскрывает его IP Google |
| **Render.com** | ✅ (хостинг) | См. раздел 16 |
| **Microsoft Edge TTS** | Только `promo/voice.py` | Синтез речи через библиотеку `edge-tts`, без ключа. Вызывается вручную |
| **Clipboard API** браузера | ✅ | `navigator.clipboard.writeText` для копирования логина и пароля нового админа (`frontend/app.js:1094`) |

---

## 16. DevOps и инфраструктура

### Что есть и чего нет

| Компонент | Статус |
|---|---|
| Docker, Docker Compose, Volumes, Networks | ❌ Нет |
| Nginx, Reverse Proxy | ❌ Нет (на Render роль прокси и TLS выполняет сама платформа) |
| Uvicorn | ✅ Один процесс |
| Gunicorn | ❌ |
| Домен, DNS | Не указаны в проекте. Render выдаёт поддомен `*.onrender.com`. Фактический адрес подтвердить невозможно |
| SSL/TLS, HTTPS | Обеспечивает Render автоматически (в проекте не настраивается) |
| Environment Variables | `JWT_SECRET_KEY`, `SUPERADMIN_LOGIN`, `SUPERADMIN_PASSWORD`, `PORT` (выдаёт Render) |
| CI/CD (GitHub Actions, GitLab CI) | ❌ Нет. Проект даже не является git-репозиторием |
| Логирование | Только стандартные access-логи Uvicorn в stdout. Модуль `logging` в коде не используется |
| Мониторинг, Health Checks | ❌ Нет эндпоинта `/health`. Render по умолчанию проверяет, что порт отвечает |
| Backup и Recovery | ⚠️ Только ручной: файл `moika_backup_20261126_1617.db`. Автоматизации нет |

### Разбор `render.yaml`

```yaml
services:
  - type: web                  # веб-сервис с публичным HTTP-портом
    name: moika-uchet
    runtime: python            # Render сам ставит Python
    plan: free                 # бесплатный план: засыпает без трафика, диск временный
    buildCommand: pip install -r requirements.txt
    startCommand: python seed.py && python create_superadmin.py $SUPERADMIN_LOGIN $SUPERADMIN_PASSWORD && uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVars:
      - key: JWT_SECRET_KEY
        generateValue: true    # Render сгенерирует случайное значение
      - key: SUPERADMIN_LOGIN
        sync: false            # значение вводится вручную в панели Render
      - key: SUPERADMIN_PASSWORD
        sync: false
```

Что происходит при каждом запуске контейнера Render:
1. `seed.py` создаёт таблицы и демо-данные, если пользователя `admin` нет. На свежем диске его нет **всегда**.
2. `create_superadmin.py` создаёт суперадмина из переменных окружения или обновляет его пароль. Если переменные не заданы, скрипт печатает подсказку и завершается с кодом 1, и тогда из-за `&&` **приложение не запустится**.
3. `uvicorn` запускает приложение на порту `$PORT`.

**Ключевое ограничение бесплатного плана:** файловая система эфемерна. `moika.db` живёт только до перезапуска, редеплоя или засыпания сервиса. Все реальные данные теряются, а демо-данные создаются заново. Комментарий в самом `render.yaml:7` прямо об этом говорит. Значит, текущая конфигурация подходит **только для демонстрации**.

Кроме того, `JWT_SECRET_KEY` с `generateValue: true` генерируется один раз при создании Blueprint и сохраняется, поэтому токены переживают перезапуск. Но пользователи в новой базе будут другими.

### Диаграмма инфраструктуры

```mermaid
flowchart LR
    U["Пользователь<br/>(браузер, телефон)"] -- HTTPS --> RE["Render Edge<br/>TLS, балансировщик"]
    RE -- HTTP :$PORT --> C
    subgraph C["Контейнер Render (free)"]
        UV["uvicorn app.main:app<br/>1 процесс"]
        FS[("Эфемерный диск<br/>moika.db")]
        UV <--> FS
    end
    ENV["Render Env Vars<br/>JWT_SECRET_KEY<br/>SUPERADMIN_LOGIN/PASSWORD"] -.-> C
    U -. шрифты .-> GF[Google Fonts]
    GH["Исходный код<br/>(репозиторий для Blueprint)"] -. build: pip install .-> C
```

### Development и Production

| | Development (локально) | «Production» (Render free) |
|---|---|---|
| БД | `moika.db` в папке проекта, сохраняется | `moika.db` во временном диске, **теряется** |
| Секрет | `.env` | Переменная Render |
| Перезагрузка кода | `uvicorn --reload` | Редеплой |
| Демо-данные | По желанию (`python seed.py`) | Всегда |
| HTTPS | Нет | Да |

### Пошаговый локальный запуск (Windows)

```powershell
# 1. Перейти в папку проекта
cd C:\Users\user\Desktop\moika

# 2. Создать и активировать виртуальное окружение
python -m venv .venv
.venv\Scripts\activate

# 3. Установить зависимости
pip install -r requirements.txt

# 4. Создать .env со своим случайным секретом
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
#    → вставить результат в .env как JWT_SECRET_KEY=...

# 5. (необязательно) демо-данные; логины демо-учёток описаны в docstring seed.py
python seed.py

# 6. Создать суперадмина (пароль ≥ 8 символов)
python create_superadmin.py <логин> <пароль>

# 7. Запустить сервер
uvicorn app.main:app --reload
```
Затем откройте `http://127.0.0.1:8000` (сайт) или `http://127.0.0.1:8000/docs` (Swagger).

Для Linux/macOS: `source .venv/bin/activate`, `cp .env.example .env`.

### Развёртывание на Render (как задумано в проекте)

1. Загрузить проект в Git-репозиторий (GitHub или GitLab). Убедиться, что `.env` и `*.db` не попали в репозиторий (они в `.gitignore`).
2. На Render выбрать **New → Blueprint** и указать репозиторий. Render прочитает `render.yaml`.
3. Ввести значения `SUPERADMIN_LOGIN` и `SUPERADMIN_PASSWORD` (≥ 8 символов).
4. Дождаться сборки и открыть выданный адрес `*.onrender.com`.

### Рекомендуемое развёртывание для реальной работы

Конфигурации для этого в проекте **нет**, ниже описано, что потребуется.

**Вариант A — Render с постоянным хранением:**
1. Платный план + **Persistent Disk**, смонтированный, например, в `/var/data`.
2. Сделать путь к базе настраиваемым (`DATABASE_URL` из окружения вместо константы в `app/db/database.py:4`) и указать `sqlite:////var/data/moika.db`.
3. Убрать `python seed.py` из `startCommand`.
4. Настроить регулярный бэкап файла базы.

**Вариант B — PostgreSQL (рекомендуется):**
1. Создать Render PostgreSQL (или любой managed PostgreSQL).
2. Добавить `psycopg[binary]` в зависимости и брать `DATABASE_URL` из окружения. Убрать `check_same_thread` для не-SQLite.
3. Подключить Alembic и создать начальную миграцию по текущим моделям.
4. Перенести данные из SQLite (скрипт или `pgloader`).
5. Запуск: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2`.

**Вариант C — свой VPS:** Docker-образ с Uvicorn, Nginx как reverse proxy с Let's Encrypt, systemd или Docker Compose, cron-бэкап.

**Недостающие для production параметры:** доменное имя, часовой пояс бизнеса (предположительно `Asia/Dushanbe`), политика бэкапов, адрес для уведомлений об ошибках, выбранная СУБД.

---

## 17. Тестирование

### Текущее состояние

| Вид | Статус |
|---|---|
| Unit-тесты | ❌ Отсутствуют |
| Integration-тесты | ❌ Отсутствуют |
| End-to-End | ❌ Отсутствуют (`promo/capture.py` использует Playwright, но это съёмка скриншотов, а не тест) |
| Fixtures, mocking | ❌ |
| Тестовые зависимости (`pytest`, `httpx`) | ❌ Не установлены |
| Покрытие | **Не измерялось**, тестов нет |

Запускать нечего. Ручная проверка, судя по проекту, ведётся через демо-данные `seed.py` и Swagger `/docs`.

### Критические функции без тестов (по приоритету)

1. **Денежные расчёты** `build_report`: доли, авансы, `to_pay`, `profit`, округление.
2. **Изоляция моек:** админ мойки A не может читать или менять данные мойки B.
3. **RBAC:** мойщик получает 403 на всех админских эндпоинтах, админ — на эндпоинтах суперадмина.
4. **Жизненный цикл смены:** нельзя открыть две смены, нельзя записать без смены, нельзя удалить запись закрытой смены.
5. **Снимок цен:** изменение цены или процента не меняет старые записи.
6. **Отключение:** отключённая мойка или пользователь теряют доступ даже с действующим токеном.
7. **Границы периодов** (`period_range`).

### Как организовать тесты (рекомендация)

```text
tests/
├── conftest.py          # фикстуры: БД в памяти, TestClient, пользователи и токены
├── test_auth.py
├── test_tenancy.py      # изоляция wash_id
├── test_shifts.py
├── test_records.py
└── test_reports.py
```

Пример `conftest.py` и теста (зависимости: `pytest`, `httpx`):
```python
# tests/conftest.py
import os
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-chars-long")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.database import Base, get_db
from app.auth.security import hash_password
from app.models import CarWash, User, Service

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, expire_on_commit=False)

@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestingSession() as s:
        yield s

@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()

def login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
```
```python
# tests/test_reports.py
def test_washer_share_and_advance(client, db):
    wash = CarWash(name="Тест"); db.add(wash); db.flush()
    db.add(User(wash_id=wash.id, username="adm", hashed_password=hash_password("secret1"),
                full_name="Админ", role="admin", percent=0))
    w = User(wash_id=wash.id, username="w1", hashed_password=hash_password("1234"),
             full_name="Мойщик", role="washer", percent=60)
    s = Service(wash_id=wash.id, name="Легковая", price=50)
    db.add_all([w, s]); db.commit()

    h = login(client, "adm", "secret1")
    client.post("/api/shifts/open", headers=h)
    client.post("/api/records", json={"washer_id": w.id, "service_id": s.id}, headers=h)
    client.post("/api/advances", json={"washer_id": w.id, "amount": 10}, headers=h)

    rep = client.post("/api/shifts/close", headers=h).json()
    row = rep["washers"][0]
    assert row["washer_share"] == 30 and row["admin_share"] == 20
    assert row["to_pay"] == 20
    assert rep["totals"]["profit"] == 20
```

> Нюанс: `TestClient(app)` без `with` не запускает `lifespan`, поэтому `upgrade_sqlite()` и `create_all()` не трогают реальный `moika.db`. Таблицы для тестов создаёт фикстура `db` в базе в памяти, а `get_db` подменяется через `dependency_overrides`. Если использовать `with TestClient(app)`, lifespan выполнится, и в рабочей папке появится или изменится `moika.db`.

Запуск: `pip install pytest httpx` → `pytest -q`. Покрытие: `pip install pytest-cov` → `pytest --cov=app`.

---

## 18. Анализ качества кода

### Оценка по принципам

| Принцип | Оценка | Комментарий |
|---|---|---|
| **S** — Single Responsibility | ✅ Хорошо | Слои разделены. Функции короткие (обычно 5–20 строк). Исключение — `build_report` (55 строк) делает и агрегацию, и сборку DTO |
| **O** — Open/Closed | ⚠️ Средне | Новый период отчёта требует правки `period_range` и `Literal` в API |
| **L** — Liskov | — | Наследование почти не используется (`ShiftListItem(ShiftOut)` корректно) |
| **I** — Interface Segregation | ✅ | Схемы ввода и вывода раздельные и узкие |
| **D** — Dependency Inversion | ⚠️ | Сервисы зависят от конкретных модулей репозиториев и от `fastapi.HTTPException`. Абстракций нет |
| **DRY** | ⚠️ | Повторяются `save()` в 4 репозиториях, проверка «логин занят» в двух сервисах, паттерн `get_or_404` |
| **KISS** | ✅ Отлично | Минимум магии, понятный код, комментарии на русском |
| **YAGNI** | ✅ | Ничего лишнего (кроме пустого `mn.py`) |
| Separation of Concerns | ✅ | api / services / repositories / schemas / models |
| Читаемость | ✅ | Говорящие имена, docstring с бизнес-смыслом («Утром: «Начать день»») |
| Типизация | ✅ Хорошо | Аннотации почти везде, `Mapped[...]`. Пробелы: `by_washer(db, wash_id, start, end, shift_id=None)` без типов у `start` и `end`, `create_record(**data)` |
| Обработка исключений | ⚠️ | Бизнес-ошибки — да. `IntegrityError` и прочие — нет (500) |
| Циклические импорты | ✅ Нет | |
| Неиспользуемые зависимости | ⚠️ | В `.venv` есть `opentelemetry-api` и `tabulate`, не используемые кодом. Промо-зависимости не описаны ни в одном файле |

### Обнаруженные проблемы

#### Q1. Время без часового пояса — 🔴 Critical для работы на Render
* **Где:** `app/models/models.py:16,32,57,76,102,119` (`default=datetime.now`), `app/services/reports.py:17` (`date.today()`), `app/services/shifts.py:29`.
* **Причина:** используется локальное время **сервера**. У Render это UTC, а у бизнеса — UTC+5 (Душанбе).
* **Последствия:** отчёт «за сегодня» начинается в 05:00 по местному времени. Машины с 00:00 до 05:00 попадают во «вчера». Месяц тоже сдвигается. Время в интерфейсе (`new Date("2026-12-01T05:42:13")` без зоны браузер считает местным) показывается на 5 часов **раньше** реального.
* **Решение:** хранить UTC с зоной, а границы периодов считать в зоне мойки.
```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Dushanbe")  # лучше: поле CarWash.timezone

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

def period_range(period: str) -> tuple[datetime, datetime]:
    today = datetime.now(TZ).date()
    ...
    return (datetime.combine(start, time.min, TZ).astimezone(timezone.utc),
            datetime.combine(end, time.min, TZ).astimezone(timezone.utc))
```
`by_day` (`func.date(created_at)`) тогда тоже нужно считать в зоне мойки.

#### Q2. Данные теряются на Render — 🔴 Critical
* **Где:** `render.yaml:5-9`, `app/db/database.py:4`.
* **Причина:** эфемерный диск + SQLite + путь к базе зашит в код.
* **Решение:** `DATABASE_URL` из окружения + PostgreSQL или постоянный диск (раздел 16).
```python
# app/db/database.py
import os
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./moika.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
```

#### Q3. Нет гарантии одной открытой смены — 🟠 High
* **Где:** `app/services/shifts.py:17-21`, `app/models/models.py:51-58`.
* **Причина:** проверка «прочитать, потом вставить» без ограничения в БД (race condition).
* **Последствия:** две открытые смены, записи расходятся по ним, отчёт по смене неполный.
* **Решение:** частичный уникальный индекс + перехват `IntegrityError`.
```python
class Shift(Base):
    __tablename__ = "shifts"
    __table_args__ = (
        Index("uq_open_shift", "wash_id", unique=True,
              sqlite_where=text("closed_at IS NULL"),
              postgresql_where=text("closed_at IS NULL")),
    )
```

#### Q4. Необработанный `IntegrityError` → 500 — 🟡 Medium
* **Где:** `app/services/washers.py:23-27`, `app/services/washes.py:14-16` (проверка «логин занят» до вставки).
* **Решение:** ловить исключение при commit.
```python
from sqlalchemy.exc import IntegrityError
try:
    return washers_repo.create_washer(db, admin.wash_id, fields)
except IntegrityError:
    db.rollback()
    raise HTTPException(409, "Такой логин уже занят")
```

#### Q5. Бизнес-слой зависит от HTTP — 🟡 Medium
* **Где:** все `app/services/*.py` (`from fastapi import HTTPException`).
* **Последствия:** сервисы нельзя переиспользовать в CLI, фоновых задачах или MCP-сервере без FastAPI. Тестировать бизнес-логику приходится через HTTP-коды.
* **Решение:** собственные исключения + один обработчик.
```python
# app/errors.py
class AppError(Exception):
    status = 400
    def __init__(self, message: str): self.message = message
class NotFound(AppError): status = 404
class Conflict(AppError): status = 409

# app/main.py
@app.exception_handler(AppError)
def app_error(_, exc: AppError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)
```

#### Q6. `create_record(db, **data)` — 🟢 Low
* **Где:** `app/repositories/records.py:33`.
* **Последствия:** нет подсказок типов, опечатка в имени поля обнаружится только во время выполнения.
* **Решение:** явные именованные параметры или передача готового объекта `Record`.

#### Q7. Дублирование `save()` и `get_or_404` — 🟢 Low
* **Где:** `repositories/prices.py:30`, `shifts.py:25`, `washers.py:30`, `washes.py:71`; `services/washers.py:15`, `prices.py:13`, `washes.py`.
* **Решение:** общий модуль `app/repositories/base.py` с `save(db, obj)` и универсальным `get_scoped(db, Model, wash_id, id)`.

#### Q8. Ручная миграция через замену строки DDL — 🟡 Medium
* **Где:** `app/db/database.py:36-46`.
* **Причина:** `sql.replace("wash_id INTEGER NOT NULL", "wash_id INTEGER", 1)` зависит от точного текста DDL, сгенерированного SQLAlchemy.
* **Последствия:** при изменении формата DDL замена молча не сработает. При сбое посередине (`PRAGMA foreign_keys = OFF` не возвращается в ON) возможна несогласованная база.
* **Решение:** Alembic (`render_as_batch=True` для SQLite).

#### Q9. Нет индексов на `records` — 🟡 Medium
См. раздел 5. Пример решения:
```python
class Record(Base):
    __table_args__ = (
        Index("ix_records_wash_created", "wash_id", "created_at"),
        Index("ix_records_shift", "shift_id"),
        Index("ix_records_washer_created", "washer_id", "created_at"),
    )
```

#### Q10. Внешние ключи SQLite не проверяются — 🟡 Medium
* **Где:** `app/db/database.py:6-9`.
* **Решение:**
```python
from sqlalchemy import event
@event.listens_for(engine, "connect")
def _fk_on(dbapi_conn, _):
    dbapi_conn.execute("PRAGMA foreign_keys=ON")
```

#### Q11. Монолитный `app.js` (1234 строки), глобальные функции и inline-`onclick` — 🟢 Low
* **Последствия:** сложнее сопровождать по мере роста. Inline-обработчики мешают строгой CSP.
* **Решение (при росте):** ES-модули (`<script type="module">`) по страницам, `addEventListener` с делегированием.

#### Q12. Мусорные и служебные файлы в корне — 🟢 Low
* `mn.py` (0 байт). `moika_backup_*.db` лежит рядом с кодом.
* **Решение:** удалить `mn.py`, бэкапы хранить в `backups/` (уже покрываются `*.db` в `.gitignore`).

#### Q13. Незакреплённые версии зависимостей — 🟡 Medium
* **Где:** `requirements.txt`.
* **Последствия:** на Render может установиться несовместимая новая major-версия.
* **Решение:** `pip freeze > requirements.lock` или указать диапазоны, например `fastapi>=0.165,<1`. Промо-зависимости вынести в `promo/requirements.txt`.

#### Q14. Отчёт по смене берёт авансы и расходы по времени, а не по смене — 🟢 Low (бизнес-нюанс)
* **Где:** `app/services/reports.py:31,68`.
* **Последствия:** аванс, выданный между закрытием одной смены и открытием следующей, не попадёт ни в один отчёт по сменам (но попадёт в отчёт за день или месяц).
* **Решение:** добавить `shift_id` в `advances` и `expenses` (nullable) или явно описать правило для пользователей.

### Технический долг (сводно)

Миграции → индексы и ограничения → часовые пояса → тесты → обработка ошибок → постоянное хранилище. Всё перечисленное устраняется без переписывания архитектуры: слоистая структура позволяет вносить изменения точечно.

---

## 19. Масштабирование проекта

> Все оценки ниже **теоретические**. Нагрузочное тестирование не проводилось.

### Текущая готовность

| Аспект | Готовность | Почему |
|---|---|---|
| Vertical Scaling (больше CPU и RAM) | ⚠️ Частично | Поможет Argon2 и пулу потоков, но SQLite по-прежнему пишет одним писателем |
| Horizontal Scaling (несколько экземпляров) | ❌ Невозможно | Файл SQLite нельзя разделить между серверами. Каждый экземпляр получит свою базу |
| Load Balancing | ❌ | Следствие предыдущего пункта. JWT stateless, поэтому **после** перехода на общую БД балансировка заработает сразу (сессий на сервере нет) |
| Database Replication | ❌ | SQLite не поддерживает. PostgreSQL — streaming replication, read-реплики для отчётов |
| Partitioning | Не нужно сейчас | При миллионах записей `records` можно партиционировать по `created_at` (месяц) или `wash_id` |
| CDN | Не нужно | Статика маленькая. При желании можно отдать `frontend/` через CDN |
| Redis Cluster, Workers | Не применимо | Нет Redis и фоновых задач |
| Event-Driven Architecture | Не нужно | Нет асинхронных процессов. Понадобится при уведомлениях и интеграциях |

### Single Points of Failure

1. **Файл `moika.db`** на эфемерном диске — единственная копия данных.
2. **Один процесс Uvicorn** — падение означает недоступность сайта (Render перезапустит, но это простой).
3. **Бесплатный план Render** засыпает после периода бездействия, и первый запрос будет медленным (холодный старт). Учитывая `startCommand`, при «просыпании» также выполняются `seed.py` и `create_superadmin.py`.

### Что станет узким местом при росте

| Рост | Первое узкое место | Затем |
|---|---|---|
| 1 → 10 моек | Ничего (SQLite справится) | Индексы на `records` |
| 10 → 100 моек | Блокировки записи SQLite в часы пик; отчёты без индексов | Один процесс |
| 100+ моек | Необходимость нескольких экземпляров → PostgreSQL обязателен | Отчёты за месяц → кеш или предагрегация; rate limiting в Redis |

### Путь масштабирования (по шагам)

1. PostgreSQL + Alembic + индексы.
2. `uvicorn --workers N` или несколько экземпляров за балансировщиком Render.
3. Health check `/health` (проверка `SELECT 1`), структурированные логи, мониторинг ошибок.
4. При необходимости: Redis (rate limit, кеш отчётов), фоновые задачи (бэкапы, уведомления).

---

## 20. Предложения по улучшению

Формат: **Польза · Сложность · Изменения · Зависимости · Риски**.

### P0 — Critical (до использования с реальными деньгами)

| # | Рекомендация | Польза | Сложность | Изменения | Зависимости | Риски |
|---|---|---|---|---|---|---|
| P0-1 | Постоянное хранилище: PostgreSQL или Persistent Disk | Данные не теряются | Средняя | `DATABASE_URL` из env, `render.yaml`, драйвер | Платный план или внешняя БД | Миграция существующих данных |
| P0-2 | Убрать `seed.py` из production-запуска | Нет публичного демо-админа | Низкая | `render.yaml:9` | — | Демо-стенд нужно вести отдельно |
| P0-3 | Часовые пояса (UTC в БД + зона мойки) | Правильные отчёты и время | Средняя | модели, `period_range`, `by_day`, фронтенд | P0-1 (лучше делать вместе с миграцией) | Пересчёт старых записей (сдвиг на смещение сервера) |
| P0-4 | Автоматические бэкапы | Восстановление после сбоя | Низкая или средняя | Cron или задача managed-БД | P0-1 | — |

### P1 — High

| # | Рекомендация | Польза | Сложность | Изменения | Риски |
|---|---|---|---|---|---|
| P1-1 | Alembic | Безопасные изменения схемы | Средняя | `alembic/`, удалить `upgrade_sqlite` после первой миграции | Нужно аккуратно «пометить» текущую схему (`alembic stamp`) |
| P1-2 | Rate limiting на `/auth/login` | Защита от перебора | Низкая | `slowapi` или таблица попыток | Ложные блокировки за общим NAT |
| P1-3 | Отзыв токенов (`token_version`) | «Выйти везде», смена пароля аннулирует токены | Низкая | поле в `users`, claim в JWT, проверка в `get_current_user` | — |
| P1-4 | Уникальная открытая смена + обработка `IntegrityError` | Нет дублей и 500 | Низкая | индекс, try/except | — |
| P1-5 | Тесты (pytest) для расчётов, RBAC, изоляции | Уверенность при изменениях | Средняя | `tests/` | — |
| P1-6 | Индексы на `records` | Скорость отчётов | Низкая | `__table_args__` + миграция | — |
| P1-7 | Закрепить версии зависимостей | Повторяемые сборки | Низкая | `requirements.txt` | Нужно периодически обновлять |

### P2 — Medium

| # | Рекомендация | Польза | Сложность |
|---|---|---|---|
| P2-1 | Свои исключения вместо `HTTPException` в сервисах + глобальный обработчик + логирование | Чистая архитектура, JSON вместо 500 text | Средняя |
| P2-2 | CI (GitHub Actions: ruff + pytest на каждый push) | Качество | Низкая |
| P2-3 | `/health` + структурированные логи + Sentry | Наблюдаемость | Низкая |
| P2-4 | Смена своего пароля пользователем | UX и безопасность | Низкая |
| P2-5 | Минимальная длина пароля мойщика 6–8 | Безопасность | Очень низкая |
| P2-6 | `PRAGMA foreign_keys=ON` (пока SQLite) | Целостность | Очень низкая |
| P2-7 | Заголовки безопасности (CSP и др.) | Защита от XSS и кликджекинга | Низкая (CSP потребует убрать inline-`onclick`) |
| P2-8 | Произвольный период отчёта и экспорт в Excel/CSV | Бухгалтерия | Средняя |
| P2-9 | Скидка или ручная цена у записи, редактирование записи в открытой смене | Гибкость | Низкая или средняя |
| P2-10 | Docker-образ | Переносимость | Низкая |

### P3 — Low

| # | Рекомендация | Польза |
|---|---|---|
| P3-1 | URL-роутинг на фронтенде (`#/reports`) | Работает кнопка «Назад», ссылки на страницы |
| P3-2 | Разбить `app.js` на ES-модули | Сопровождаемость |
| P3-3 | PWA (manifest + service worker) | Иконка на телефоне, работа при плохой связи |
| P3-4 | Уведомления владельцу в Telegram при закрытии смены | Контроль удалённо |
| P3-5 | AI: текстовая сводка дня или MCP-сервер «только чтение» для владельца | Аналитика (раздел 10) |
| P3-6 | Распознавание госномера по фото | Скорость ввода |
| P3-7 | Удалить `mn.py`, вынести бэкапы и промо-зависимости | Чистота репозитория |
| P3-8 | `/api/v1` | Версионирование, если появятся внешние клиенты (мобильное приложение) |

---

## 21. Технический словарь

Формат каждого термина: **Простыми словами** → **Профессионально** → **В этом проекте**.

| Термин | Простыми словами | Профессионально | В этом проекте |
|---|---|---|---|
| **API** | «Окно», через которое сайт просит данные у сервера | Программный интерфейс: набор HTTP-эндпоинтов с контрактом запросов и ответов | Всё под `/api/...`, 29 эндпоинтов |
| **Endpoint** | Один конкретный адрес API | Пара «HTTP-метод + путь» с обработчиком | `POST /api/records` — записать машину |
| **HTTP-метод** | Тип действия | GET — чтение, POST — создание или действие, PATCH — частичное изменение, DELETE — удаление | `PATCH /api/washers/5` меняет процент |
| **Статус-код** | Число-ответ «получилось или нет» | 2xx — успех, 4xx — ошибка клиента, 5xx — ошибка сервера | 409 — «Такой логин уже занят» |
| **REST** | Стиль построения API вокруг «ресурсов» | Ресурсы + стандартные методы + статусы, без состояния на сервере | `/washers`, `/prices`, `/records` |
| **JSON** | Текстовый формат данных | Сериализация объектов `{"ключ": значение}` | Все ответы API |
| **Backend** | Невидимая часть на сервере | Серверное приложение с бизнес-логикой и данными | Папка `app/` |
| **Frontend** | То, что видно в браузере | Клиентское приложение (HTML, CSS, JS) | Папка `frontend/` |
| **SPA** | Сайт из одной страницы, которая меняется без перезагрузки | Single Page Application: клиентский рендеринг, данные через API | `app.js`, функция `go()` |
| **Фреймворк** | Каркас, в который вписываешь свой код | Библиотека, управляющая потоком выполнения (IoC) | FastAPI |
| **ASGI** | Стандарт «как сервер разговаривает с Python-приложением» | Asynchronous Server Gateway Interface | Uvicorn ↔ FastAPI |
| **Uvicorn** | Программа, которая «держит» сайт в сети | ASGI-сервер на asyncio | `uvicorn app.main:app` |
| **Router** | Группа адресов по теме | `APIRouter` с префиксом и тегами | `router = APIRouter(prefix="/shifts")` |
| **Middleware** | Прослойка, через которую проходит каждый запрос | Обёртка над ASGI-приложением | В проекте нет |
| **Lifespan** | Код «при запуске и при остановке» | Контекст жизненного цикла приложения | Создание таблиц в `app/main.py:11` |
| **Dependency Injection (DI)** | Функция «получает нужное сама», ей не надо создавать это вручную | Внедрение зависимостей через `Depends` | `admin: AdminUser`, `db: DB` |
| **Слоистая архитектура** | Код разложен по «этажам» | Layered Architecture: presentation → service → data access | `api` → `services` → `repositories` |
| **Service Layer** | Место для правил бизнеса | Слой прикладной логики, независимый от транспорта | `services/records.add_record` |
| **Repository** | Место, где лежат запросы к базе | Паттерн инкапсуляции доступа к хранилищу | `repositories/shifts.get_open_shift` |
| **DTO / схема** | «Бланк» с обязательными полями | Data Transfer Object, валидируемая структура | `RecordIn`, `ReportOut` |
| **Pydantic** | Проверяльщик данных | Библиотека валидации и сериализации по аннотациям типов | `Field(gt=0, le=100000)` |
| **Валидация** | Проверка, что данные правильные | Проверка типа, диапазона и формата до бизнес-логики | Цена > 0 → иначе 422 |
| **База данных (БД)** | Электронный шкаф с таблицами | Система хранения и выборки данных | `moika.db` |
| **SQL** | Язык запросов к базе | Декларативный язык для реляционных СУБД | `SELECT ... GROUP BY washer_id` |
| **SQLite** | База данных в одном файле | Встраиваемая реляционная СУБД | `sqlite:///./moika.db` |
| **PostgreSQL** | «Взрослая» серверная база | Клиент-серверная СУБД с MVCC и репликацией | Рекомендуется для production |
| **ORM** | Работа с таблицами как с объектами Python | Object-Relational Mapping | SQLAlchemy, класс `Record` |
| **Модель** | Описание таблицы в коде | ORM-класс, отображаемый на таблицу | `class Shift(Base)` |
| **Сессия (Session)** | «Разговор» с базой на время запроса | Unit of Work, управляет транзакцией и объектами | `get_db()` |
| **Транзакция** | «Всё или ничего» | Атомарная группа операций (ACID) | Мойка и её админ создаются вместе |
| **commit / rollback** | «Сохранить» и «отменить» | Фиксация или откат транзакции | `db.commit()` в репозиториях |
| **flush** | Отправить в базу, но ещё не сохранять окончательно | Синхронизация сессии с БД внутри транзакции | `db.flush()` для получения `wash.id` |
| **Primary Key (PK)** | Уникальный номер строки | Первичный ключ | `id` в каждой таблице |
| **Foreign Key (FK)** | Ссылка на строку в другой таблице | Внешний ключ, ограничение ссылочной целостности | `records.shift_id → shifts.id` |
| **Индекс** | Оглавление для быстрого поиска | Структура (B-tree) для ускорения выборок | Есть только на `users.username` |
| **UNIQUE** | «Не может повторяться» | Ограничение уникальности | Логин |
| **NULL** | «Пусто, значения нет» | Отсутствие значения | `closed_at IS NULL` — смена открыта |
| **One-to-Many** | «Одному принадлежит много» | Связь 1:N через FK | Смена → много машин |
| **JOIN** | Склеить строки двух таблиц | Соединение таблиц по условию | `LEFT JOIN records` в истории смен |
| **GROUP BY / агрегаты** | Сгруппировать и посчитать | Группировка с `COUNT`, `SUM` | Выручка по мойщикам |
| **N+1** | Много мелких запросов вместо одного | Антипаттерн ленивой загрузки связей в цикле | Решено через `joinedload` |
| **joinedload** | «Сразу подгрузи связанное» | Жадная загрузка связи через JOIN | `options(joinedload(Record.washer))` |
| **Миграция** | Инструкция «как изменить таблицы» | Версионированное изменение схемы | Нет Alembic; есть `upgrade_sqlite()` |
| **Alembic** | Инструмент миграций | Система миграций для SQLAlchemy | Рекомендуется |
| **Денормализация / снимок** | Скопировать данные, чтобы они не менялись | Хранение копии атрибутов на момент события | `Record.price`, `Record.percent` |
| **Soft delete** | «Спрятать вместо удаления» | Логическое удаление флагом | `Service.is_active = False` |
| **Мультиарендность (multi-tenancy)** | Один сайт — много независимых клиентов | Изоляция данных арендаторов в общей БД | `wash_id` во всех таблицах |
| **IDOR** | Подставить чужой номер и увидеть чужое | Insecure Direct Object Reference | Защищено фильтром `wash_id` |
| **Аутентификация** | Проверка «кто ты» | Подтверждение личности | Логин и пароль → JWT |
| **Авторизация** | Проверка «что тебе можно» | Контроль доступа | `require_admin` |
| **RBAC** | Права по должности | Role-Based Access Control | superadmin / admin / washer |
| **JWT** | Подписанный «пропуск» | JSON Web Token: header.payload.signature | `{"sub": "2", "exp": ...}` |
| **Access token** | Пропуск для запросов | Короткоживущий токен доступа | Живёт 7 дней |
| **Refresh token** | Пропуск, чтобы получить новый пропуск | Долгоживущий токен обновления | Нет в проекте |
| **Bearer** | «Предъявитель» | Схема передачи токена в заголовке `Authorization` | `Authorization: Bearer eyJ...` |
| **OAuth 2.0** | Стандарт выдачи токенов | Фреймворк авторизации (RFC 6749) | Используется только Password Flow |
| **HS256** | Способ подписи токена одним секретом | HMAC-SHA256 | `JWT_ALGORITHM = "HS256"` |
| **Хеш пароля** | Необратимый «отпечаток» пароля | Односторонняя функция с солью | Argon2 |
| **Argon2** | Медленный и защищённый способ хешировать | Memory-hard KDF, победитель PHC | `PasswordHash.recommended()` |
| **Соль** | Случайная добавка к паролю | Уникальное значение против rainbow-таблиц | Внутри строки хеша |
| **Секрет / .env** | Скрытые настройки | Конфиденциальная конфигурация вне кода | `JWT_SECRET_KEY` |
| **XSS** | Внедрение чужого скрипта на страницу | Cross-Site Scripting | Защита — `esc()` |
| **SQL Injection** | Внедрение SQL через поле ввода | Атака на конкатенацию запросов | Защита — ORM и параметры |
| **CSRF** | Чужой сайт делает действия от вашего имени | Cross-Site Request Forgery | Не применимо (токен не в cookie) |
| **CORS** | Разрешения для запросов с других сайтов | Cross-Origin Resource Sharing | Не нужен (один origin) |
| **Rate limiting** | Ограничение числа попыток | Ограничение частоты запросов | Нет; нужно на логин |
| **HTTPS / TLS** | Зашифрованное соединение | Транспортное шифрование | Даёт Render |
| **Синхронный код** | Делает по одному делу и ждёт | Блокирующие вызовы | Все обработчики `def` |
| **async/await** | Можно ждать, не блокируя других | Кооперативная многозадачность на корутинах | `lifespan`, Uvicorn |
| **Event loop** | Диспетчер задач | Цикл событий asyncio | Внутри Uvicorn |
| **Thread pool** | Набор помощников для блокирующей работы | Пул потоков для sync-кода | Так FastAPI выполняет `def`-обработчики |
| **Concurrency и Parallelism** | «Много дел вперемешку» и «много дел одновременно» | Конкурентность и параллелизм | Потоки + GIL |
| **Connection pool** | Запас готовых соединений с базой | Переиспользование соединений | `QueuePool` SQLAlchemy |
| **Race condition** | Два действия одновременно мешают друг другу | Состояние гонки | Две открытые смены |
| **Кеш** | Временная копия для скорости | Хранилище быстрого доступа | Только браузерный (`?v=2`) |
| **Redis** | Очень быстрая база в памяти | In-memory key-value хранилище | Нет в проекте |
| **Celery** | Исполнитель задач «в фоне» | Распределённая очередь задач | Нет в проекте |
| **LLM** | Нейросеть, которая пишет текст | Large Language Model | Нет в проекте |
| **MCP** | Стандарт подключения AI к инструментам | Model Context Protocol (Host, Client, Server; Tools, Resources, Prompts) | Нет в проекте |
| **TTS** | Озвучка текста | Text-to-Speech | edge-tts в `promo/voice.py` |
| **localStorage** | «Блокнот» браузера | Web Storage API, данные по origin | `token`, `page`, `selWasher` |
| **fetch** | Как браузер отправляет запрос | Web API для HTTP-запросов | `api()` в `app.js` |
| **innerHTML** | Вставить HTML-разметку в элемент | Свойство DOM для замены содержимого | Рендеринг всех страниц |
| **Адаптивность** | Сайт удобен и на телефоне, и на ПК | Responsive design, медиазапросы | `@media (max-width: 860px)` |
| **PaaS** | Хостинг, где не нужно настраивать сервер | Platform as a Service | Render.com |
| **Blueprint** | Файл-инструкция для хостинга | Infrastructure as Code для Render | `render.yaml` |
| **Эфемерный диск** | Диск, который очищается при перезапуске | Непостоянная файловая система контейнера | Причина потери `moika.db` |
| **Environment variable** | Настройка, передаваемая программе снаружи | Переменная окружения процесса | `JWT_SECRET_KEY`, `PORT` |
| **CI/CD** | Автопроверка и автодеплой | Continuous Integration / Delivery | Нет в проекте |
| **Docker** | «Коробка» с программой и всем окружением | Контейнеризация | Нет в проекте |
| **Health check** | «Ты жив?» для сервера | Эндпоинт проверки работоспособности | Нет в проекте |
| **Unit / Integration / E2E тест** | Проверка функции / связки / всего сценария | Уровни пирамиды тестирования | Тестов нет |
| **Fixture** | Подготовка данных для теста | Переиспользуемое окружение теста (pytest) | Пример в разделе 17 |
| **SOLID, DRY, KISS, YAGNI** | Правила хорошего кода | Принципы проектирования | Оценка в разделе 18 |
| **Технический долг** | «Сделали быстро, потом надо доделать» | Накопленные компромиссы в коде | Миграции, тесты, часовые пояса |
| **SPOF** | Одна поломка роняет всё | Single Point of Failure | Файл SQLite, один процесс |
| **Горизонтальное и вертикальное масштабирование** | Больше серверов или мощнее сервер | Horizontal / Vertical scaling | Горизонтальное невозможно с SQLite |
| **Смена** | Рабочий день мойки | Сущность `Shift` с `opened_at`/`closed_at` | «Начать день» / «Закрыть день» |
| **Доля мойщика и админа** | Сколько получает мойщик и владелец | `price × percent / 100` и остаток | `washer_share`, `admin_share` |
| **К выплате** | Сколько отдать мойщику | `washer_share − advances` | `to_pay` |
| **Прибыль** | Что остаётся владельцу | `Σ admin_share − expenses` | `profit` |

---

## 22. Итоговая техническая оценка

Критерии: соответствие задаче, распространённые инженерные практики, готовность выдержать реальную эксплуатацию. Оценки — экспертное мнение по коду. Нагрузочных тестов и измерений не проводилось.

| Область | Оценка | Обоснование |
|---|---|---|
| Архитектура | **7/10** | Чёткие слои api/services/repositories, DI, изоляция арендаторов. Минус: сервисы зависят от `HTTPException`, нет абстракции для смены БД |
| Качество кода | **7/10** | Короткие функции, единый стиль, типизация, понятные комментарии. Минусы: пустой `mn.py`, `**data` в `create_record`, дублирование `save()`, монолитный `app.js` |
| База данных | **5/10** | Продуманный снимок цен, агрегаты в SQL, нет N+1. Нет индексов по `records`, FK не проверяются, нет уникальности открытой смены, нет миграций, время без зоны |
| Безопасность | **5/10** | Argon2, JWT с обязательным `exp`, проверка пользователя на каждом запросе, RBAC, защита от IDOR, экранирование XSS. Нет rate limiting, нет отзыва токенов, на Render публичная демо-учётка |
| Производительность | **6/10** | Для одной мойки с запасом. Не хватает индексов и пагинации; на экране смены много повторных запросов |
| Масштабируемость | **3/10** | SQLite и один процесс, горизонтальное масштабирование невозможно |
| DevOps | **3/10** | Есть `render.yaml`, но данные теряются при перезапуске; нет CI/CD, Docker, health-check, логирования, бэкапов |
| Тестирование | **1/10** | Тестов нет вообще |
| Документация | **5/10** | Хорошие docstring и комментарии, Swagger. README не было (закрывается этим документом) |
| Готовность к Production | **3/10** | Как MVP или демо — да. Для реальных денег нужен минимум P0 из раздела 20 |

### Сильные стороны
* Чистая слоистая структура, которую легко читать и расширять.
* Правильная бизнес-модель: копирование цены и процента в запись, блокировка закрытой смены, мягкое удаление.
* Мультиарендность с последовательной фильтрацией по `wash_id` во всех репозиториях.
* Мгновенное отключение пользователя или мойки даже при действующем токене.
* Современный стек: FastAPI, SQLAlchemy 2.0 style, Pydantic v2, Argon2.
* Агрегации выполняются в SQL, N+1 закрыт `joinedload`.
* Лёгкий фронтенд без сборки, рассчитанный на телефон, с защитой от XSS.

### Слабые стороны
* На Render (бесплатный план) данные стираются при каждом перезапуске, а каждый запуск создаёт демо-админа.
* Время хранится без часового пояса, поэтому на сервере в UTC отчёты и время в интерфейсе сдвигаются на 5 часов.
* Нет тестов, CI, миграций, индексов, rate limiting и логирования.
* SQLite не проверяет внешние ключи, а уникальность открытой смены нигде не гарантируется.

---

## 23. Проверка полноты и достоверности

### Все разделы промта

| Раздел | Есть | Диаграммы |
|---|---|---|
| 1. Общая информация | ✅ | — |
| 2. Tech Stack (с таблицей) | ✅ | — |
| 3. Архитектура | ✅ | Архитектурная диаграмма, sequence жизненного цикла запроса |
| 4. Структура | ✅ | Дерево директорий |
| 5. База данных | ✅ | ERD |
| 6. Функциональности | ✅ | Sequence (вход, закрытие смены), flowchart (запись машины, `build_report`) |
| 7. Библиотеки | ✅ | — |
| 8. Redis | ✅ (отсутствует, объяснено) | — |
| 9. Celery | ✅ (отсутствует, объяснено) | Теоретический жизненный цикл задачи |
| 10. AI / MCP | ✅ (отсутствует, объяснено) | Гипотетическая схема MCP |
| 11. API | ✅ все 29 эндпоинтов | — |
| 12. Безопасность | ✅ | Flowchart RBAC |
| 13. Производительность | ✅ | — |
| 14. Frontend | ✅ | Flowchart цикла пользователя |
| 15. Интеграции | ✅ | — |
| 16. DevOps | ✅ | Диаграмма инфраструктуры |
| 17. Тестирование | ✅ | — |
| 18. Качество кода | ✅ 14 проблем с файлами, строками и решениями | — |
| 19. Масштабирование | ✅ | — |
| 20. Улучшения P0–P3 | ✅ | — |
| 21. Словарь | ✅ ~100 терминов | — |
| 22. Оценка | ✅ | — |

### Что изучено

Все файлы `app/**`: `main.py`, api ×9, services ×9, repositories ×9, schemas ×9, `models`, `db`, `auth`. Также `frontend/*` (`index.html` полностью; `app.js` по всем функциям и ключевым участкам; `style.css` по медиазапросам), `seed.py`, `create_superadmin.py`, `render.yaml`, `requirements.txt`, `.env.example`, `.gitignore`, заголовки скриптов `promo/*.py`, фактическая схема `moika.db` (только чтение) и список пакетов `.venv`.

### Что невозможно подтвердить
* Реальное состояние сервиса на Render (URL, логи, переменные): доступа нет.
* Покрытие тестами: тестов нет.
* Производительность под нагрузкой: тесты не проводились, все оценки теоретические.
* Git-история: папка проекта не является git-репозиторием.
* Содержимое `.env` намеренно не включено в документ.

### Не придумано
Все утверждения о технологиях подтверждены импортами в коде или файлами конфигурации. Redis, Celery, AI, MCP, Docker, CI/CD, платёжные и уведомительные интеграции в проекте **отсутствуют**, и это явно указано в соответствующих разделах. Примеры JSON-ответов в разделе 11 иллюстративные; их структура взята из Pydantic-схем.

---

## 24. Что изменилось после этого документа (02.12.2026)

> Разделы 1–23 описывают проект на 01.12.2026. Ниже — что добавлено позже. Где старый текст расходится с этим разделом, верен этот раздел.

### Касса и долги
- У каждой машины есть способ оплаты: наличные, перевод или долг (`records.payment`). Долг требует номер машины.
- При закрытии смены админ вводит фактическую сумму в кассе, сайт показывает недостачу или излишек (`shifts.cash_expected/cash_actual`).
- Остаток кассы переходит на следующую смену (`shifts.opening_cash`). Есть инкассация (`collections`) и оплата долгов.
- Страница «Касса» и API `/api/cash/*`.

### ИИ-помощник (Groq, `openai/gpt-oss-120b`)
- После закрытия смены ИИ в фоне ищет подозрительное: недостачи, удалённые записи, падение числа машин, большие расходы.
- Чат с владельцем: ИИ сам вызывает 10 инструментов только для чтения (Function Calling).
- Цифры всегда считает база, ИИ их только объясняет. Ключ хранится в `GROQ_API_KEY`, без ключа ИИ выключен.
- Код: `app/services/ai.py`, API `/api/ai/*`.

### Этап 1 «Production Ready»
| Было (раздел 18–20) | Стало |
|---|---|
| Время сервера, на Render сдвиг на 5 часов | `app/core/clock.py`: всё время по `TIMEZONE` (Asia/Dushanbe) |
| Путь к базе зашит в код | `DATABASE_URL` в настройках; поддержан PostgreSQL (`psycopg`), `render.yaml` создаёт базу Render |
| Демо-админ на Render при каждом запуске | `seed.py --if-demo` работает только при `DEMO_MODE=1` |
| Пароль суперадмина в командной строке | Берётся из `SUPERADMIN_LOGIN` / `SUPERADMIN_PASSWORD` |
| Можно открыть две смены | Уникальный частичный индекс `uq_shifts_one_open` |
| Двойная запись машины | Заголовок `Idempotency-Key` и индекс `uq_records_client_key` |
| Можно удалить аванс или расход закрытой смены | Запрещено; ошибку исправляют записью с минусом и причиной (`app/services/history_lock.py`) |
| Нет журнала действий | `audit_events` + страница «Касса → Журнал действий» + `GET /api/audit` |
| Нет защиты от подбора пароля | 5 неудачных попыток за 15 минут — блокировка (`login_attempts`) |
| Токен не отзывается | `users.token_version`: смена пароля и «Выйти везде» (`POST /api/auth/logout-all`) |
| Нет индексов | Индексы по мойке и датам у `records`, `shifts`, `advances`, `expenses`, `audit_events` |
| Внешние ключи SQLite не проверяются | `PRAGMA foreign_keys = ON` |
| Нет бэкапов | Копия SQLite в `backups/` при каждом запуске (хранится 10 последних) |
| Ошибки 500 текстом | Общие обработчики: JSON-ответ, `IntegrityError` → 409 |
| Нет health check | `GET /api/health`, подключён в `render.yaml` |
| Нет тестов | 21 автотест `pytest` (`tests/`): деньги, касса, изоляция моек, роли, безопасность, время |

Запуск тестов: `pip install -r requirements-dev.txt`, затем `pytest`. Тесты используют временную базу и не трогают `moika.db`.

### Ещё не сделано из Этапа 1
- **Alembic.** Для SQLite старые базы обновляет `upgrade_sqlite()`, для новой PostgreSQL таблицы создаёт `create_all`. Миграции понадобятся при первом изменении схемы уже работающей PostgreSQL.
- **Деньги в целых сомони.** Переход на `Numeric` или дирамы отложен.
- **Пересчёт времени старых записей.** Старые записи на вашем компьютере уже в местном времени, их пересчитывать не нужно.

