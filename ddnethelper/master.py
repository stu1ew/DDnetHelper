from __future__ import annotations

import threading

import requests

from . import __version__

MASTER_URL = "https://master1.ddnet.org/ddnet/15/servers.json"
USER_AGENT = f"DDnetHelper/{__version__} (+https://ddnet.org)"

_local = threading.local()


def _session() -> requests.Session:
    session = getattr(_local, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT})
        _local.session = session
    return session


def fetch_master(timeout: float = 12.0) -> dict:
    response = _session().get(MASTER_URL, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _matches(server: dict, nickname: str) -> bool:
    want = nickname.casefold()
    for client in (server.get("info") or {}).get("clients") or []:
        name = (client.get("name") or "").strip()
        clan = (client.get("clan") or "").strip()
        if name.casefold() == want:
            return True
        if clan and f"{clan} {name}".casefold() == want:
            return True
    return False


def _build(server: dict) -> dict:
    info = server.get("info") or {}
    addresses = server.get("addresses") or []
    players = []
    for client in info.get("clients") or []:
        players.append(
            {
                "name": (client.get("name") or "").strip(),
                "clan": (client.get("clan") or "").strip(),
                "country": client.get("country"),
                "score": client.get("score") or 0,
                "is_player": bool(client.get("is_player", True)),
                "afk": bool(client.get("afk", False)),
                "team": client.get("team") if client.get("team") is not None else -1,
                "skin": (client.get("skin") or {}).get("name", ""),
            }
        )
    players.sort(key=lambda p: (not p["is_player"], p["team"] if p["team"] >= 0 else 99, -p["score"], p["name"].casefold()))
    return {
        "name": info.get("name") or "—",
        "map": (info.get("map") or {}).get("name") or "—",
        "game_type": info.get("game_type") or "",
        "max_players": info.get("max_players") or 0,
        "passworded": bool(info.get("passworded")),
        "address": addresses[0] if addresses else "",
        "players": players,
    }


def find_server(nickname: str, timeout: float = 12.0) -> dict | None:
    """Возвращает сервер, на котором сейчас есть игрок с указанным ником."""
    nickname = nickname.strip()
    if not nickname:
        return None
    payload = fetch_master(timeout=timeout)
    server = next(
        (srv for srv in payload.get("servers", []) if _matches(srv, nickname)),
        None,
    )
    return _build(server) if server else None
