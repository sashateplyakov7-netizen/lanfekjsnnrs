# Production refactor (v2)

## Что сделано

1. **PostgreSQL вместо SQLite**
   - `asyncpg` connection pool (`min_size=2`, `max_size=20`)
   - Единая схема в `db/pool.py`, все запросы в `db/repository.py`
   - Индексы по user_id, invoice_id, tariff, expiry

2. **Redis**
   - Кэш поиска, track_ref (короткие id для callback_data), активированные промокоды
   - FSM storage (`RedisStorage`) — состояния переживают рестарт бота
   - Очередь arq

3. **arq worker**
   - `task_download_audio`, `task_trim_audio`, `task_recognize`
   - Бот только ставит job и ждёт result; ffmpeg/yt-dlp крутятся в отдельном процессе
   - `max_jobs=5`, `job_timeout=120`

4. **Логирование**
   - structlog → JSON в stdout
   - Разные logger names по модулям

5. **Многофайловая структура**
   - handlers/* по доменам
   - services/* для бизнес-логики
   - config через pydantic-settings

6. **docker-compose** для Postgres + Redis

## Как запустить

См. README.md
