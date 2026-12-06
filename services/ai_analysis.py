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
PROMPT_VERSION = 3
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
Ответ коротким JSON по схеме, сайт сам нарисует графики:
- score: оценка от 1 до 10; verdict: одна фраза до 20 слов, почему такая оценка.
- answer: если есть вопрос, ответ на него в 1–3 коротких предложениях с цифрами, иначе пусто.
- strengths: до 3 сильных сторон: title (2–4 слова), metric (ключ показателя из статистики,
  например kd, или пусто), note (до 12 слов с цифрой).
- weaknesses: до 3 зон роста: title, metric, problem (до 12 слов с цифрой),
  tips: 1–2 совета, каждый до 15 слов.
- maps: pick и ban (ключи карт, например de_mirage), note до 15 слов.
- training: для слабых мест из списка Cybershoke выше: category (ключ категории),
  minutes (сколько минут за подход), focus (на что смотреть, до 12 слов).
- plan: 3–5 пунктов на 10 матчей, каждый до 12 слов."""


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


def _short_list(item, max_items):
    return {"type": "array", "items": item, "maxItems": max_items}


def _obj(**props):
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


STR = {"type": "string"}

# Структурированный ответ: по нему сайт рисует оценку, шкалы, карточки и чеклист
REPORT_SCHEMA = _obj(
    score={"type": "number"},
    verdict=STR,
    answer=STR,
    strengths=_short_list(_obj(title=STR, metric=STR, note=STR), 3),
    weaknesses=_short_list(_obj(title=STR, metric=STR, problem=STR, tips=_short_list(STR, 2)), 3),
    maps=_obj(pick=_short_list(STR, 2), ban=_short_list(STR, 2), note=STR),
    training=_short_list(_obj(
        category={"type": "string", "enum": ["duels", "pistols", "utility", "clutch", "entry"]},
        minutes={"type": "integer"}, focus=STR), 3),
    plan=_short_list(STR, 5),
)


def report_to_markdown(report, language="ru"):
    """Короткий текст из JSON-ответа: для чата и старых страниц."""

    en = language == "en"
    lines = [f"**{report.get('score')}/10.** {report.get('verdict', '')}"]
    if report.get("answer"):
        lines += ["", report["answer"]]
    if report.get("weaknesses"):
        lines += ["", "**" + ("Growth areas" if en else "Зоны роста") + "**"]
        for w in report["weaknesses"]:
            tips = " ".join(w.get("tips") or [])
            lines.append(f"- **{w.get('title')}**: {w.get('problem')} {tips}".rstrip())
    if report.get("plan"):
        lines += ["", "**" + ("Plan for 10 matches" if en else "План на 10 матчей") + "**"]
        lines += [f"{i}. {item}" for i, item in enumerate(report["plan"], 1)]
    return "\n".join(lines)


def _parse_report(text):
    try:
        report = json.loads(text)
    except (TypeError, ValueError):
        return None
    return report if isinstance(report, dict) and "verdict" in report else None


def _call_openai(model, prompt, instructions=SYSTEM_PROMPT, tools=False, schema=None):
    """Запрос к Responses API. С tools=True ИИ может сам вызывать функции из ai_tools."""

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise AIUnavailableError("OPENAI_API_KEY не задан в .env")

    from openai import OpenAI, OpenAIError

    extra = {}
    effort = os.getenv("OPENAI_REASONING_EFFORT", DEFAULT_REASONING_EFFORT)
    if effort:
        extra["reasoning"] = {"effort": effort}
    if schema:
        extra["text"] = {"format": {"type": "json_schema", "name": "report",
                                    "schema": schema, "strict": True}}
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
    """Советы ИИ. Возвращает dict: report (JSON для графиков), advice (короткий текст), кэш.

    Если есть вопрос, ИИ может вызывать функции (другие периоды, матчи, карты).
    """

    model = os.getenv("OPENAI_MODEL") or DEFAULT_MODEL
    prompt = build_prompt(stats, insights, map_stats, question, language)
    key = _cache_key(model, prompt)

    cached = _cache_get(key) if use_cache else None
    if cached:
        text, created_at = cached[0], cached[1]
    else:
        instructions = SYSTEM_PROMPT
        if language == "en":
            instructions = SYSTEM_PROMPT.replace("Отвечай на русском языке.", "Answer in English.")
        text = _call_openai(model, prompt, instructions, tools=bool(question), schema=REPORT_SCHEMA)
        created_at = None
        _cache_set(key, text)

    report = _parse_report(text)
    return {
        "model": model,
        "cached": bool(cached),
        "created_at": created_at,
        "report": report,
        "advice": report_to_markdown(report, language) if report else text,
    }


def analyze_player(stats):
    """Старый простой вариант для совместимости."""

    prompt = (
        "Проанализируй статистику игрока CS2 и дай оценку, сильные и слабые "
        f"стороны и рекомендации:\n{json.dumps(stats, ensure_ascii=False, default=str)}"
    )
    return _call_openai(os.getenv("OPENAI_MODEL") or DEFAULT_MODEL, prompt)
