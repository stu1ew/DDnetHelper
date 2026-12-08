from __future__ import annotations

ACCENT = "#5aa9ff"
TEXT = "#e7edf7"
MUTED = "#8d99ad"

QSS = """
* {
    font-family: "Segoe UI", "Inter", "Arial";
    font-size: 12px;
    color: #e7edf7;
}
#panel {
    background-color: rgba(15, 18, 25, 243);
    border: 1px solid rgba(255, 255, 255, 26);
    border-radius: 14px;
}
#header, #footer {
    background: transparent;
}
#title {
    font-size: 13px;
    font-weight: 600;
    color: #ffffff;
}
#serverLabel {
    color: #9fb0c9;
    font-size: 12px;
}
#dot {
    color: #4a5568;
    font-size: 16px;
}
#dot[active="true"] {
    color: #5ce08a;
}
QPushButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 2px 7px;
    color: #9fb0c9;
    font-size: 13px;
}
QPushButton:hover {
    background: rgba(255, 255, 255, 20);
    color: #ffffff;
}
QPushButton:pressed {
    background: rgba(255, 255, 255, 32);
}
QPushButton:checked {
    background: rgba(90, 169, 255, 70);
    color: #ffffff;
}
QTableWidget {
    background: transparent;
    border: none;
    gridline-color: transparent;
    selection-background-color: rgba(90, 169, 255, 55);
    selection-color: #ffffff;
    outline: 0;
}
QTableWidget::item {
    padding: 2px 6px;
    border-bottom: 1px solid rgba(255, 255, 255, 12);
}
QHeaderView {
    background: transparent;
    border: none;
}
QHeaderView::section {
    background-color: rgba(255, 255, 255, 8);
    color: #8d99ad;
    border: none;
    padding: 5px 6px;
    font-size: 11px;
    font-weight: 600;
}
QTableCornerButton::section {
    background: transparent;
    border: none;
}
QTextBrowser {
    background: transparent;
    border: none;
    padding: 2px 4px;
}
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 40);
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QSplitter::handle {
    background: rgba(255, 255, 255, 18);
    width: 1px;
}
#status {
    color: #7c8798;
    font-size: 11px;
}
#hint {
    color: #7c8798;
}
QToolTip {
    background-color: #141a24;
    color: #e7edf7;
    border: 1px solid rgba(255, 255, 255, 30);
    padding: 4px 6px;
}
"""
