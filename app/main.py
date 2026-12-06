"""Веб-API и сайт FACEIT Analytics.

Запуск:  uvicorn app.main:app --reload
Сайт: http://127.0.0.1:8000   Документация API: http://127.0.0.1:8000/docs
"""

import os
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from services import stats_service as stats
from services.ai_analysis import AIUnavailableError, get_ai_advice
from services.faceit_api import FaceitAPIError, FaceitRateLimitError
from services.faceit_import import PlayerNotFoundError, sync_player
from services.insights import build_insights
from services.match_details import MatchNotFoundError, get_scoreboard
from services.training import load_catalog

# Сколько матчей грузить при первом обращении к новому игроку.
# Полная история: POST /api/players/{nickname}/sync?full=true
AUTO_SYNC_MATCHES = int(os.getenv("AUTO_SYNC_MATCHES", "100"))

app = FastAPI(
    title="FACEIT Analytics API",
    version="1.0.0",
    description="Статистика CS2 игроков FACEIT: фильтры, сравнение, сильные и "
                "слабые стороны, советы ИИ.",
)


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


def ensure_player(nickname: str):
    """Если игрока ещё нет в базе — загружаем его последние матчи."""

    try:
        return stats.get_player_profile(nickname)
    except stats.PlayerNotInDatabaseError:
        sync_player(nickname, max_matches=AUTO_SYNC_MATCHES, force=True)
        return stats.get_player_profile(nickname)


def _benchmarks_for(nickname):
    profile = stats.get_player_profile(nickname)
    return stats.get_benchmarks(profile.get("skill_level"))


# ---------- эндпоинты ----------

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/players")
def players_list(limit: int = Query(50, ge=1, le=500)):
    """Игроки, которые уже загружены в базу."""

    return _json(stats.list_players(limit))


@app.get("/api/players/{nickname}")
def player_profile(nickname: str):
    """Профиль игрока из базы. Новый игрок загружается автоматически."""

    return _json(ensure_player(nickname))


@app.post("/api/players/{nickname}/sync")
def player_sync(
    nickname: str,
    full: bool = Query(False, description="Загрузить всю историю, а не последние матчи"),
    force: bool = Query(False, description="Игнорировать паузу между синхронизациями"),
):
    """Загрузить новые матчи игрока с FACEIT."""

    result = sync_player(
        nickname,
        max_matches=None if full else AUTO_SYNC_MATCHES,
        force=force,
    )
    return _json(result)


@app.get("/api/players/{nickname}/stats")
def player_stats(nickname: str, f: FilterParams = Depends()):
    ensure_player(nickname)
    return _json(stats.get_stats(f.for_player(nickname)))


@app.get("/api/players/{nickname}/maps")
def player_maps(nickname: str, f: FilterParams = Depends()):
    ensure_player(nickname)
    return _json(stats.get_map_stats(f.for_player(nickname)))


@app.get("/api/players/{nickname}/matches")
def player_matches(nickname: str, f: FilterParams = Depends()):
    ensure_player(nickname)
    return _json(stats.get_matches(f.for_player(nickname)))


@app.get("/api/compare")
def compare(
    a: str = Query(..., description="Ник первого игрока"),
    b: str = Query(..., description="Ник второго игрока"),
    f: FilterParams = Depends(),
):
    """Два игрока с одними фильтрами: обе статистики, разница, общие карты, форма."""

    ensure_player(a)
    ensure_player(b)
    return _json(stats.compare_players(f.for_player(a), b))


@app.get("/api/players/{nickname}/compare-periods")
def compare_periods(
    nickname: str,
    a_from: date | None = None,
    a_to: date | None = None,
    b_from: date | None = None,
    b_to: date | None = None,
    map_name: str | None = Query(None, alias="map"),
):
    """Один игрок, два периода: A (обычно новый) против B (старый)."""

    ensure_player(nickname)
    fa = stats.StatsFilter(nickname, a_from, a_to, None, map_name)
    fb = stats.StatsFilter(nickname, b_from, b_to, None, map_name)
    return _json(stats.compare_periods(fa, fb))


@app.get("/api/players/{nickname}/insights")
def player_insights(nickname: str, f: FilterParams = Depends()):
    """Сильные стороны, зоны роста, роль и советы по картам (правила, без ИИ)."""

    ensure_player(nickname)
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

    model_config = {"populate_by_name": True}


def _ai_context(nickname, map_name=None):
    """Доп. данные для ИИ: профиль, форма последних 10 матчей и сами матчи."""

    last10 = stats.StatsFilter(nickname, None, None, 10, map_name)
    return {
        "profile": stats.get_player_profile(nickname),
        "form": stats.get_stats(last10),
        "recent": stats.get_matches(last10),
    }


@app.post("/api/players/{nickname}/ai-advice")
def ai_advice(nickname: str, body: AdviceRequest | None = None):
    """Развёрнутые советы ИИ по скиллу и картам на основе статистики и правил."""

    body = body or AdviceRequest()
    ensure_player(nickname)
    flt = stats.StatsFilter(nickname, body.date_from, body.date_to, body.last_n, body.map)
    player_stats_data = stats.get_stats(flt)
    maps = stats.get_map_stats(flt)
    insights = build_insights(player_stats_data, _benchmarks_for(nickname), maps)
    advice = get_ai_advice(player_stats_data, insights, maps, body.question, body.use_cache,
                           body.language, context=_ai_context(nickname, body.map))
    return _json({"filter": flt.describe(), "insights": insights, "map_stats": maps, **advice})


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


@app.middleware("http")
async def _static_revalidate(request: Request, call_next):
    """Статику браузер каждый раз проверяет (ETag), а не держит старую копию."""

    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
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
