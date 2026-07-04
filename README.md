# Subscription Verification Bot

Telegram-бот для проверки подписки на канал, выдачи материалов после подтверждения подписки и администрирования регистраций по городским старт-ссылкам.

## Возможности

- Проверка подписки пользователя через Telegram Bot API.
- Выдача ссылки на материалы только после подтвержденной подписки.
- Регистрация пользователей по специальным `/start`-ссылкам с payload локации.
- Поддержка отдельных каналов для городов через `admin_link`.
- Справочник городов РФ с генерацией и импортом CSV.
- Админские команды для статистики, рассылок, управления городами и ссылками.
- Розыгрыши: регистрация участника по event-коду и выбор победителя.
- Опциональная отправка контактов в Bitrix24 и AmoCRM.

## Технологии

- Python 3.10+
- `python-telegram-bot`
- SQLite
- `aiosqlite`
- `aiohttp`
- `python-dotenv`

## Быстрый старт

1. Создайте виртуальное окружение:

```bash
python -m venv .venv
source .venv/bin/activate
```

2. Установите зависимости:

```bash
pip install -r requirements.txt
```

3. Создайте локальный `.env`:

```bash
cp .env.example .env
```

4. Заполните обязательные переменные:

```env
BOT_TOKEN=...
BOT_USERNAME=...
CHANNEL_ID=...
CHANNEL_USERNAME=...
```

5. Запустите бота:

```bash
python main.py
```

## Запуск через Docker

Проект запускается как Telegram polling bot, поэтому HTTP-порт не используется и пробрасывать порты не нужно. Данные SQLite сохраняются в `/app/data`.

1. Подготовьте `.env`:

```bash
cp .env.example .env
```

Заполните обязательные переменные: `BOT_TOKEN`, `BOT_USERNAME`, `ADMIN_USERNAMES`, `CHANNEL_ID`, `MATERIALS_LINK`, `CONFERENCE_LINK`. Реальные токены и ключи храните только в локальном `.env`.

2. Соберите образ:

```bash
docker build -t subscription-verification-bot .
```

3. Запустите контейнер через `docker run`:

```bash
docker run --rm --env-file .env \
  -e DATABASE_PATH=/app/data/users.db \
  -e LOCATIONS_DB_PATH=/app/data/locations.db \
  -v subscription_verification_bot_data:/app/data \
  --name subscription-verification-bot \
  subscription-verification-bot
```

4. Или запустите через Docker Compose:

```bash
docker compose up --build
```

В Compose используется именованный volume `bot_data` для SQLite-баз. Порты не пробрасываются, потому что бот работает через Telegram long polling.

Полезные команды:

```bash
docker compose logs -f
docker compose down
docker compose down -v  # остановить и удалить volume с SQLite-данными
```

Команда запуска внутри контейнера:

```bash
python main.py
```

## Переменные окружения

| Переменная | Описание | Обязательная |
| --- | --- | --- |
| `BOT_TOKEN` | Токен Telegram-бота от BotFather | да |
| `BOT_USERNAME` | Username бота без `@`, нужен для генерации ссылок | да |
| `ADMIN_ID` | Telegram ID администратора для служебных команд | нет |
| `ADMIN_USERNAMES` | Usernames администраторов через запятую, без `@` | да |
| `CHANNEL_ID` | ID основного канала для проверки подписки | да |
| `CHANNEL_USERNAME` | Username основного канала | нет |
| `CHANNEL_LINK` | Ссылка на основной канал | нет |
| `MATERIALS_LINK` | Ссылка на группу или страницу с материалами | да |
| `CONFERENCE_LINK` | Ссылка на регистрацию конференции | да |
| `DATABASE_PATH` | Путь к базе пользователей | нет |
| `LOCATIONS_DB_PATH` | Путь к базе локаций | нет |
| `LOG_LEVEL` | Уровень логирования | нет |
| `BITRIX_ENABLED` | Включение интеграции Bitrix24 | нет |
| `BITRIX_WEBHOOK` | Webhook Bitrix24 | нет |
| `AMOCRM_ENABLED` | Включение интеграции AmoCRM | нет |
| `AMOCRM_API_URL` | URL API AmoCRM | нет |
| `AMOCRM_API_TOKEN` | Access token AmoCRM | нет |

## Основные команды

### Пользовательские

- `/start <payload>` - регистрация пользователя по специальной ссылке.
- `/help` - справка по доступным действиям.

### Админские

- `/admin` - статистика пользователей и управление уведомлениями.
- `/update_links <год> <месяц>` - обновить старт-ссылки для городов РФ.
- `/import_ru_cities [путь]` - импортировать города из CSV.
- `/generate_ru_cities_csv [путь]` - сгенерировать CSV городов.
- `/setcityadmin <город> <код_региона> <username>` - назначить администратора города.
- `/setcitylink <город> <код_региона> <ссылка_на_канал>` - назначить канал для проверки подписки по городу.
- `/cityinfo <город>` - показать данные города и его ссылку.
- `/roll_winner <код_ивента>` - выбрать победителя розыгрыша.
- `/broadcast` - отправить рассылку пользователям городов, где текущий пользователь назначен администратором.

## Данные

Проект использует две SQLite-базы:

- `users.db` - пользователи, статусы подписки, уведомления, участники розыгрышей.
- `locations.db` - справочники стран, регионов, городов и городских старт-ссылок.

По умолчанию базы создаются в `./data`. Файлы баз данных не публикуются в репозиторий.

## CSV городов

Файл `files/ru_cities.csv` используется для импорта городов РФ. Ожидаемые поля:

- `name`
- `region_code`
- `city_code`
- `phone_city_code`
- `phone_country_code`

Импорт выполняется командой:

```text
/import_ru_cities files/ru_cities.csv
```

## Безопасность

- Не публикуйте `.env`, SQLite-базы и локальные IDE-файлы.
- После случайной публикации токена Telegram или CRM сразу перевыпустите токен.
- Для проверки приватных Telegram-каналов бот должен быть участником канала с достаточными правами.
