from __future__ import annotations

import copy
import json
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = APP_DIR / "config.json"

DEFAULTS: dict = {
    "nickname": "",
    "hotkey": "ctrl+shift+d",
    "poll_interval_sec": 4,
    "hidden_poll_interval_sec": 20,
    "geometry": None,
    "opacity": 0.97,
    "click_through": False,
}


def load_config() -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if isinstance(raw, dict):
        for key in DEFAULTS:
            if key in raw:
                cfg[key] = raw[key]
    return cfg


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(
            json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass
