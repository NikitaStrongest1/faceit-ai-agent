# FACEIT AI Agent

Статистика CS2 игроков FACEIT: импорт матчей в PostgreSQL (локально или Supabase),
фильтры по периоду, числу матчей и карте, сравнение игроков и периодов,
сильные и слабые стороны по правилам и советы ИИ (OpenAI).

## Установка

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Заполните `.env`:

| Переменная | Что это |
|---|---|
| `FACEIT_API_KEY` | ключ FACEIT Data API, обязательно |
| `OPENAI_API_KEY` | ключ OpenAI, нужен только для `/ai-advice` |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL. Для Supabase: Session pooler, порт 5432, `DB_NAME=postgres`, пользователь `postgres.<id проекта>` |
| `DB_SSLMODE` | `require` для Supabase, пусто для локальной базы |
| `OPENAI_MODEL` | необязательно, по умолчанию `gpt-4.1-mini` |
| `AUTO_SYNC_MATCHES` | сколько матчей грузить для нового игрока, по умолчанию 100 |

Transaction pooler Supabase (порт 6543) не подходит: psycopg использует prepared statements.

Создать или обновить схему базы (можно запускать повторно, данные не теряются):

```bash
.venv/bin/python create_db.py
```

## Запуск API

```bash
.venv/bin/uvicorn app.main:app --reload
```

Интерактивная документация: http://127.0.0.1:8000/docs

## Эндпоинты

Фильтры для статистики: `from`, `to` (YYYY-MM-DD), `days` (последние N дней),
`last_n` (последние N матчей), `map` (например `de_mirage`). Работают вместе:
`?from=2026-11-01&to=2026-11-30&last_n=30`.

| Метод | Путь | Что возвращает |
|---|---|---|
| GET | `/api/players/{nickname}` | профиль, уровень, ELO, история ELO, сколько матчей в базе |
| POST | `/api/players/{nickname}/sync?full=true&force=true` | загрузка новых матчей; `full` — вся история |
| GET | `/api/players/{nickname}/stats` | все показатели: K/D, K/R, ADR, HS%, entry, клатчи 1v1/1v2, гранаты, флешки, снайперка, мультикиллы, «на раунд» |
| GET | `/api/players/{nickname}/maps` | показатели по каждой карте |
| GET | `/api/players/{nickname}/matches` | список матчей с результатом и статистикой |
| GET | `/api/compare?a=&b=` | два игрока с одними фильтрами: таблица A / B / разница, кто лучше, общие карты, форма по матчам |
| GET | `/api/players/{nickname}/compare-periods?a_from=&a_to=&b_from=&b_to=` | один игрок, два периода |
| GET | `/api/players/{nickname}/insights` | 3 сильные стороны, 3 зоны роста, роль, что брать и банить по картам |
| POST | `/api/players/{nickname}/ai-advice` | советы ИИ. Тело: `{"last_n": 50, "map": null, "question": "..."}` |
| GET | `/api/benchmarks/{skill_level}` | нормы показателей для уровня |

Новый игрок загружается автоматически при первом запросе. Ошибки приходят в виде
`{"error": {"code": "...", "message": "..."}}`: `player_not_found` (404),
`player_not_synced` (404), `faceit_rate_limit` (429), `ai_unavailable` (503).

Ответы ИИ кэшируются в базе на сутки. Нормы для сильных и слабых сторон пока
фиксированные (`DEFAULT_BENCHMARKS` в `services/stats_service.py`). Когда в базе
будет 10+ игроков одного уровня с 20+ матчами, нормы считаются по ним.
Правила лежат списком `RULES` в `services/insights.py`.

## Консольный режим

```bash
.venv/bin/python main.py
```

## Тесты

```bash
.venv/bin/python -m pytest
```

Тесты не ходят в сеть и базу: FACEIT подменён сохранённым ответом
`tests/fixtures/match_stats.json`, база подменена в тестах API.
