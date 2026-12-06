"""ИИ-ассистент: советы по скиллу и картам на основе уже посчитанных цифр.

Ключ OpenAI используется только на сервере. Ответы кэшируются в таблице
ai_advice_cache на сутки, чтобы не тратить деньги на одинаковые запросы.
"""

import hashlib
import json
import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

from services.database import get_connection
from services.training import describe_for_prompt

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)

# gpt-6-luna: самая дешёвая актуальная модель OpenAI ($0.10 / $0.50 за 1M токенов),
# одна полная консультация стоит меньше $0.002
DEFAULT_MODEL = "gpt-6-luna"
DEFAULT_REASONING_EFFORT = "low"
CACHE_HOURS = 24
PROMPT_VERSION = 2
MAX_TOOL_ROUNDS = 4


class AIUnavailableError(Exception):
    """Нет ключа OpenAI, ключ недействителен или сервис недоступен."""


SYSTEM_PROMPT = """Ты тренер и аналитик CS2 на FACEIT. Отвечай на русском языке.
Опирайся только на переданные цифры и ярлыки. Не придумывай данные.
Пиши конкретно: что делать на тренировке и в матчах, с цифрами игрока.
Тренировки советуй на Cybershoke: режимы (дуэли, клатчи) и категории карт мастерской
(aim-карты, prefire-карты), Pistol DM для пистолетов, ретейки для клатчей;
по гранатам отправляй в гайд по раскидкам на сайте. Не выдумывай конкретные названия
карт мастерской и ссылки: называй режим или категорию, карточки со ссылками сайт покажет сам.
Если для ответа на вопрос не хватает данных, вызови функции: статистика игрока,
статистика по картам, сравнение периодов, последние матчи, детали матча."""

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

Слабые места и тренировки на Cybershoke (по правилам):
{training}

{question_block}
Структура ответа:
1. Общая оценка от 1 до 10 и одна фраза почему.
2. Три сильные стороны с цифрами.
3. Три главные зоны роста, по каждой: что не так (цифра) и 2–3 конкретных упражнения или привычки.
4. Карты: какие брать, какие банить и почему.
5. Тренировка на Cybershoke: для каждого слабого места из списка выше какой режим
   или категорию карт мастерской взять, сколько минут и на что смотреть.
6. План на ближайшие 10 матчей в 3–5 пунктах."""


STAT_KEYS = (
    "matches", "rounds", "win_rate", "kd", "kr", "adr", "hs_percent",
    "entry_rate", "entry_win_rate", "first_kills_per_round",
    "clutch_1v1", "clutch_1v2", "utility_per_round", "utility_damage_per_round",
    "utility_success_rate", "flashes_per_round", "flash_success_rate",
    "enemies_flashed_per_round", "sniper_kill_share", "multikills_per_round",
    "mvps_per_match", "pistol_kills_per_round",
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
        training=describe_for_prompt(insights.get("training") or {}),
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


def _call_openai(model, prompt, instructions=SYSTEM_PROMPT, tools=False):
    """Запрос к Responses API. С tools=True ИИ может сам вызывать функции из ai_tools."""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise AIUnavailableError("OPENAI_API_KEY не задан в .env")

    from openai import OpenAI, OpenAIError

    extra = {}
    effort = os.getenv("OPENAI_REASONING_EFFORT", DEFAULT_REASONING_EFFORT)
    if effort:
        extra["reasoning"] = {"effort": effort}
    if tools:
        from services.ai_tools import tool_definitions
        extra["tools"] = tool_definitions()

    instructions += f"\nСегодня {date.today().isoformat()}."
    items = [{"role": "user", "content": prompt}]
    try:
        client = OpenAI(api_key=api_key)
        for _ in range(MAX_TOOL_ROUNDS + 1):
            response = client.responses.create(
                model=model, instructions=instructions, input=items, **extra,
            )
            calls = [o for o in response.output if getattr(o, "type", None) == "function_call"]
            if not calls:
                break
            from services.ai_tools import run_tool
            items += response.output
            for call in calls:
                items.append({"type": "function_call_output", "call_id": call.call_id,
                              "output": run_tool(call.name, call.arguments)})
            if len(items) > 2 + MAX_TOOL_ROUNDS * 10:
                extra.pop("tools", None)
    except OpenAIError as error:
        raise AIUnavailableError(f"OpenAI: {error}") from error

    return response.output_text


def get_ai_advice(stats, insights, map_stats, question=None, use_cache=True, language="ru"):
    """Советы ИИ. Возвращает dict с текстом и признаком кэша.

    Если есть вопрос, ИИ может вызывать функции (другие периоды, матчи, карты).
    """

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
    text = _call_openai(model, prompt, instructions, tools=bool(question))
    _cache_set(key, text)
    return {"model": model, "cached": False, "created_at": None, "advice": text}


def analyze_player(stats):
    """Старый простой вариант для совместимости."""

    prompt = (
        "Проанализируй статистику игрока CS2 и дай оценку, сильные и слабые "
        f"стороны и рекомендации:\n{json.dumps(stats, ensure_ascii=False, default=str)}"
    )
    return _call_openai(os.getenv("OPENAI_MODEL") or DEFAULT_MODEL, prompt)
