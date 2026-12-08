from __future__ import annotations

import time
from datetime import datetime

from PyQt6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QGuiApplication, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QSizeGrip,
    QSizePolicy,
    QSplitter,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import master, render, stats, theme
from .cache import Cache
from .config import APP_DIR, save_config
from .hotkey import HotkeyListener

MUTED = QColor("#7c8798")
SPECTATOR = QColor("#6b7688")
AFK = QColor("#9aa6b8")


class _Signals(QObject):
    done = pyqtSignal(object)
    failed = pyqtSignal(str)


class Call(QRunnable):
    def __init__(self, fn, *args):
        super().__init__()
        self.signals = _Signals()
        self._fn = fn
        self._args = args

    def run(self) -> None:
        try:
            self.signals.done.emit(self._fn(*self._args))
        except Exception as exc:  # noqa: BLE001 - ошибки уходят в UI
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


def _load_server(nickname: str):
    return master.find_server(nickname)


def _load_profile(name: str):
    try:
        profile = stats.fetch_profile(name)
        return {"name": name, "profile": profile, "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "profile": None, "error": str(exc)}


def _load_details(name: str):
    try:
        return {"name": name, "details": stats.build_details(name), "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "details": None, "error": str(exc)}


class DragHeader(QFrame):
    def __init__(self, window: "Overlay"):
        super().__init__(window)
        self._window = window
        self._drag = None

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self._window.move(event.globalPosition().toPoint() - self._drag)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag = None
        super().mouseReleaseEvent(event)


class Overlay(QWidget):
    hotkey_pressed = pyqtSignal()

    DETAILS_TTL_MEM = 900
    DETAILS_TTL_DISK = 3600
    PROFILE_TTL_MEM = 1800
    PROFILE_TTL_DISK = 6 * 3600

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self.cache = Cache(APP_DIR / "cache.db")
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(6)

        self.server: dict | None = None
        self.players: list[dict] = []
        self.server_seen_at = 0.0
        self.selected_name: str | None = None

        self._master_busy = False
        self._table_sig = None
        self._profiles: dict[str, tuple[float, dict | None]] = {}
        self._profile_inflight: set[str] = set()
        self._details: dict[str, tuple[float, dict]] = {}
        self._details_inflight: set[str] = set()
        self._hotkey: HotkeyListener | None = None
        self._last_status = ""

        self._build_ui()
        self._restore_geometry()

        self.hotkey_pressed.connect(self.toggle_visibility)
        spec = self.cfg.get("hotkey") or "ctrl+shift+d"
        self._hotkey = HotkeyListener(spec, self.hotkey_pressed.emit)
        self._hotkey.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_master)
        self.timer.start(max(2, int(self.cfg.get("poll_interval_sec", 4))) * 1000)
        QTimer.singleShot(150, self.poll_master)
        self._apply_click_through()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        self.setWindowTitle("DDnetHelper")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(720, 420)
        self.resize(1000, 580)
        self.setStyleSheet(theme.QSS)
        try:
            self.setWindowOpacity(float(self.cfg.get("opacity", 0.97)))
        except (TypeError, ValueError):
            pass

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(0)

        panel = QFrame()
        panel.setObjectName("panel")
        outer.addWidget(panel)

        root = QVBoxLayout(panel)
        root.setContentsMargins(14, 10, 14, 8)
        root.setSpacing(6)

        header = DragHeader(self)
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(2, 0, 0, 0)
        header_layout.setSpacing(6)

        self.dot = QLabel("●")
        self.dot.setObjectName("dot")
        self.dot.setProperty("active", False)

        title = QLabel("DDNet Helper")
        title.setObjectName("title")

        self.server_label = QLabel("поиск сервера…")
        self.server_label.setObjectName("serverLabel")
        self.server_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        self.server_label.setMinimumWidth(120)

        self.btn_nick = QPushButton("ник")
        self.btn_nick.setToolTip("Изменить ник, за которым следим")
        self.btn_nick.clicked.connect(self._edit_nickname)

        self.btn_pin = QPushButton("📌")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setToolTip("Клики проходят сквозь окно (снять можно хоткеем)")
        self.btn_pin.clicked.connect(self._toggle_pin)

        self.btn_hide = QPushButton("–")
        self.btn_hide.setToolTip("Скрыть (вернуть — хоткей)")
        self.btn_hide.clicked.connect(self.hide)

        self.btn_close = QPushButton("×")
        self.btn_close.setToolTip("Закрыть")
        self.btn_close.clicked.connect(self.close)

        header_layout.addWidget(self.dot)
        header_layout.addWidget(title)
        header_layout.addSpacing(4)
        header_layout.addWidget(self.server_label, 1)
        header_layout.addWidget(self.btn_nick)
        header_layout.addWidget(self.btn_pin)
        header_layout.addWidget(self.btn_hide)
        header_layout.addWidget(self.btn_close)
        root.addWidget(header)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Игрок", "Клан", "Очки", "Счёт", "Стр", "T"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setWordWrap(False)
        self.table.setMouseTracking(True)
        header_view = self.table.horizontalHeader()
        header_view.setHighlightSections(False)
        header_view.setStretchLastSection(False)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for index, width in ((1, 120), (2, 74), (3, 62), (4, 50), (5, 34)):
            header_view.setSectionResizeMode(index, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(index, width)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.itemSelectionChanged.connect(self._on_selection)

        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(True)
        self.detail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.detail.document().setDocumentMargin(0)
        self.detail.setHtml(render.empty_card())
        self.detail.setMinimumWidth(280)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.table)
        splitter.addWidget(self.detail)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setSizes([600, 360])
        self.splitter = splitter
        root.addWidget(splitter, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 0, 0)
        self.status = QLabel("…")
        self.status.setObjectName("status")
        self.status.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        footer.addWidget(self.status, 1)
        footer.addWidget(grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        root.addLayout(footer)

        self._init_tray()

    def _make_icon(self) -> QIcon:
        pix = QPixmap(32, 32)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.ACCENT))
        painter.drawRoundedRect(2, 2, 28, 28, 9, 9)
        painter.setPen(QColor("#0f1219"))
        painter.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "D")
        painter.end()
        return QIcon(pix)

    def _init_tray(self) -> None:
        self.tray: QSystemTrayIcon | None = None
        self._pin_action = None
        try:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                return
            tray = QSystemTrayIcon(self._make_icon(), self)
            menu = QMenu()
            action = menu.addAction("Клики сквозь окно")
            action.setCheckable(True)
            action.setChecked(bool(self.cfg.get("click_through")))
            action.toggled.connect(self._set_pin)
            menu.addSeparator()
            menu.addAction("Показать / скрыть", self.toggle_visibility)
            menu.addAction("Сбросить позицию окна", self._center_on_screen)
            menu.addAction("Выход", self.close)
            tray.setContextMenu(menu)
            tray.setToolTip("DDnetHelper")
            tray.activated.connect(self._on_tray)
            tray.show()
            self.tray = tray
            self._pin_action = action
            self._tray_menu = menu
        except Exception:
            self.tray = None

    def _on_tray(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_visibility()

    def _apply_click_through(self) -> None:
        on = bool(self.cfg.get("click_through"))
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, on)
        if self.isVisible():
            self.show()

    # ---------- Геометрия / настройки ----------

    def _restore_geometry(self) -> None:
        geometry = self.cfg.get("geometry") or {}
        try:
            width = int(geometry.get("w", 1000))
            height = int(geometry.get("h", 580))
            self.resize(max(720, width), max(420, height))
            x = geometry.get("x")
            y = geometry.get("y")
            if x is not None and y is not None:
                self.move(int(x), int(y))
                screen = self.screen() or QGuiApplication.primaryScreen()
                if screen is not None and not screen.availableGeometry().intersects(self.frameGeometry()):
                    self._center_on_screen()
            else:
                self._center_on_screen()
        except (TypeError, ValueError):
            pass

    def _center_on_screen(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.top() + 70)

    def _save_geometry(self) -> None:
        self.cfg["geometry"] = {
            "x": self.x(), "y": self.y(), "w": self.width(), "h": self.height(),
        }
        save_config(self.cfg)

    def _edit_nickname(self) -> None:
        current = self.cfg.get("nickname") or ""
        nick, ok = QInputDialog.getText(
            self, "Ник в DDNet", "За каким ником следить:", text=current
        )
        if not ok:
            return
        nick = nick.strip()
        if not nick or nick == current:
            return
        self.cfg["nickname"] = nick
        save_config(self.cfg)
        self.server = None
        self.players = []
        self.server_seen_at = 0.0
        self.selected_name = None
        self._table_sig = None
        self._details.clear()
        self._profiles.clear()
        self._rebuild_table()
        self.detail.setHtml(render.empty_card())
        self._update_header()
        self._set_status(f"Ищу ник «{nick}» на серверах…")
        self.poll_master()

    def _toggle_pin(self) -> None:
        self._set_pin(self.btn_pin.isChecked())

    def _set_pin(self, on: bool) -> None:
        on = bool(on)
        self.cfg["click_through"] = on
        save_config(self.cfg)
        self.btn_pin.blockSignals(True)
        self.btn_pin.setChecked(on)
        self.btn_pin.blockSignals(False)
        action = getattr(self, "_pin_action", None)
        if action is not None:
            action.blockSignals(True)
            action.setChecked(on)
            action.blockSignals(False)
        self._apply_click_through()
        self._set_status(self._last_status)

    # ---------- Опрос мастера ----------

    def poll_master(self) -> None:
        if self._master_busy:
            return
        nick = (self.cfg.get("nickname") or "").strip()
        if not nick:
            self._set_status("Ник не задан — нажми «ник» в шапке")
            return
        self._master_busy = True
        call = Call(_load_server, nick)
        call.signals.done.connect(self._on_master_done)
        call.signals.failed.connect(self._on_master_failed)
        self.pool.start(call)

    def _on_master_done(self, server) -> None:
        self._master_busy = False
        now = time.time()
        if server:
            self.server_seen_at = now
            self.server = server
            self.players = server["players"]
            self._update_header()
            self._rebuild_table()
            self._ensure_profiles()
            self._set_status(
                f"Обновлено {datetime.now().strftime('%H:%M:%S')} · "
                f"{len(self.players)} игроков на сервере"
            )
            return
        if now - self.server_seen_at > 20:
            if self.server is not None:
                self.server = None
                self.players = []
                self._table_sig = None
                self._update_header()
                self._rebuild_table()
            nick = self.cfg.get("nickname") or "?"
            self._set_status(f"Ник «{nick}» не найден на серверах DDNet")

    def _on_master_failed(self, message: str) -> None:
        self._master_busy = False
        self._set_status(f"Ошибка сети: {message}")

    def _update_header(self) -> None:
        if self.server:
            self.dot.setProperty("active", True)
            self.server_label.setText(
                f"{self.server['name']} · {self.server['map']} · "
                f"{len(self.players)}/{self.server['max_players']}"
            )
            self.server_label.setToolTip(self.server.get("address", ""))
        else:
            self.dot.setProperty("active", False)
            self.server_label.setText("нет сервера")
            self.server_label.setToolTip("")
        self.dot.style().unpolish(self.dot)
        self.dot.style().polish(self.dot)

    def _set_status(self, text: str) -> None:
        self._last_status = text
        if self.cfg.get("click_through"):
            text += "  ·  📌 клики сквозь окно"
        self.status.setText(text)

    # ---------- Таблица ----------

    def _rebuild_table(self) -> None:
        signature = tuple(
            (p["name"], p["clan"], p["score"], p["team"], p["afk"], p["is_player"], p["country"])
            for p in self.players
        )
        if signature == self._table_sig:
            self._refresh_points()
            return
        self._table_sig = signature

        previous = self.selected_name
        scroll = self.table.verticalScrollBar().value()
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(self.players))

        for row, player in enumerate(self.players):
            name = player["name"]
            label = name
            if not player["is_player"]:
                label = "👁 " + name
            elif player["afk"]:
                label = "💤 " + name

            name_item = QTableWidgetItem(label)
            name_item.setData(Qt.ItemDataRole.UserRole, name)
            name_item.setToolTip(
                f"{name}" + (f" [{player['clan']}]" if player["clan"] else "")
                + ("\nнаблюдатель" if not player["is_player"] else "")
                + ("\nAFK" if player["afk"] else "")
            )
            if not player["is_player"]:
                font = QFont()
                font.setItalic(True)
                name_item.setFont(font)
                name_item.setForeground(QBrush(SPECTATOR))
            elif player["afk"]:
                name_item.setForeground(QBrush(AFK))
            self.table.setItem(row, 0, name_item)

            clan_item = QTableWidgetItem(player["clan"])
            clan_item.setForeground(QBrush(MUTED))
            self.table.setItem(row, 1, clan_item)

            points_item = QTableWidgetItem("")
            points_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 2, points_item)

            score_item = QTableWidgetItem("—" if player["score"] is None or player["score"] < 0 else str(player["score"]))
            score_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            score_item.setForeground(QBrush(MUTED))
            self.table.setItem(row, 3, score_item)

            country = render.country_code(player["country"]) or "—"
            country_item = QTableWidgetItem(country)
            country_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            country_item.setForeground(QBrush(MUTED))
            self.table.setItem(row, 4, country_item)

            team = player["team"]
            team_item = QTableWidgetItem("—" if team is None or team < 0 else str(team))
            team_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            team_item.setForeground(QBrush(MUTED))
            self.table.setItem(row, 5, team_item)

        self.table.setUpdatesEnabled(True)
        self._refresh_points()

        if previous:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item and item.data(Qt.ItemDataRole.UserRole) == previous:
                    self.table.selectRow(row)
                    break
        self.table.verticalScrollBar().setValue(scroll)

    def _on_selection(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        item = self.table.item(items[0].row(), 0)
        if item is None:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        if name:
            self.selected_name = name
            self._show_details(name)

    def _refresh_points(self) -> None:
        for row in range(self.table.rowCount()):
            name_item = self.table.item(row, 0)
            points_item = self.table.item(row, 2)
            if not name_item or not points_item:
                continue
            name = name_item.data(Qt.ItemDataRole.UserRole)
            entry = self._profiles.get(name)
            if not entry or entry[1] is None:
                points_item.setText("…" if entry is None else "—")
                continue
            points = entry[1].get("points")
            points_item.setText(render.fmt_int(points) if points is not None else "—")

    # ---------- Профили (очки в списке) ----------

    def _ensure_profiles(self) -> None:
        now = time.time()
        started = 0
        for player in self.players:
            if not player["is_player"] or not player["name"]:
                continue
            name = player["name"]
            entry = self._profiles.get(name)
            if entry and now - entry[0] < self.PROFILE_TTL_MEM:
                continue
            if name in self._profile_inflight:
                continue
            cached = self.cache.get("profile:" + name, self.PROFILE_TTL_DISK)
            if isinstance(cached, dict) and "data" in cached:
                self._profiles[name] = (now, cached["data"])
                continue
            if started >= 25:
                break
            started += 1
            self._profile_inflight.add(name)
            call = Call(_load_profile, name)
            call.signals.done.connect(self._on_profile_done)
            call.signals.failed.connect(self._on_profile_failed)
            self.pool.start(call)

    def _on_profile_done(self, payload) -> None:
        if not isinstance(payload, dict):
            return
        name = payload.get("name") or ""
        profile = payload.get("profile")
        self._profile_inflight.discard(name)
        if payload.get("error"):
            self._profiles.setdefault(name, (time.time(), None))
        else:
            self._profiles[name] = (time.time(), profile)
            self.cache.set("profile:" + name, {"data": profile})
        self._refresh_points()

    def _on_profile_failed(self, message: str) -> None:
        self._profile_inflight.clear()

    # ---------- Детали игрока ----------

    def _show_details(self, name: str) -> None:
        now = time.time()
        entry = self._details.get(name)
        if entry and now - entry[0] < self.DETAILS_TTL_MEM:
            self.detail.setHtml(render.card(entry[1]))
            return
        if entry:
            self.detail.setHtml(render.card(entry[1]))
        else:
            disk = self.cache.get("details:" + name, self.DETAILS_TTL_DISK)
            if disk:
                self._details[name] = (now, disk)
                self.detail.setHtml(render.card(disk))
            else:
                self.detail.setHtml(render.loading_card(name))
        if name in self._details_inflight:
            return
        self._details_inflight.add(name)
        call = Call(_load_details, name)
        call.signals.done.connect(self._on_details_done)
        call.signals.failed.connect(self._on_details_failed)
        self.pool.start(call)

    def _on_details_done(self, payload) -> None:
        if not isinstance(payload, dict):
            return
        name = payload.get("name") or ""
        details = payload.get("details")
        self._details_inflight.discard(name)
        if details is None:
            if name == self.selected_name:
                self.detail.setHtml(
                    render.loading_card(name)
                    + f'<p><font color="{theme.MUTED}">Не удалось загрузить: '
                    f'{render.esc(payload.get("error") or "нет данных")}</font></p>'
                )
            return
        self._details[name] = (time.time(), details)
        self.cache.set("details:" + name, details)
        if name == self.selected_name:
            self.detail.setHtml(render.card(details))

    def _on_details_failed(self, message: str) -> None:
        self._details_inflight.clear()
        self.detail.setHtml(
            render.loading_card(self.selected_name or "")
            + f'<p><font color="{theme.MUTED}">Не удалось загрузить: {render.esc(message)}</font></p>'
        )

    # ---------- Окно ----------

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self._update_timer()
        self.poll_master()

    def hideEvent(self, event):  # noqa: N802
        super().hideEvent(event)
        self._update_timer()

    def _update_timer(self) -> None:
        interval = (
            self.cfg.get("poll_interval_sec", 4)
            if self.isVisible()
            else self.cfg.get("hidden_poll_interval_sec", 20)
        )
        try:
            interval = max(2, int(interval))
        except (TypeError, ValueError):
            interval = 4
        if hasattr(self, "timer"):
            self.timer.start(interval * 1000)

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def closeEvent(self, event):  # noqa: N802
        self._save_geometry()
        if self._hotkey:
            self._hotkey.stop()
        if getattr(self, "tray", None):
            self.tray.hide()
        self.cache.close()
        super().closeEvent(event)
