from __future__ import annotations

import argparse
import sys

from ddnethelper.config import load_config, save_config


def main() -> int:
    parser = argparse.ArgumentParser(description="DDnetHelper — оверлей со статистикой игроков DDNet")
    parser.add_argument("--nick", help="ник, за которым следить (перезапишет config.json)")
    args = parser.parse_args()

    try:
        from PyQt6.QtWidgets import QApplication, QInputDialog
    except ImportError:
        print("Не установлен PyQt6. Выполни: python -m pip install -r requirements.txt")
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName("DDnetHelper")
    app.setApplicationDisplayName("DDnetHelper")

    cfg = load_config()
    if args.nick:
        cfg["nickname"] = args.nick.strip()
        save_config(cfg)

    if not (cfg.get("nickname") or "").strip():
        nick, ok = QInputDialog.getText(
            None, "DDnetHelper", "Твой ник в DDNet (как в игре):"
        )
        if not ok or not nick.strip():
            return 0
        cfg["nickname"] = nick.strip()
        save_config(cfg)

    from ddnethelper.overlay import Overlay

    window = Overlay(cfg)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
