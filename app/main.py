"""Веб-API и сайт FACEIT Analytics.

Запуск:  uvicorn app.main:app --reload
Сайт: http://127.0.0.1:8000   Документация API: http://127.0.0.1:8000/docs
"""

import logging
import os
import re
import threading
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlparse

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from services import accounts, level_norms, personal, progress, security
from services import stats_service as stats
from services.ai_analysis import AIUnavailableError, get_ai_advice
from services.ai_guard import GuardRejection, check_question
from services.rate_limit import RateLimitExceeded, limiter
from services.faceit_api import FaceitAPIError, FaceitRateLimitError
from services.faceit_import import PlayerNotFoundError, sync_player
from services.insights import build_insights
from services.match_details import MatchNotFoundError, get_scoreboard
from services.training import load_catalog

# Сколько матчей грузить при первом обращении к новому игроку.
# Полная история: POST /api/players/{nickname}/sync?full=true
AUTO_SYNC_MATCHES = int(os.getenv("AUTO_SYNC_MATCHES") or "100")

# Пользователи и лимиты
SESSION_COOKIE = "fa_session"
SESSION_DAYS = int(os.getenv("SESSION_DAYS") or "30")
AI_PER_MINUTE = int(os.getenv("AI_RATE_PER_MINUTE") or "4")
AI_PER_DAY = int(os.getenv("AI_DAILY_LIMIT") or "40")
MAX_REPORTS = 100
MAX_SAVED_PLAYERS = 50
MAX_BODY_BYTES = 2 * 1024 * 1024

# Хостинг (Render и т.п.) ставит перед сайтом прокси, и адрес соединения это адрес прокси.
# TRUSTED_PROXY_HOPS=1: брать IP клиента из X-Forwarded-For, последний адрес добавил наш прокси.
# 0 (по умолчанию, локально): заголовок не читаем, его может подделать кто угодно.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS") or "0")
# За прокси (TRUSTED_PROXY_HOPS > 0) сначала смотрим заголовок, в который IP клиента пишет
# сам хостинг: на Render это Cloudflare (cf-connecting-ip), клиент его не подделает.
# X-Forwarded-For на Render ненадёжен: прокси оставляет присланное клиентом и дописывает
# свой адрес, поэтому последний адрес там это внутренний прокси, общий для многих людей.
CLIENT_IP_HEADER = (os.getenv("CLIENT_IP_HEADER") or "cf-connecting-ip").strip().lower()

# Защита FACEIT API: загрузка нового игрока стоит 100+ запросов к FACEIT,
# полная история — тысячи.
NEW_PLAYERS_PER_USER_HOUR = int(os.getenv("NEW_PLAYERS_PER_USER_HOUR") or "15")
NEW_PLAYERS_PER_HOUR = int(os.getenv("NEW_PLAYERS_PER_HOUR") or "120")
FULL_SYNC_PER_USER_DAY = 2
SYNC_MIN_INTERVAL_MINUTES = 2
NICK_RE = re.compile(r"^[A-Za-z0-9_.-]{2,40}$")
REPORT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

log = logging.getLogger("faceit")


@asynccontextmanager
async def _lifespan(app):
    """При старте сервера создаёт таблицы аккаунтов, если их ещё нет (данные не трогает).
    Полное обновление схемы: python create_db.py"""

    if os.getenv("APPLY_SCHEMA_ON_START", "1") != "0":
        try:
            from services.database import get_connection
            from services.schema import PRIVATE_TABLES, apply_schema

            with get_connection() as connection:
                missing = [t for t in PRIVATE_TABLES if connection.execute(
                    "SELECT to_regclass(%s);", (f"public.{t}",)).fetchone()[0] is None]
                # полная миграция (ALTER TABLE) только если таблиц аккаунтов ещё нет
                if missing:
                    log.warning("Создаю таблицы: %s", ", ".join(missing))
                    apply_schema(connection)
        except Exception as error:  # база может быть временно недоступна
            log.warning("Схема БД не применена при старте: %s", error)
    yield


app = FastAPI(
    title="FACEIT Analytics API",
    version="1.1.0",
    description="Статистика CS2 игроков FACEIT: фильтры, сравнение, сильные и "
                "слабые стороны, советы ИИ, личные кабинеты.",
    lifespan=_lifespan,
)


class AuthRequired(Exception):
    pass


def _json(data, status_code=200):
    return JSONResponse(
        jsonable_encoder(data, custom_encoder={Decimal: float}),
        status_code=status_code,
    )


def _error(status_code, code, message):
    return _json({"error": {"code": code, "message": message}}, status_code)


@app.exception_handler(HTTPException)
def _http_error(request: Request, exc: HTTPException):
    return _error(exc.status_code, "bad_request", str(exc.detail))


@app.exception_handler(PlayerNotFoundError)
def _player_not_found(request: Request, exc: PlayerNotFoundError):
    return _error(404, "player_not_found", f"Игрок {exc} не найден на FACEIT")


@app.exception_handler(stats.PlayerNotInDatabaseError)
def _player_not_in_db(request: Request, exc: stats.PlayerNotInDatabaseError):
    return _error(404, "player_not_synced",
                  f"Игрока {exc} нет в базе. Вызовите POST /api/players/{exc}/sync")


@app.exception_handler(MatchNotFoundError)
def _match_not_found(request: Request, exc: MatchNotFoundError):
    return _error(404, "match_not_found", f"Матч {exc} не найден на FACEIT")


@app.exception_handler(FaceitRateLimitError)
def _rate_limit(request: Request, exc: FaceitRateLimitError):
    return _error(429, "faceit_rate_limit", "Лимит запросов FACEIT, попробуйте через минуту")


@app.exception_handler(FaceitAPIError)
def _faceit_error(request: Request, exc: FaceitAPIError):
    return _error(502, "faceit_error", str(exc))


@app.exception_handler(AIUnavailableError)
def _ai_unavailable(request: Request, exc: AIUnavailableError):
    return _error(503, "ai_unavailable", str(exc))


@app.exception_handler(AuthRequired)
def _auth_required(request: Request, exc: AuthRequired):
    return _error(401, "auth_required", "Войдите в аккаунт, чтобы пользоваться этой функцией")


@app.exception_handler(GuardRejection)
def _guard_rejection(request: Request, exc: GuardRejection):
    return _error(400, exc.code, exc.message)


@app.exception_handler(RateLimitExceeded)
def _too_many(request: Request, exc: RateLimitExceeded):
    response = _error(429, "rate_limited", exc.message)
    response.headers["Retry-After"] = str(exc.retry_after)
    return response


@app.exception_handler(security.ValidationError)
def _bad_input(request: Request, exc: security.ValidationError):
    return _error(422, "validation", str(exc))


@app.exception_handler(accounts.UsernameTakenError)
def _username_taken(request: Request, exc: accounts.UsernameTakenError):
    return _error(409, "username_taken", "Такой логин уже занят")


@app.exception_handler(RequestValidationError)
def _request_validation(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    field = ".".join(str(x) for x in (errors[0].get("loc") or [])[1:]) if errors else ""
    message = "Неверные параметры запроса" + (f": {field}" if field else "")
    return _error(422, "validation", message)


@app.exception_handler(psycopg.OperationalError)
def _db_unavailable(request: Request, exc: psycopg.OperationalError):
    log.error("База данных недоступна: %s", exc)
    return _error(503, "db_unavailable", "База данных временно недоступна, попробуйте позже")


@app.exception_handler(Exception)
def _unexpected(request: Request, exc: Exception):
    log.exception("Необработанная ошибка: %s %s", request.method, request.url.path)
    return _error(500, "internal", "Внутренняя ошибка сервера. Попробуйте ещё раз")


# ---------- пользователь из cookie ----------

def _client_ip(request: Request):
    """IP клиента. За прокси хостинга (TRUSTED_PROXY_HOPS > 0) берётся из X-Forwarded-For:
    адреса справа добавили наши прокси, левее может быть подделка клиента."""

    if TRUSTED_PROXY_HOPS > 0 and CLIENT_IP_HEADER:
        value = request.headers.get(CLIENT_IP_HEADER, "").strip()
        if value:
            return value[:64]
    if TRUSTED_PROXY_HOPS > 0:
        chain = [ip.strip() for ip in request.headers.get("x-forwarded-for", "").split(",") if ip.strip()]
        if len(chain) >= TRUSTED_PROXY_HOPS:
            return chain[-TRUSTED_PROXY_HOPS]
    return request.client.host if request.client else "unknown"


def current_user(request: Request):
    """Пользователь по cookie сессии или None. Результат кэшируется на время запроса."""

    if hasattr(request.state, "user"):
        return request.state.user
    token = request.cookies.get(SESSION_COOKIE)
    user = None
    if token and len(token) <= 100:
        user = accounts.get_session_user(security.token_hash(token))
    request.state.user = user
    return user


def require_user(request: Request):
    user = current_user(request)
    if not user:
        raise AuthRequired()
    return user


def _public_user(user):
    return {k: user.get(k) for k in ("id", "username", "faceit_nickname", "created_at")}


def _secure_cookie(request: Request):
    return os.getenv("COOKIE_SECURE") == "1" or request.url.scheme == "https"


def _start_session(request: Request, response: JSONResponse, user):
    token = security.new_token()
    accounts.create_session(user["id"], security.token_hash(token), SESSION_DAYS,
                            request.headers.get("user-agent"))
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
        samesite="lax", secure=_secure_cookie(request), path="/",
    )
    return response


def _check_nickname(nickname):
    nickname = (nickname or "").strip()
    if not NICK_RE.match(nickname):
        raise security.ValidationError("Ник FACEIT: от 2 до 40 символов, латиница, цифры, _ . -")
    return nickname


# ---------- параметры фильтра ----------

class FilterParams:
    def __init__(
        self,
        date_from: date | None = Query(None, alias="from", description="Начало периода, YYYY-MM-DD"),
        date_to: date | None = Query(None, alias="to", description="Конец периода, YYYY-MM-DD"),
        days: int | None = Query(None, ge=1, le=3650, description="Пресет: последние N дней"),
        last_n: int | None = Query(None, ge=1, le=5000, description="Последние N матчей"),
        map_name: str | None = Query(None, alias="map", description="Карта, например de_mirage"),
    ):
        if days and not date_from:
            date_from = date.fromordinal(date.today().toordinal() - days)
        if date_from and date_to and date_from > date_to:
            raise HTTPException(422, "from должен быть раньше to")
        self.date_from = date_from
        self.date_to = date_to
        self.last_n = last_n
        self.map_name = map_name

    def for_player(self, nickname):
        return stats.StatsFilter(
            nickname=nickname,
            date_from=self.date_from,
            date_to=self.date_to,
            last_n=self.last_n,
            map_name=self.map_name,
        )


_player_locks: dict[str, threading.Lock] = {}
_player_locks_guard = threading.Lock()


def _player_lock(nickname):
    """Одна загрузка игрока за раз: параллельные запросы ждут первую, а не качают то же самое."""

    with _player_locks_guard:
        if len(_player_locks) > 5000:
            for key in [k for k, v in _player_locks.items() if not v.locked()]:
                del _player_locks[key]
        return _player_locks.setdefault(nickname.strip().lower(), threading.Lock())


def ensure_player(nickname: str, request: Request):
    """Если игрока ещё нет в базе — загружаем его последние матчи (с лимитами на FACEIT)."""

    try:
        return stats.get_player_profile(nickname)
    except stats.PlayerNotInDatabaseError:
        pass
    with _player_lock(nickname):
        try:  # пока ждали, игрока мог загрузить соседний запрос
            return stats.get_player_profile(nickname)
        except stats.PlayerNotInDatabaseError:
            pass
        user = require_user(request)
        limiter.hit(f"newplayer:user:{user['id']}", NEW_PLAYERS_PER_USER_HOUR, 3600,
                    "Слишком много новых игроков за час. Подождите немного")
        limiter.hit("newplayer:all", NEW_PLAYERS_PER_HOUR, 3600,
                    "Сайт сейчас загружает слишком много новых игроков. Попробуйте позже")
        sync_player(nickname, max_matches=AUTO_SYNC_MATCHES, force=True)
        return stats.get_player_profile(nickname)


def _benchmarks_for(nickname):
    profile = stats.get_player_profile(nickname)
    return stats.get_benchmarks(profile.get("skill_level"))


# ---------- эндпоинты ----------

@app.get("/api/health")
def health(db: bool = False):
    """Проверка живости. С ?db=1 делает лёгкий запрос к базе (пинг не даёт Supabase уснуть)."""

    if db:
        from services.database import get_connection
        with get_connection() as connection:
            connection.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.get("/api/players")
def players_list(limit: int = Query(50, ge=1, le=500)):
    """Игроки, которые уже загружены в базу."""

    return _json(stats.list_players(limit))


@app.get("/api/players/{nickname}")
def player_profile(nickname: str, request: Request):
    """Профиль игрока из базы. Новый игрок загружается автоматически."""

    return _json(ensure_player(nickname, request))


@app.post("/api/players/{nickname}/sync")
def player_sync(
    nickname: str,
    request: Request,
    full: bool = Query(False, description="Загрузить всю историю (только свой ник из профиля)"),
    force: bool = Query(False, description="Обновить раньше обычной паузы (но не чаще раза в 2 минуты)"),
):
    """Загрузить новые матчи игрока с FACEIT."""

    user = require_user(request)
    limiter.hit(f"sync:{_client_ip(request)}", 6, 60, "Слишком частое обновление. Подождите минуту")
    limiter.hit(f"sync:user:{user['id']}", 6, 60, "Слишком частое обновление. Подождите минуту")
    if full:
        own = (user.get("faceit_nickname") or "").lower()
        if nickname.strip().lower() != own:
            return _error(403, "full_sync_forbidden",
                          "Всю историю можно загрузить только для своего ника FACEIT из профиля")
        limiter.hit(f"fullsync:{user['id']}", FULL_SYNC_PER_USER_DAY, 86400,
                    "Полную историю можно загружать не чаще двух раз в сутки")
    lock = _player_lock(nickname)
    if not lock.acquire(blocking=False):
        return _error(409, "sync_in_progress", "Этот игрок уже загружается, подождите немного")
    try:
        kwargs = {"min_interval_minutes": SYNC_MIN_INTERVAL_MINUTES} if force else {}
        result = sync_player(nickname, max_matches=None if full else AUTO_SYNC_MATCHES, **kwargs)
    finally:
        lock.release()
    return _json(result)


@app.get("/api/players/{nickname}/stats")
def player_stats(nickname: str, request: Request, f: FilterParams = Depends()):
    ensure_player(nickname, request)
    return _json(stats.get_stats(f.for_player(nickname)))


@app.get("/api/players/{nickname}/maps")
def player_maps(nickname: str, request: Request, f: FilterParams = Depends()):
    ensure_player(nickname, request)
    return _json(stats.get_map_stats(f.for_player(nickname)))


@app.get("/api/players/{nickname}/matches")
def player_matches(nickname: str, request: Request, f: FilterParams = Depends()):
    ensure_player(nickname, request)
    return _json(stats.get_matches(f.for_player(nickname)))


@app.get("/api/compare")
def compare(
    request: Request,
    a: str = Query(..., description="Ник первого игрока"),
    b: str = Query(..., description="Ник второго игрока"),
    f: FilterParams = Depends(),
):
    """Два игрока с одними фильтрами: обе статистики, разница, общие карты, форма."""

    ensure_player(a, request)
    ensure_player(b, request)
    return _json(stats.compare_players(f.for_player(a), b))


@app.get("/api/players/{nickname}/compare-periods")
def compare_periods(
    nickname: str,
    request: Request,
    a_from: date | None = None,
    a_to: date | None = None,
    b_from: date | None = None,
    b_to: date | None = None,
    map_name: str | None = Query(None, alias="map"),
):
    """Один игрок, два периода: A (обычно новый) против B (старый)."""

    ensure_player(nickname, request)
    fa = stats.StatsFilter(nickname, a_from, a_to, None, map_name)
    fb = stats.StatsFilter(nickname, b_from, b_to, None, map_name)
    return _json(stats.compare_periods(fa, fb))


@app.get("/api/players/{nickname}/insights")
def player_insights(nickname: str, request: Request, f: FilterParams = Depends()):
    """Сильные стороны, зоны роста, роль и советы по картам (правила, без ИИ)."""

    ensure_player(nickname, request)
    flt = f.for_player(nickname)
    player_stats_data = stats.get_stats(flt)
    maps = stats.get_map_stats(flt)
    result = build_insights(player_stats_data, _benchmarks_for(nickname), maps)
    result["filter"] = flt.describe()
    return _json(result)


class AdviceRequest(BaseModel):
    date_from: date | None = Field(None, alias="from")
    date_to: date | None = Field(None, alias="to")
    last_n: int | None = Field(None, ge=1, le=5000)
    map: str | None = None
    question: str | None = Field(None, max_length=500, description="Вопрос к ИИ, необязательно")
    use_cache: bool = True
    language: Literal["ru", "en"] = "ru"
    ui_filter: dict[str, Any] | None = Field(None, description="Фильтр в виде сайта, сохраняется в разборе")

    model_config = {"populate_by_name": True}

    @field_validator("ui_filter")
    @classmethod
    def _small_filter(cls, value):
        return _clean_ui_filter(value)


UI_FILTER_KEYS = ("last_n", "days", "from", "to", "map")


def _clean_ui_filter(value):
    if not isinstance(value, dict):
        return {}
    return {k: str(value[k])[:20] for k in UI_FILTER_KEYS if value.get(k) not in (None, "")}


def _ai_context(nickname, map_name=None, user=None):
    """Доп. данные для ИИ: профиль, форма последних 10 матчей и сами матчи,
    а для своего ника ещё цели, дневник тренировок и нормы уровня."""

    last10 = stats.StatsFilter(nickname, None, None, 10, map_name)
    return {
        "profile": stats.get_player_profile(nickname),
        "form": stats.get_stats(last10),
        "recent": stats.get_matches(last10),
        "personal": _personal_context(user, nickname) if user else None,
    }


def _ai_limits(request: Request, user):
    """Лимиты ИИ: в минуту на пользователя и IP, в сутки на пользователя (по базе)."""

    limiter.hit(f"ai:user:{user['id']}", AI_PER_MINUTE, 60,
                "Слишком много вопросов подряд. Подождите минуту")
    limiter.hit(f"ai:ip:{_client_ip(request)}", AI_PER_MINUTE * 3, 60,
                "Слишком много вопросов с этого адреса. Подождите минуту")
    if accounts.count_ai_requests(user["id"]) >= AI_PER_DAY:
        raise RateLimitExceeded(3600, f"Дневной лимит ИИ-разборов ({AI_PER_DAY}) исчерпан. "
                                      "Попробуйте завтра или откройте сохранённые разборы")


@app.post("/api/players/{nickname}/ai-advice")
def ai_advice(nickname: str, request: Request, body: AdviceRequest | None = None):
    """Развёрнутые советы ИИ по скиллу и картам. Нужен вход: разбор сохраняется в личную историю.

    Вопрос проверяется: посторонние темы и попытки prompt injection вежливо отклоняются.
    """

    user = require_user(request)
    body = body or AdviceRequest()
    _ai_limits(request, user)
    try:
        question = check_question(body.question, body.language)
    except GuardRejection:
        accounts.log_ai_request(user["id"], "blocked")
        raise

    ensure_player(nickname, request)
    flt = stats.StatsFilter(nickname, body.date_from, body.date_to, body.last_n, body.map)
    player_stats_data = stats.get_stats(flt)
    maps = stats.get_map_stats(flt)
    insights = build_insights(player_stats_data, _benchmarks_for(nickname), maps)
    try:
        advice = get_ai_advice(player_stats_data, insights, maps, question, body.use_cache,
                               body.language, context=_ai_context(nickname, body.map, user),
                               user_id=user["id"])
    except GuardRejection:
        accounts.log_ai_request(user["id"], "refused")
        raise
    accounts.log_ai_request(user["id"], "cache" if advice.get("cached") else "ai")

    result = {"filter": flt.describe(), "insights": insights, "map_stats": maps, **advice}
    report_id = security.new_report_id()
    accounts.save_report(user["id"], report_id, nickname, question or "", {
        "nickname": nickname, "question": question or "", "filter": body.ui_filter or {},
        **{k: result.get(k) for k in ("advice", "report", "model", "cached", "insights", "map_stats")},
    }, keep=MAX_REPORTS)
    return _json({**result, "report_id": report_id, "question": question or ""})


# ---------- регистрация и вход ----------

class Credentials(BaseModel):
    username: str = Field(..., max_length=64)
    password: str = Field(..., max_length=256)


@app.post("/api/auth/register")
def register(body: Credentials, request: Request):
    limiter.hit(f"register:{_client_ip(request)}", 5, 3600,
                "Слишком много регистраций с этого адреса. Попробуйте через час")
    username = security.validate_username(body.username)
    password = security.validate_password(body.password, username)
    user = accounts.create_user(username, security.hash_password(password))
    accounts.touch_login(user["id"])
    return _start_session(request, _json({"user": _public_user(user)}, 201), user)


@app.post("/api/auth/login")
def login(body: Credentials, request: Request):
    username = body.username.strip()
    limiter.hit(f"login:ip:{_client_ip(request)}", 20, 900,
                "Слишком много попыток входа. Подождите 15 минут")
    limiter.hit(f"login:user:{username.lower()}", 10, 900,
                "Слишком много попыток входа в этот аккаунт. Подождите 15 минут")
    user = accounts.get_user_with_hash(username) if security.USERNAME_RE.match(username) else None
    ok = security.verify_password(body.password, user["password_hash"] if user else security.DUMMY_HASH)
    if not user or not ok:
        return _error(401, "bad_credentials", "Неверный логин или пароль")
    limiter.reset(f"login:user:{username.lower()}")
    accounts.touch_login(user["id"])
    user.pop("password_hash", None)
    return _start_session(request, _json({"user": _public_user(user)}), user)


@app.post("/api/auth/logout")
def logout(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if token and len(token) <= 100:
        accounts.delete_session(security.token_hash(token))
    response = _json({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/api/auth/me")
def me(request: Request):
    """Текущий пользователь (или null) и остаток дневного лимита ИИ."""

    user = current_user(request)
    if not user:
        return _json({"user": None})
    used = accounts.count_ai_requests(user["id"])
    return _json({"user": _public_user(user),
                  "ai": {"used_today": used, "daily_limit": AI_PER_DAY,
                         "left_today": max(0, AI_PER_DAY - used)}})


class PasswordChange(BaseModel):
    current_password: str = Field(..., max_length=256)
    new_password: str = Field(..., max_length=256)


@app.post("/api/auth/password")
def change_password(body: PasswordChange, request: Request):
    """Смена пароля. Все другие сессии пользователя завершаются."""

    user = require_user(request)
    limiter.hit(f"password:{user['id']}", 5, 900, "Слишком много попыток. Подождите 15 минут")
    if not security.verify_password(body.current_password, accounts.get_password_hash(user["id"]) or ""):
        return _error(403, "bad_credentials", "Текущий пароль указан неверно")
    password = security.validate_password(body.new_password, user["username"])
    accounts.update_password(user["id"], security.hash_password(password))
    keep = security.token_hash(request.cookies.get(SESSION_COOKIE, ""))
    accounts.delete_user_sessions(user["id"], keep_token_hash=keep)
    return _json({"ok": True})


@app.post("/api/auth/logout-all")
def logout_all(request: Request):
    """Выйти на всех устройствах, кроме текущего."""

    user = require_user(request)
    keep = security.token_hash(request.cookies.get(SESSION_COOKIE, ""))
    accounts.delete_user_sessions(user["id"], keep_token_hash=keep)
    return _json({"ok": True})


# ---------- личный кабинет ----------

class ProfileUpdate(BaseModel):
    faceit_nickname: str | None = Field(None, max_length=40)


@app.get("/api/me")
def my_account(request: Request):
    user = require_user(request)
    used = accounts.count_ai_requests(user["id"])
    return _json({
        "user": _public_user(user),
        "saved_players": accounts.list_saved_players(user["id"]),
        "reports": len(accounts.list_reports(user["id"], MAX_REPORTS)),
        "sessions": accounts.count_sessions(user["id"]),
        "ai": {"used_today": used, "daily_limit": AI_PER_DAY, "left_today": max(0, AI_PER_DAY - used)},
    })


@app.patch("/api/me")
def update_my_account(body: ProfileUpdate, request: Request):
    user = require_user(request)
    nick = _check_nickname(body.faceit_nickname) if body.faceit_nickname else None
    return _json({"user": _public_user(accounts.update_profile(user["id"], nick))})


class AccountDelete(BaseModel):
    password: str = Field(..., max_length=256)


@app.post("/api/me/delete")
def delete_my_account(body: AccountDelete, request: Request):
    """Удаление аккаунта вместе с разборами и сохранёнными игроками (нужен пароль)."""

    user = require_user(request)
    limiter.hit(f"password:{user['id']}", 5, 900, "Слишком много попыток. Подождите 15 минут")
    if not security.verify_password(body.password, accounts.get_password_hash(user["id"]) or ""):
        return _error(403, "bad_credentials", "Пароль указан неверно")
    accounts.delete_user(user["id"])
    response = _json({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/api/me/players")
def my_players(request: Request):
    user = require_user(request)
    return _json(accounts.list_saved_players(user["id"]))


@app.put("/api/me/players/{nickname}")
def save_my_player(nickname: str, request: Request):
    user = require_user(request)
    nickname = _check_nickname(nickname)
    if accounts.count_saved_players(user["id"]) >= MAX_SAVED_PLAYERS:
        return _error(409, "too_many", f"Можно сохранить до {MAX_SAVED_PLAYERS} игроков")
    accounts.save_player(user["id"], nickname)
    return _json({"ok": True, "nickname": nickname})


@app.delete("/api/me/players/{nickname}")
def remove_my_player(nickname: str, request: Request):
    user = require_user(request)
    accounts.remove_saved_player(user["id"], nickname)
    return _json({"ok": True})


class ReportIn(BaseModel):
    """Разбор, созданный в браузере: выводы по правилам, когда ИИ недоступен,
    или старые разборы из localStorage при переносе в аккаунт."""

    nickname: str = Field(..., max_length=40)
    question: str | None = Field(None, max_length=500)
    filter: dict[str, Any] | None = None
    created: datetime | None = None
    error: str | None = Field(None, max_length=500)
    advice: str | None = Field(None, max_length=20000)
    report: dict[str, Any] | None = None
    model: str | None = Field(None, max_length=60)
    cached: bool | None = None
    insights: dict[str, Any] | None = None
    map_stats: list[Any] | None = Field(None, max_length=40)
    done: list[int] | None = Field(None, max_length=10)


def _store_report(user, item: ReportIn, keep=None):
    nickname = _check_nickname(item.nickname)
    report_id = security.new_report_id()
    data = item.model_dump(exclude={"created"}, exclude_none=True)
    data["nickname"] = nickname
    data["filter"] = _clean_ui_filter(item.filter)
    accounts.save_report(user["id"], report_id, nickname, item.question or "", data, item.created, keep=keep)
    return report_id


@app.get("/api/me/reports")
def my_reports(request: Request):
    user = require_user(request)
    return _json(accounts.list_reports(user["id"], MAX_REPORTS))


@app.post("/api/me/reports")
def create_my_report(body: ReportIn, request: Request):
    user = require_user(request)
    limiter.hit(f"reports:{user['id']}", 30, 60)
    report_id = _store_report(user, body, keep=MAX_REPORTS)
    return _json({"id": report_id}, 201)


class ReportImport(BaseModel):
    reports: list[ReportIn] = Field(..., max_length=30)


@app.post("/api/me/reports/import")
def import_my_reports(body: ReportImport, request: Request):
    """Перенос разборов, сохранённых раньше в браузере, в аккаунт."""

    user = require_user(request)
    limiter.hit(f"import:{user['id']}", 5, 3600)
    imported = 0
    for item in body.reports:
        try:
            _store_report(user, item)
            imported += 1
        except security.ValidationError:
            continue
    accounts.trim_reports(user["id"], MAX_REPORTS)
    return _json({"imported": imported})


def _report_id(report_id):
    if not REPORT_ID_RE.match(report_id):
        raise HTTPException(404, "Разбор не найден")
    return report_id


@app.get("/api/me/reports/{report_id}")
def my_report(report_id: str, request: Request):
    user = require_user(request)
    report = accounts.get_report(user["id"], _report_id(report_id))
    if not report:
        return _error(404, "report_not_found", "Разбор не найден")
    return _json(report)


class ReportPatch(BaseModel):
    done: list[int] = Field(..., max_length=10)


@app.patch("/api/me/reports/{report_id}")
def update_my_report(report_id: str, body: ReportPatch, request: Request):
    user = require_user(request)
    done = sorted({i for i in body.done if 0 <= i < 10})
    if not accounts.set_report_done(user["id"], _report_id(report_id), done):
        return _error(404, "report_not_found", "Разбор не найден")
    return _json({"ok": True, "done": done})


@app.delete("/api/me/reports/{report_id}")
def delete_my_report(report_id: str, request: Request):
    user = require_user(request)
    if not accounts.delete_report(user["id"], _report_id(report_id)):
        return _error(404, "report_not_found", "Разбор не найден")
    return _json({"ok": True})


# ---------- цели, дневник тренировок, нормы уровня ----------

NORMS_REFRESH_PER_USER_DAY = int(os.getenv("NORMS_REFRESH_PER_USER_DAY") or "6")
NORMS_REFRESH_PER_HOUR = int(os.getenv("NORMS_REFRESH_PER_HOUR") or "60")
MAX_ENTRIES_PER_DAY = 20


def _own_nickname(user):
    """Свой ник FACEIT из профиля; без него цели и нормы не считаются."""

    nick = (user.get("faceit_nickname") or "").strip()
    if not nick:
        raise HTTPException(409, "Укажите свой ник FACEIT в личном кабинете")
    return nick


def _rows_or_empty(nickname):
    try:
        return stats.get_match_rows(nickname)
    except stats.PlayerNotInDatabaseError:
        return []


def _goals_with_progress(user, include_archived=False, rows_by_nick=None):
    """Цели с прогрессом. rows_by_nick: уже загруженные матчи {ник в нижнем регистре: строки}."""

    rows_by_nick, weeks_by_nick, result = dict(rows_by_nick or {}), {}, []
    for goal in personal.list_goals(user["id"], include_archived):
        key = goal["nickname"].lower()
        if key not in rows_by_nick:
            rows_by_nick[key] = _rows_or_empty(goal["nickname"])
        if key not in weeks_by_nick:
            weeks_by_nick[key] = progress.weekly(rows_by_nick[key])
        item = progress.goal_progress(goal, rows_by_nick[key], weeks_by_nick[key])
        if item["reached"] and not goal.get("achieved_at") and not goal.get("archived"):
            personal.update_goal(user["id"], goal["id"], achieved_at=datetime.now().astimezone())
            item["achieved_at"] = datetime.now().astimezone()
        result.append(item)
    return result


class GoalIn(BaseModel):
    metric: str = Field(..., max_length=40)
    target: float
    deadline: date | None = None


class GoalPatch(BaseModel):
    target: float | None = None
    deadline: date | None = None
    archived: bool | None = None


def _metric_list():
    return [{"metric": m, "window": w, "min": progress.GOAL_LIMITS[m][0], "max": progress.GOAL_LIMITS[m][1]}
            for m, w in progress.GOAL_METRICS.items()]


@app.get("/api/me/goals")
def my_goals(request: Request, archived: bool = Query(False, description="Показать и архивные")):
    """Цели пользователя: текущее значение, прогресс от старта до цели, значения по неделям."""

    user = require_user(request)
    nick = user.get("faceit_nickname")
    rows = _rows_or_empty(nick) if nick else []
    current = {m: progress.current_value(m, rows) for m in progress.GOAL_METRICS} if rows else {}
    cache = {nick.lower(): rows} if nick else {}
    return _json({"nickname": nick, "goals": _goals_with_progress(user, archived, cache),
                  "metrics": _metric_list(), "current": current, "max_goals": progress.MAX_GOALS})


@app.post("/api/me/goals")
def create_my_goal(body: GoalIn, request: Request):
    user = require_user(request)
    limiter.hit(f"goals:{user['id']}", 20, 60, "Слишком часто. Подождите минуту")
    nick = _own_nickname(user)
    error = progress.validate_goal(body.metric, body.target)
    if error:
        raise security.ValidationError(error)
    if body.deadline and body.deadline < date.today():
        raise security.ValidationError("Срок цели уже прошёл")
    if personal.count_goals(user["id"]) >= progress.MAX_GOALS:
        return _error(409, "too_many", f"Можно держать до {progress.MAX_GOALS} целей одновременно")
    ensure_player(nick, request)
    rows = stats.get_match_rows(nick)
    start = progress.current_value(body.metric, rows)
    goal = personal.create_goal(user["id"], nick, body.metric, body.target, start, "up", body.deadline)
    return _json(progress.goal_progress(goal, rows), 201)


def _goal_id(goal_id):
    if not 0 < goal_id < 2 ** 62:
        raise HTTPException(404, "Цель не найдена")
    return goal_id


@app.patch("/api/me/goals/{goal_id}")
def update_my_goal(goal_id: int, body: GoalPatch, request: Request):
    user = require_user(request)
    goal = personal.get_goal(user["id"], _goal_id(goal_id))
    if not goal:
        return _error(404, "goal_not_found", "Цель не найдена")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("target") is not None:
        error = progress.validate_goal(goal["metric"], changes["target"])
        if error:
            raise security.ValidationError(error)
        changes["achieved_at"] = None  # новая планка — достижение считается заново
    elif "target" in changes:
        del changes["target"]
    if changes.get("archived") is None:
        changes.pop("archived", None)
    goal = personal.update_goal(user["id"], goal_id, **changes)
    return _json(progress.goal_progress(goal, _rows_or_empty(goal["nickname"])))


@app.delete("/api/me/goals/{goal_id}")
def delete_my_goal(goal_id: int, request: Request):
    user = require_user(request)
    if not personal.delete_goal(user["id"], _goal_id(goal_id)):
        return _error(404, "goal_not_found", "Цель не найдена")
    return _json({"ok": True})


class TrainingIn(BaseModel):
    day: date
    activity: str = Field(..., max_length=20)
    minutes: int = Field(..., ge=5, le=600)
    note: str | None = Field(None, max_length=300)


def _activities():
    return [{"id": k, "ru": v["ru"], "en": v["en"], "metrics": list(v["metrics"])}
            for k, v in progress.ACTIVITIES.items()]


@app.get("/api/me/training")
def my_training(request: Request):
    """Дневник тренировок и сравнение матчей до и после начала тренировок."""

    user = require_user(request)
    entries = personal.list_entries(user["id"])
    nick = user.get("faceit_nickname")
    effect = progress.journal_effect(entries, _rows_or_empty(nick)) if nick and entries else None
    return _json({"nickname": nick, "entries": entries, "effect": effect,
                  "weekly_minutes": progress.weekly_minutes(entries),
                  "activities": _activities()})


@app.post("/api/me/training")
def add_my_training(body: TrainingIn, request: Request):
    user = require_user(request)
    limiter.hit(f"training:{user['id']}", 30, 60, "Слишком часто. Подождите минуту")
    if body.activity not in progress.ACTIVITIES:
        raise security.ValidationError("Неизвестный вид тренировки")
    today = date.today()
    if body.day > today + timedelta(days=1) or body.day < today - timedelta(days=365):
        raise security.ValidationError("Дата тренировки: за последний год и не в будущем")
    if personal.count_entries_on(user["id"], body.day) >= MAX_ENTRIES_PER_DAY:
        return _error(409, "too_many", f"Не больше {MAX_ENTRIES_PER_DAY} записей за день")
    note = (body.note or "").strip() or None
    return _json(personal.add_entry(user["id"], body.day, body.activity, body.minutes, note), 201)


@app.delete("/api/me/training/{entry_id}")
def delete_my_training(entry_id: int, request: Request):
    user = require_user(request)
    if not 0 < entry_id < 2 ** 62 or not personal.delete_entry(user["id"], entry_id):
        return _error(404, "entry_not_found", "Запись не найдена")
    return _json({"ok": True})


def _my_norms(user, request):
    nick = _own_nickname(user)
    profile = ensure_player(nick, request)
    result = level_norms.build_norms(profile, stats.get_match_rows(nick))
    result["nickname"] = profile["nickname"]
    result["elo"] = profile.get("current_elo")
    result["pending_matches"] = len(level_norms.pending_matches(nick))
    return result


@app.get("/api/me/level-norms")
def my_level_norms(request: Request):
    """Мои показатели против игроков моего уровня FACEIT (данные FACEIT Data API и базы)."""

    return _json(_my_norms(require_user(request), request))


@app.post("/api/me/level-norms/refresh")
def refresh_my_level_norms(request: Request):
    """Догрузить игроков из моих недавних матчей (до 15 матчей, 2 запроса FACEIT на матч)."""

    user = require_user(request)
    nick = _own_nickname(user)
    profile = ensure_player(nick, request)
    limiter.hit(f"norms:user:{user['id']}", NORMS_REFRESH_PER_USER_DAY, 86400,
                "Нормы можно обновлять несколько раз в день. Попробуйте завтра")
    limiter.hit("norms:all", NORMS_REFRESH_PER_HOUR, 3600,
                "Сайт сейчас обновляет много норм. Попробуйте позже")
    lock = _player_lock("norms:" + nick)
    if not lock.acquire(blocking=False):
        return _error(409, "refresh_in_progress", "Нормы уже обновляются, подождите немного")
    try:
        refreshed = level_norms.refresh_samples(nick, profile.get("faceit_player_id"))
    finally:
        lock.release()
    return _json({**_my_norms(user, request), "refreshed": refreshed})


def _personal_context(user, nickname):
    """Цели, дневник и нормы уровня для ИИ — только когда разбирается свой ник."""

    own = (user.get("faceit_nickname") or "").strip().lower()
    if not own or own != nickname.strip().lower():
        return None
    try:
        entries = personal.list_entries(user["id"], 60)
        rows = _rows_or_empty(nickname)
        goals = _goals_with_progress(user, rows_by_nick={nickname.lower(): rows})
        effect = progress.journal_effect(entries, rows) if entries else None
        norms = level_norms.build_norms(stats.get_player_profile(nickname), rows)
        return progress.describe_for_ai(goals, effect, entries, norms) or None
    except Exception as error:  # личный блок не должен ломать разбор
        log.warning("Личный контекст для ИИ не собран: %s", error)
        return None


@app.get("/api/matches/{match_id}")
def match_details(match_id: str, nickname: str | None = Query(None, description="Чей это матч")):
    """Оба состава матча с показателями каждого игрока (FACEIT Data API)."""

    board = get_scoreboard(match_id)
    result = {**board, "player": None}
    if nickname:
        row = stats.get_player_match(nickname, match_id)
        result["player"] = {"nickname": nickname, **(row or {})}
        result["finished_at"] = (row or {}).get("finished_at")
    return _json(result)


@app.get("/api/training/catalog")
def training_catalog():
    """Каталог тренировок Cybershoke и карт для гайда по раскидкам."""

    return _json(load_catalog())


@app.get("/api/benchmarks/{skill_level}")
def benchmarks(skill_level: int):
    return _json(stats.get_benchmarks(skill_level))


# ---------- сайт ----------

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


def _static_version():
    """Версия статики по времени изменения файлов: после правки JS/CSS браузер
    получает новый адрес и не берёт старый файл из кэша."""

    newest = max(f.stat().st_mtime_ns for f in WEB_DIR.rglob("*") if f.suffix in (".js", ".css"))
    return format(newest // 1_000_000, "x")


def _page(name):
    html = (WEB_DIR / f"{name}.html").read_text("utf-8")
    version = _static_version()
    html = re.sub(r'((?:src|href)="/static/[^"?]+)"', lambda m: f'{m.group(1)}?v={version}"', html)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

# Без входа доступны только страница входа, вход/регистрация, статика и проверка здоровья.
# Всё остальное (страницы сайта, API статистики, ИИ, документация API) только для пользователей.
PUBLIC_PATHS = {"/login", "/api/health", "/api/auth/login", "/api/auth/register",
                "/api/auth/logout", "/api/auth/me", "/favicon.ico"}
PUBLIC_PREFIXES = ("/static/",)


def _is_public(path):
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


async def _login_gate(request: Request):
    """Ответ для гостя на закрытый адрес: страницы ведут на /login, API отвечает 401."""

    path = request.url.path
    if _is_public(path):
        return None
    try:
        user = await run_in_threadpool(current_user, request)
    except psycopg.OperationalError as error:
        return _db_unavailable(request, error)
    if user:
        return None
    if path.startswith("/api/"):
        return _error(401, "auth_required", "Войдите в аккаунт, чтобы пользоваться сайтом")
    target = path + (f"?{request.url.query}" if request.url.query else "")
    return RedirectResponse("/login?next=" + quote(target, safe=""), status_code=303)


@app.middleware("http")
async def _guard_and_headers(request: Request, call_next):
    """Защита запросов и заголовки ответа.

    - запросы, меняющие данные, принимаются только со своего сайта (проверка Origin);
    - слишком большие тела запросов отклоняются;
    - гость (без входа) видит только страницу входа;
    - статику браузер каждый раз проверяет (ETag), а не держит старую копию.
    """

    path = request.url.path
    if path.startswith("/api/") and request.method in UNSAFE_METHODS:
        origin = request.headers.get("origin")
        cross_site = request.headers.get("sec-fetch-site") == "cross-site"
        if (origin and urlparse(origin).netloc != request.headers.get("host")) or (not origin and cross_site):
            return _error(403, "bad_origin", "Запрос с чужого сайта отклонён")
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return _error(413, "too_large", "Слишком большой запрос")

    gate = await _login_gate(request)
    if gate is not None:
        return _with_headers(path, gate)
    return _with_headers(path, await call_next(request))


# Скрипты только свои (без inline), картинки с CDN FACEIT/Steam/GitHub, шрифты Google.
CSP = ("default-src 'self'; script-src 'self'; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: https:; "
       "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; "
       "frame-ancestors 'none'")
# Swagger (/docs) грузит скрипты с CDN и inline-скрипт, ему строгая CSP не подходит.
CSP_SKIP = ("/docs", "/redoc")


def _with_headers(path, response):
    if path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    if path.startswith("/api/me") or path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if not path.startswith(CSP_SKIP):
        response.headers.setdefault("Content-Security-Policy", CSP)
    if os.getenv("COOKIE_SECURE") == "1":  # сайт только по HTTPS: браузер запомнит это на год
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


@app.get("/", include_in_schema=False)
def page_home():
    return _page("index")


@app.get("/player/{nickname}", include_in_schema=False)
def page_player(nickname: str):
    return _page("player")


@app.get("/player/{nickname}/matches", include_in_schema=False)
def page_matches(nickname: str):
    return _page("matches")


@app.get("/player/{nickname}/maps", include_in_schema=False)
def page_maps(nickname: str):
    return _page("maps")


@app.get("/player/{nickname}/match/{match_id}", include_in_schema=False)
def page_match(nickname: str, match_id: str):
    return _page("match")


@app.get("/player/{nickname}/insights", include_in_schema=False)
def page_insights(nickname: str):
    return _page("insights")


@app.get("/compare", include_in_schema=False)
def page_compare():
    return _page("compare")


@app.get("/nades", include_in_schema=False)
def page_nades():
    return _page("nades")


@app.get("/ai", include_in_schema=False)
def page_ai():
    return _page("ai")


@app.get("/progress", include_in_schema=False)
def page_progress():
    return _page("progress")


@app.get("/login", include_in_schema=False)
def page_login():
    return _page("login")


@app.get("/account", include_in_schema=False)
def page_account():
    return _page("account")
