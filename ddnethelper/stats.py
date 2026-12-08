from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests

from . import __version__

DDNET_JSON = "https://ddnet.org/players/?json2={name}"
DDSTATS_PROFILE = "https://ddstats.tw/profile/json?player={name}"
DDSTATS_PLAYER = "https://ddstats.tw/player/json?player={name}"
USER_AGENT = f"DDnetHelper/{__version__} (+https://ddnet.org)"

_local = threading.local()


def _session() -> requests.Session:
    session = getattr(_local, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        _local.session = session
    return session


def _get_json(url: str, timeout: float = 25.0):
    response = _session().get(url, timeout=timeout)
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def fetch_official(name: str) -> dict | None:
    data = _get_json(DDNET_JSON.format(name=quote(name, safe="")))
    return data if isinstance(data, dict) and data else None


def fetch_profile(name: str) -> dict | None:
    data = _get_json(DDSTATS_PROFILE.format(name=quote(name, safe="")), timeout=15.0)
    return data if isinstance(data, dict) and data else None


def fetch_ddstats(name: str) -> dict | None:
    data = _get_json(DDSTATS_PLAYER.format(name=quote(name, safe="")))
    return data if isinstance(data, dict) and data else None


def _safe(func, name):
    try:
        return func(name)
    except Exception:
        return None


def _num(value):
    return value if isinstance(value, (int, float)) else None


def _finish_rows(official: dict) -> list[dict]:
    rows = []
    for item in official.get("last_finishes") or []:
        if not isinstance(item, dict):
            continue
        rows.append(
            {
                "timestamp": item.get("timestamp"),
                "map": item.get("map") or "—",
                "time": item.get("time"),
                "type": item.get("type") or "",
                "country": item.get("country") or "",
            }
        )
    return rows


def _types(official: dict) -> list[dict]:
    out = []
    for type_name, payload in (official.get("types") or {}).items():
        if not isinstance(payload, dict):
            continue
        maps = payload.get("maps") or {}
        finished = sum(1 for m in maps.values() if isinstance(m, dict) and (m.get("finishes") or 0) > 0)
        pts = (payload.get("points") or {}).get("points")
        out.append(
            {
                "name": type_name,
                "finished": finished,
                "total": len(maps),
                "points": pts,
            }
        )
    out.sort(key=lambda t: -t["total"])
    return out


def _completion(ddstats: dict) -> list[dict]:
    out = []
    for item in ddstats.get("completion_progress") or []:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "name": item.get("category") or "—",
                "finished": item.get("maps_finished") or 0,
                "total": item.get("maps_total") or 0,
                "points": None,
            }
        )
    out.sort(key=lambda t: -t["total"])
    return out


def _name_history(ddstats: dict, profile: dict) -> list[dict]:
    groups: dict[tuple[str, str], dict] = {}
    for record in ddstats.get("recent_player_info") or []:
        if not isinstance(record, dict):
            continue
        name = (record.get("name") or "").strip()
        clan = (record.get("clan") or "").strip()
        if not name:
            continue
        key = (name, clan)
        entry = groups.setdefault(
            key,
            {"name": name, "clan": clan, "last_seen": "", "seconds": 0},
        )
        entry["seconds"] += record.get("seconds_played") or 0
        last_seen = record.get("last_seen") or ""
        if last_seen > entry["last_seen"]:
            entry["last_seen"] = last_seen
    if not groups and profile.get("name"):
        groups[(profile["name"], (profile.get("clan") or "").strip())] = {
            "name": profile["name"],
            "clan": (profile.get("clan") or "").strip(),
            "last_seen": "",
            "seconds": 0,
        }
    history = list(groups.values())
    history.sort(key=lambda h: h["last_seen"] or "", reverse=True)
    return history


def _playtime_months(ddstats: dict) -> list[dict]:
    out = []
    for item in ddstats.get("playtime_per_month") or []:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "label": item.get("month") or item.get("year_month") or "",
                "hours": (item.get("seconds_played") or 0) / 3600.0,
            }
        )
        if len(out) >= 6:
            break
    return out


def _most_played_maps(ddstats: dict) -> list[dict]:
    out = []
    for item in ddstats.get("most_played_maps") or []:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "name": item.get("map_name") or "—",
                "hours": (item.get("seconds_played") or 0) / 3600.0,
            }
        )
        if len(out) >= 5:
            break
    return out


def summarize(name: str, official: dict | None, profile: dict | None, ddstats: dict | None) -> dict:
    official = official or {}
    profile = profile or {}
    ddstats = ddstats or {}

    points_obj = official.get("points") or {}
    ds_points = (ddstats.get("points") or {}).get("points") or {}
    ds_total = ds_points.get("Total") if isinstance(ds_points, dict) else None
    general = ddstats.get("general_activity") or {}

    types = _types(official)
    if not types:
        types = _completion(ddstats)
    maps_finished = sum(t["finished"] for t in types)
    maps_total = sum(t["total"] for t in types)

    hours_total = None
    total_seconds = _num(general.get("total_seconds_played"))
    if total_seconds:
        hours_total = total_seconds / 3600.0

    hours_year = _num(official.get("hours_played_past_365_days"))
    activity = [a for a in (official.get("activity") or []) if isinstance(a, dict)]
    hours_30d = None
    if activity:
        hours_30d = float(sum((a.get("hours_played") or 0) for a in activity[-30:]))

    first_finish = None
    ff = official.get("first_finish")
    if isinstance(ff, dict) and ff.get("timestamp"):
        first_finish = {
            "timestamp": ff.get("timestamp"),
            "map": ff.get("map") or "—",
            "time": ff.get("time"),
        }

    favorite = official.get("favorite_server") or {}
    favorite_server = favorite.get("server") if isinstance(favorite, dict) else None

    return {
        "name": name,
        "clan": (profile.get("clan") or "").strip(),
        "country": profile.get("country"),
        "points": _num(points_obj.get("points")) if points_obj.get("points") is not None else _num(profile.get("points")),
        "points_rank": _num(points_obj.get("rank")) or (ds_total or {}).get("rank"),
        "points_total": _num(points_obj.get("total")),
        "team_rank": _num((official.get("team_rank") or {}).get("rank")),
        "solo_rank": _num((official.get("rank") or {}).get("rank")),
        "hours_total": hours_total,
        "hours_since": general.get("start_of_playtime"),
        "hours_year": hours_year,
        "hours_30d": hours_30d,
        "maps_finished": maps_finished,
        "maps_total": maps_total,
        "types": types,
        "last_finishes": _finish_rows(official),
        "first_finish": first_finish,
        "favorite_server": favorite_server,
        "name_history": _name_history(ddstats, profile),
        "playtime_months": _playtime_months(ddstats),
        "most_played_maps": _most_played_maps(ddstats),
        "has_official": bool(official),
        "has_ddstats": bool(ddstats) or bool(profile),
    }


def build_details(name: str) -> dict:
    """Тянет официальную статистику DDNet и DDStats параллельно и сводит в один словарь."""
    with ThreadPoolExecutor(max_workers=3) as executor:
        f_official = executor.submit(_safe, fetch_official, name)
        f_profile = executor.submit(_safe, fetch_profile, name)
        f_ddstats = executor.submit(_safe, fetch_ddstats, name)
        official = f_official.result()
        profile = f_profile.result()
        ddstats = f_ddstats.result()
    result = summarize(name, official, profile, ddstats)
    result["profile_url"] = f"https://ddnet.org/players/{quote(name, safe='')}/"
    result["ddstats_url"] = f"https://ddstats.tw/player?player={quote(name, safe='')}"
    return result
