# Musicbot v2 — production architecture

Telegram-бот для поиска/скачивания музыки с разделением на процессы.

## Архитектура

```
┌─────────────┐     ┌─────────────┐     ┌──────────────┐
│  aiogram    │────▶│   Redis     │◀────│  arq worker  │
│  (main.py)  │     │  queue +   │     │ (download,   │
│             │     │  caches     │     │  trim, shazam)│
└──────┬──────┘     └─────────────┘     └──────┬───────┘
       │                                        │
       └────────────────┬───────────────────────┘
                        ▼
                 ┌─────────────┐
                 │ PostgreSQL  │
                 └─────────────┘
```

| Компонент | Было | Стало |
|-----------|------|-------|
| БД | SQLite | PostgreSQL (asyncpg, connection pool) |
| Кэши (search, track_ref, promo) | TTLCache in-memory | Redis |
| FSM storage | Memory | RedisStorage |
| Скачивание / обрезка / shazam | В процессе бота | arq worker (отдельный процесс) |
| Логи | print | structlog JSON |

## Структура

```
musicbot/
  config.py          # pydantic-settings
  logging_setup.py
  tariffs.py
  states.py
  keyboards.py
  redis_client.py
  db/
    pool.py          # asyncpg pool + schema
    repository.py    # все SQL-запросы
  services/
    audio.py         # yt-dlp download + ffmpeg trim
    search.py
    recognize.py     # AudD
    lyrics.py        # Genius
    robokassa.py
    access.py        # тарифы / лимиты
    queue.py         # enqueue + wait arq jobs
  workers/
    settings.py
    tasks.py         # arq tasks
  handlers/          # aiogram routers
  main.py            # bot entry
  worker_main.py     # worker entry
```

## Запуск

### 1. Инфраструктура

```bash
docker compose up -d   # postgres + redis
```

### 2. Зависимости

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# системный ffmpeg обязателен
# apt install ffmpeg   /   brew install ffmpeg
```

### 3. Конфиг

```bash
cp .env.example .env
# заполни BOT_TOKEN, ADMIN_ID, DATABASE_URL, REDIS_URL, ключи API
```

### 4. Процессы

**Терминал 1 — воркер:**
```bash
arq musicbot.workers.tasks.WorkerSettings
# или: python -m musicbot.worker_main
```

**Терминал 2 — бот:**
```bash
python -m musicbot.main
```

## Миграция с SQLite

Старый `database.db` не совместим. Схема создаётся автоматически при старте (`init_db`).  
При необходимости можно написать одноразовый скрипт экспорта → INSERT.

## Метрики / логи

- Все логи — JSON (structlog), удобно для Loki/ELK.
- Воркер и бот пишут с разным `logger` name.
- Базовые счётчики можно добавить через `prometheus-client` (уже в requirements).

## Что осталось «как было» по фичам

Поиск, URL-скачивание, Stars + Робокасса, промокоды, избранное, плейлисты (Premium), обрезка, распознавание, тексты (Genius), рефералка, админ-панель (статистика, рассылка, выдача Premium, промокоды).

Тяжёлые операции (download / trim / recognize) уходят в очередь arq — бот не блокируется и не падает при пике.
