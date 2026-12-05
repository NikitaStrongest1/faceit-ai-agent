import time

import requests

from config.settings import FACEIT_API_KEY

BASE_URL = "https://open.faceit.com/data/v4"

HISTORY_PAGE_SIZE = 100
MAX_RETRIES = 4
TIMEOUT_SECONDS = 20


class FaceitAPIError(Exception):
    """Ошибка FACEIT API (кроме 404)."""


class FaceitRateLimitError(FaceitAPIError):
    """FACEIT вернул 429 даже после повторов."""


_session = requests.Session()
_session.headers.update({
    "Authorization": f"Bearer {FACEIT_API_KEY}",
    "Accept": "application/json",
})


def make_request(url, params=None, raise_errors=False):
    """GET с повторами при 429 и 5xx.

    Возвращает JSON, либо None при 404. Остальные ошибки:
    raise_errors=True -> исключение, иначе None (старое поведение).
    """

    last_error = None

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = _session.get(url, params=params, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as error:
            last_error = FaceitAPIError(f"Request error: {error}")
            time.sleep(min(2 ** attempt, 10))
            continue

        if response.status_code == 200:
            return response.json()

        if response.status_code == 404:
            return None

        if response.status_code == 429 or response.status_code >= 500:
            retry_after = response.headers.get("Retry-After")
            try:
                delay = float(retry_after) if retry_after else 2 ** attempt
            except ValueError:
                delay = 2 ** attempt

            if response.status_code == 429:
                last_error = FaceitRateLimitError("FACEIT API rate limit (429)")
            else:
                last_error = FaceitAPIError(f"FACEIT API error {response.status_code}")

            time.sleep(min(delay, 30))
            continue

        last_error = FaceitAPIError(
            f"FACEIT API error {response.status_code}: {response.text[:300]}"
        )
        break

    if raise_errors:
        raise last_error

    print(last_error)
    return None


def get_player(nickname, raise_errors=False):
    return make_request(
        f"{BASE_URL}/players",
        {"nickname": nickname, "game": "cs2"},
        raise_errors=raise_errors,
    )


def get_player_matches(player_id, limit=20, offset=0, from_ts=None, to_ts=None,
                       raise_errors=False):
    params = {"game": "cs2", "limit": limit, "offset": offset}

    if from_ts is not None:
        params["from"] = int(from_ts)
    if to_ts is not None:
        params["to"] = int(to_ts)

    return make_request(
        f"{BASE_URL}/players/{player_id}/history",
        params,
        raise_errors=raise_errors,
    )


def iter_player_history(player_id, max_matches=None, from_ts=None, to_ts=None):
    """Вся история матчей игрока, страницами по 100 (от новых к старым)."""

    offset = 0
    returned = 0

    while True:
        page_size = HISTORY_PAGE_SIZE
        if max_matches is not None:
            page_size = min(page_size, max_matches - returned)
            if page_size <= 0:
                return

        page = get_player_matches(
            player_id,
            limit=page_size,
            offset=offset,
            from_ts=from_ts,
            to_ts=to_ts,
            raise_errors=True,
        )

        items = (page or {}).get("items", [])

        for item in items:
            yield item
            returned += 1

        if len(items) < page_size:
            return

        offset += len(items)


def get_match_stats(match_id, raise_errors=False):
    return make_request(f"{BASE_URL}/matches/{match_id}/stats", raise_errors=raise_errors)


def get_match_details(match_id, raise_errors=False):
    return make_request(f"{BASE_URL}/matches/{match_id}", raise_errors=raise_errors)


def get_player_lifetime_stats(player_id, raise_errors=False):
    return make_request(
        f"{BASE_URL}/players/{player_id}/stats/cs2",
        raise_errors=raise_errors,
    )


def get_my_stats(match_stats, player_id):
    if not match_stats:
        return None

    for round_data in match_stats.get("rounds", []):
        for team in round_data.get("teams", []):
            for player in team.get("players", []):
                if player.get("player_id") == player_id:
                    return player.get("player_stats")

    return None
