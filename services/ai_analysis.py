"""ИИ-ассистент: советы по скиллу и картам на основе уже посчитанных цифр.

Ключ OpenAI используется только на сервере. Ответы кэшируются в таблице
ai_advice_cache на сутки, чтобы не тратить деньги на одинаковые запросы.
"""

import hashlib
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from services.database import get_connection

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

DEFAULT_MODEL = "gpt-4.1-mini"
CACHE_HOURS = 24
PROMPT_VERSION = 1


class AIUnavailableError(Exception):
    """Нет ключа OpenAI, ключ недействителен или сервис недоступен."""


SYSTEM_PROMPT = """Ты тренер и аналитик CS2 на FACEIT. Отвечай на русском языке.
Опирайся только на переданные цифры и ярлыки. Не придумывай данные.
Пиши конкретно: что делать на тренировке и в матчах, с цифрами игрока."""

USER_TEMPLATE = """Данные игрока {nickname} (фильтр: {filter}).

Статистика:
{stats}

Сравнение с нормой для уровня (above / normal / below):
{ratings}

Найденные правилами сильные стороны: {strengths}
Зоны роста: {weaknesses}
Роли: {roles}

Статистика по картам:
{maps}
Совет по картам от правил: {map_note}

{question_block}
Структура ответа:
1. Общая оценка от 1 до 10 и одна фраза почему.
2. Три сильные стороны с цифрами.
3. Три главные зоны роста, по каждой: что не так (цифра) и 2–3 конкретных упражнения или привычки.
4. Карты: какие брать, какие банить и почему.
5. План на ближайшие 10 матчей в 3–5 пунктах."""


STAT_KEYS = (
    "matches", "rounds", "win_rate", "kd", "kr", "adr", "hs_percent",
    "entry_rate", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1", "clutch_1v2", "utility_per_round", "utility_damage_per_round",
    "utility_success_rate", "flashes_per_round", "flash_success_rate",
    "enemies_flashed_per_round", "sniper_kill_share", "multikills_per_round",
    "mvps_per_match",
)


LANGUAGE_NOTE = {
    "en": "Answer in English. Keep CS2 terms (K/D, ADR, entry, clutch) as is.\n",
}


def build_prompt(stats, insights, map_stats, question=None, language="ru"):
    compact_stats = {k: stats.get(k) for k in STAT_KEYS}
    ratings = {
        m: {"value": r["value"], "level": r["level"]}
        for m, r in insights.get("ratings", {}).items()
    }
    maps = [
        {k: m.get(k) for k in ("map", "matches", "win_rate", "kd", "adr")}
        for m in (map_stats or [])
    ]

    question_block = f"Вопрос игрока: {question}\nОтветь на него в начале.\n" if question else ""

    return LANGUAGE_NOTE.get(language, "") + USER_TEMPLATE.format(
        nickname=stats.get("filter", {}).get("nickname"),
        filter=json.dumps(stats.get("filter", {}), ensure_ascii=False),
        stats=json.dumps(compact_stats, ensure_ascii=False, default=str),
        ratings=json.dumps(ratings, ensure_ascii=False),
        strengths=", ".join(s["label"] for s in insights.get("strengths", [])) or "нет",
        weaknesses=", ".join(s["label"] for s in insights.get("weaknesses", [])) or "нет",
        roles=", ".join(s["label"] for s in insights.get("roles", [])) or "нет",
        maps=json.dumps(maps, ensure_ascii=False, default=str),
        map_note=insights.get("maps", {}).get("note", ""),
        question_block=question_block,
    )


def _cache_key(model, prompt):
    raw = f"{PROMPT_VERSION}|{model}|{prompt}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _cache_get(key):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT response, created_at FROM ai_advice_cache
            WHERE cache_key = %s AND created_at > now() - make_interval(hours => %s);
            """,
            (key, CACHE_HOURS),
        ).fetchone()
    return row


def _cache_set(key, response):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO ai_advice_cache (cache_key, response) VALUES (%s, %s)
            ON CONFLICT (cache_key) DO UPDATE
            SET response = EXCLUDED.response, created_at = now();
            """,
            (key, response),
        )


def _call_openai(model, prompt, instructions=SYSTEM_PROMPT):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise AIUnavailableError("OPENAI_API_KEY не задан в .env")

    from openai import OpenAI, OpenAIError

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=model,
            instructions=instructions,
            input=prompt,
        )
    except OpenAIError as error:
        raise AIUnavailableError(f"OpenAI: {error}") from error

    return response.output_text


def get_ai_advice(stats, insights, map_stats, question=None, use_cache=True, language="ru"):
    """Советы ИИ. Возвращает dict с текстом и признаком кэша."""

    model = os.getenv("OPENAI_MODEL") or DEFAULT_MODEL
    prompt = build_prompt(stats, insights, map_stats, question, language)
    key = _cache_key(model, prompt)

    if use_cache:
        cached = _cache_get(key)
        if cached:
            return {"model": model, "cached": True, "created_at": cached[1], "advice": cached[0]}

    instructions = SYSTEM_PROMPT
    if language == "en":
        instructions = SYSTEM_PROMPT.replace("Отвечай на русском языке.", "Answer in English.")
    text = _call_openai(model, prompt, instructions)
    _cache_set(key, text)
    return {"model": model, "cached": False, "created_at": None, "advice": text}


def analyze_player(stats):
    """Старый простой вариант для совместимости."""

    prompt = (
        "Проанализируй статистику игрока CS2 и дай оценку, сильные и слабые "
        f"стороны и рекомендации:\n{json.dumps(stats, ensure_ascii=False, default=str)}"
    )
    return _call_openai(os.getenv("OPENAI_MODEL") or DEFAULT_MODEL, prompt)
