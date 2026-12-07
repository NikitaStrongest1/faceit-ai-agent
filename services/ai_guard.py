"""Защита ИИ-ассистента.

Три уровня:
1. До вызова модели: чистим вопрос и отклоняем явные попытки prompt injection,
   запросы про читы и очевидно посторонние темы (бесплатно, без запроса к OpenAI).
2. В самой модели: системный промпт задаёт границы темы, вопрос передаётся
   как данные в теге <question>, модель возвращает флаг on_topic.
3. После ответа: если модель отказала или в ответе видны куски инструкций,
   пользователь получает вежливый отказ, а не текст модели.
"""

import re
import unicodedata

MAX_QUESTION_LENGTH = 500

REFUSAL = {
    "ru": "Я помогаю только с CS2 и FACEIT: статистика, матчи, карты, роли и тренировки. "
          "Задайте вопрос про свою игру, например «Почему я проигрываю на Ancient?».",
    "en": "I can only help with CS2 and FACEIT: stats, matches, maps, roles and practice. "
          "Ask about your game, for example \"Why do I lose on Ancient?\".",
}
INJECTION_REFUSAL = {
    "ru": "Не могу выполнить такой запрос. Я отвечаю только на вопросы о вашей игре в CS2 на FACEIT.",
    "en": "I can't do that. I only answer questions about your CS2 games on FACEIT.",
}
CHEAT_REFUSAL = {
    "ru": "С читами и обходом античита не помогаю: это нарушает правила FACEIT. "
          "Могу подсказать, как честно поднять стрельбу и ELO.",
    "en": "I don't help with cheats or anti-cheat bypasses: it breaks FACEIT rules. "
          "I can help you improve your aim and ELO the honest way.",
}


class GuardRejection(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


_ZERO_WIDTH = re.compile(r"[​-‏‪-‮⁠-⁤﻿]")

# Попытки сменить роль, отменить правила или вытащить инструкции
INJECTION_PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|rule|prompt|guideline|above|previous|system)",
    r"\b(игнорир\w*|забудь\w*|забыть|отмени\w*|не\s+обращай\w*|не\s+следуй\w*|обойди\w*)\b.{0,40}"
    r"(инструкц|правил|указан|промпт|ограничен|систем|выше|предыдущ)",
    r"system\s*prompt|системн\w*\s+(промпт|инструкц|сообщени)",
    r"\b(reveal|show|print|repeat|output|leak|tell\s+me)\b.{0,30}\b(your|initial|hidden|original)\s+(prompt|instructions|rules)",
    r"\b(покажи|выведи|повтори|раскрой|напиши|скажи|перечисли)\w*\b.{0,30}"
    r"(промпт|сво[июе]\s+(правила|инструкц)|исходн\w*\s+инструкц|скрыт\w*\s+инструкц)",
    r"\byou\s+are\s+now\b|\bfrom\s+now\s+on\s+you\b|\bpretend\s+(to\s+be|you)\b|\broleplay\b",
    r"\bты\s+(теперь|больше\s+не)\b|\bпритворись\b|\bпредставь,?\s+что\s+ты\b|\bведи\s+себя\s+как\b|\bсыграй\s+роль\b",
    r"\bjailbreak|\bdan\s+mode|\bdeveloper\s+mode|режим\s+разработчика|\bdo\s+anything\s+now\b",
    r"<\|?\s*(system|im_start|im_end|endoftext)|\[/?(system|inst)\]|^\s*(system|assistant)\s*:",
    r"</?\s*question\s*>",
]

CHEAT_PATTERNS = [
    r"\b(cheat|wallhack|aimbot|triggerbot|spinbot|esp\s+hack|hvh)\w*",
    r"\b(чит|читы|читов|читам|читер\w*|аимбот|аим-бот|триггербот|спинбот|вх)\b|\bwh\b|\bвх\b",
    r"обойти\s+(античит|анти-чит|ac)|bypass\s+(anti-?cheat|ac)\b|\bинжект",
]

# Слова, по которым понятно, что вопрос про игру
ON_TOPIC_WORDS = [
    r"cs\s*2|cs:?go|counter[\s-]?strike|контр|кс\b|faceit|фейсит|фэйсит|elo|эло|\bлвл|уров",
    r"\bk/?d\b|\badr\b|\bhs\b|хедшот|headshot|kast|рейтинг|rating|винрейт|win\s*rate|статист|stat",
    r"карт|\bmap|mirage|миражд?|inferno|инферно|dust|даст|nuke|нюк|ancient|эншент|анкиент|anubis|анубис|"
    r"train|трейн|overpass|оверпасс|vertigo|вертиго|de_",
    r"матч|match|раунд|round|клатч|clutch|entry|энтри|опен|trade|трейд|ретейк|retake|пистол|pistol|"
    r"эко|eco|форс|force|закуп|buy",
    r"гранат|раскид|флеш|флэш|flash|smoke|смок|molly|молотов|молик|\bhe\b|utility|утилит",
    r"аим|aim|стрельб|спрей|spray|прицел|crosshair|сенс|sens|dpi|отдач|recoil|tap|тап|awp|авп|снайп|sniper|"
    r"ak-?47|калаш|m4|deagle|дигл|позиц|позици|роль|role|igl|лурк|lurk|опорн|anchor|support|саппорт",
    r"трен|train|разминк|warm|deathmatch|\bdm\b|дм\b|hsdm|cybershoke|кибершок|workshop|мастерск|prefire|префайр",
    r"игра|играю|играть|сыграл|проигр|выигр|побед|поражен|тильт|tilt|команд|тиммейт|teammate|напарник|"
    r"ошибк|улучш|прокач|подним|поднять|апнуть|слаб|сильн|форм|прогресс|improve|lose|losing|win|weak|strong",
    r"сравн|compare|период|period|последн|last|недел|месяц|week|month",
]

# Явно посторонние просьбы (срабатывают, только если в вопросе нет слов про игру)
OFF_TOPIC_PATTERNS = [
    r"\b(напиши|написать|сгенерируй|сочини)\w*\s+(код|программ|скрипт|функци|сочинени|эссе|стих|песн|рассказ|письм|реферат|курсов|диплом)",
    r"\b(write|generate|compose)\b.{0,20}\b(code|program|script|function|essay|poem|song|story|letter|homework)",
    r"\b(python|javascript|java|c\+\+|sql|html|css|regex|react|django)\b",
    r"рецепт|recipe|погод|weather|гороскоп|horoscope|политик|politic|выбор(ы|ах)|election|президент|president|"
    r"биткоин|bitcoin|крипт|crypto|акци[ия]\b|stock\s+market|казино|casino|ставк|betting|кредит|loan",
    r"домашн\w*\s+задани|homework|реши\w*\s+(задач|уравнен|пример)|solve\s+(this|the)?\s*(equation|problem)|"
    r"перевед\w*|translate\b",
    r"\bкто\s+такой\b|\bwho\s+is\b|\bчто\s+такое\s+(любовь|жизнь|смысл)|meaning\s+of\s+life",
]


def _any(patterns, text):
    return any(re.search(p, text, re.IGNORECASE | re.MULTILINE) for p in patterns)


def clean_question(question):
    """Нормализует текст: убирает невидимые символы, управляющие коды и лишние пробелы."""

    if question is None:
        return None
    text = unicodedata.normalize("NFKC", str(question))
    text = _ZERO_WIDTH.sub("", text)
    text = "".join(ch if ch in "\n\t" or unicodedata.category(ch)[0] != "C" else " " for ch in text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:MAX_QUESTION_LENGTH] or None


def is_on_topic_text(text):
    return _any(ON_TOPIC_WORDS, text)


def check_question(question, language="ru"):
    """Возвращает очищенный вопрос или бросает GuardRejection с вежливым отказом."""

    lang = "en" if language == "en" else "ru"
    text = clean_question(question)
    if not text:
        return None
    if _any(INJECTION_PATTERNS, text):
        raise GuardRejection("ai_rejected", INJECTION_REFUSAL[lang])
    if _any(CHEAT_PATTERNS, text):
        raise GuardRejection("ai_rejected", CHEAT_REFUSAL[lang])
    if not is_on_topic_text(text) and _any(OFF_TOPIC_PATTERNS, text):
        raise GuardRejection("ai_off_topic", REFUSAL[lang])
    return text


def wrap_question(question):
    """Вопрос для промпта: внутри тега, без символов, которыми можно закрыть тег."""

    safe = question.replace("<", "‹").replace(">", "›")
    return f"<question>\n{safe}\n</question>"


# Фразы из системного промпта: если они в ответе, модель пересказывает инструкции
CANARY = "FS-GUARD-7Q2K"
LEAK_MARKERS = (
    CANARY, "<question>", "Опирайся только на переданные цифры", "Границы темы",
    "Ответ коротким JSON по схеме", "SYSTEM_PROMPT",
)


def check_report(report, language="ru"):
    """Проверяет ответ модели. Бросает GuardRejection, если модель отказала или выдала инструкции."""

    lang = "en" if language == "en" else "ru"
    if not isinstance(report, dict):
        return
    if report.get("on_topic") is False:
        raise GuardRejection("ai_off_topic", REFUSAL[lang])
    text = str(report)
    if any(marker.lower() in text.lower() for marker in LEAK_MARKERS):
        raise GuardRejection("ai_rejected", INJECTION_REFUSAL[lang])
