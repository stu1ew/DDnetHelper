from __future__ import annotations

import html
from datetime import datetime, timezone

from .theme import ACCENT, MUTED

COUNTRIES = {
    4: "AFG", 8: "ALB", 12: "ALG", 20: "AND", 24: "ANG", 32: "ARG", 36: "AUS",
    40: "AUT", 48: "BHR", 50: "BAN", 51: "ARM", 56: "BEL", 64: "BHU", 68: "BOL",
    70: "BIH", 76: "BRA", 100: "BUL", 112: "BLR", 124: "CAN", 140: "CAF",
    144: "SRI", 152: "CHI", 156: "CHN", 158: "TPE", 170: "COL", 178: "CGO",
    188: "CRC", 191: "CRO", 192: "CUB", 196: "CYP", 203: "CZE", 208: "DEN",
    214: "DOM", 218: "ECU", 233: "EST", 246: "FIN", 250: "FRA", 268: "GEO",
    276: "GER", 288: "GHA", 300: "GRE", 320: "GUA", 348: "HUN", 352: "ISL",
    356: "IND", 360: "INA", 364: "IRI", 368: "IRQ", 372: "IRL", 376: "ISR",
    380: "ITA", 392: "JPN", 398: "KAZ", 400: "JOR", 404: "KEN", 410: "KOR",
    414: "KUW", 417: "KGZ", 422: "LIB", 428: "LAT", 440: "LTU", 442: "LUX",
    458: "MAS", 470: "MLT", 484: "MEX", 496: "MGL", 498: "MDA", 499: "MNE",
    504: "MAR", 524: "NEP", 528: "NED", 554: "NZL", 566: "NGR", 578: "NOR",
    586: "PAK", 604: "PER", 608: "PHI", 616: "POL", 620: "POR", 630: "PUR",
    634: "QAT", 642: "ROU", 643: "RUS", 682: "KSA", 688: "SRB", 702: "SGP",
    703: "SVK", 705: "SLO", 710: "RSA", 716: "ZIM", 724: "ESP", 752: "SWE",
    756: "SUI", 760: "SYR", 762: "TJK", 764: "THA", 780: "TRI", 784: "UAE",
    788: "TUN", 792: "TUR", 795: "TKM", 800: "UGA", 804: "UKR", 818: "EGY",
    826: "GBR", 840: "USA", 854: "BFA", 858: "URU", 860: "UZB", 862: "VEN",
    887: "YEM", 894: "ZAM", 704: "VIE", 983: "KOS",
}


def esc(value) -> str:
    return html.escape(str(value)) if value is not None and value != "" else ""


def fmt_int(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(round(value)):,}".replace(",", "\u202f")
    except (TypeError, ValueError):
        return "—"


def fmt_hours(value) -> str:
    if value is None:
        return "—"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "—"
    if value >= 100:
        return f"{value:,.0f} ч".replace(",", "\u202f")
    if value >= 10:
        return f"{value:.0f} ч"
    return f"{value:.1f} ч"


def fmt_duration(seconds) -> str:
    if seconds is None:
        return "—"
    try:
        seconds = float(seconds)
    except (TypeError, ValueError):
        return "—"
    total = int(round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, sec = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{sec:02d}"
    return f"{minutes}:{sec:02d}"


def fmt_date(value) -> str:
    if not value:
        return ""
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%d.%m.%Y")
        except (OverflowError, OSError, ValueError):
            return ""
    text = str(value)
    if len(text) >= 10 and text[4] == "-":
        try:
            return datetime.strptime(text[:10], "%Y-%m-%d").strftime("%d.%m.%Y")
        except ValueError:
            return text[:10]
    return text


def country_code(number) -> str:
    if number is None:
        return ""
    try:
        return COUNTRIES.get(int(number), "")
    except (TypeError, ValueError):
        return ""


def _row(label: str, value: str, value_color: str | None = None) -> str:
    color = f' color="{value_color}"' if value_color else ""
    return (
        f'<tr><td><font color="{MUTED}">{esc(label)}</font></td>'
        f'<td align="right"><b><font{color}>{value}</font></b></td></tr>'
    )


def _section(title: str) -> str:
    return f'<p style="margin-top:10px; margin-bottom:2px;"><b>{esc(title)}</b></p>'


def loading_card(name: str) -> str:
    return (
        f'<p><b>{esc(name)}</b></p>'
        f'<p><font color="{MUTED}">Загружаю статистику…</font></p>'
    )


def empty_card() -> str:
    return (
        f'<p><font color="{MUTED}">Выбери игрока в списке — покажу часы, очки, '
        f'пройденные карты и историю ника.</font></p>'
    )


def card(data: dict) -> str:
    name = data.get("name") or "—"
    clan = data.get("clan") or ""
    parts: list[str] = []

    clan_html = f' <font color="{MUTED}">[{esc(clan)}]</font>' if clan else ""
    parts.append(
        f'<div><span style="font-size:15pt; color:#ffffff;"><b>{esc(name)}</b></span>'
        f'{clan_html}</div>'
    )

    country = country_code(data.get("country"))
    if not country:
        for finish in data.get("last_finishes") or []:
            if finish.get("country"):
                country = finish["country"]
                break
    subtitle = []
    if country:
        subtitle.append(esc(country))
    if data.get("points") is not None:
        subtitle.append(f"очки {fmt_int(data['points'])}")
    if data.get("points_rank"):
        subtitle.append(f"ранг {fmt_int(data['points_rank'])}")
    if subtitle:
        parts.append(f'<div><font color="{MUTED}">{" · ".join(subtitle)}</font></div>')

    stats = []
    stats.append(_row("Часы всего", fmt_hours(data.get("hours_total"))))
    stats.append(_row("Часы за год", fmt_hours(data.get("hours_year"))))
    stats.append(_row("Часы за 30 дней", fmt_hours(data.get("hours_30d"))))
    if data.get("maps_total"):
        percent = 100.0 * (data.get("maps_finished") or 0) / data["maps_total"]
        stats.append(
            _row(
                "Карты",
                f"{fmt_int(data.get('maps_finished'))} / {fmt_int(data.get('maps_total'))}"
                f" ({percent:.0f}%)",
            )
        )
    if data.get("first_finish"):
        ff = data["first_finish"]
        stats.append(
            _row(
                "Первый финиш",
                f"{fmt_date(ff.get('timestamp'))} · {esc(ff.get('map'))}",
            )
        )
    if data.get("favorite_server"):
        stats.append(_row("Любимый сервер", esc(data["favorite_server"])))
    parts.append('<table width="100%" cellspacing="0" cellpadding="3">' + "".join(stats) + "</table>")

    types = data.get("types") or []
    if types:
        rows = []
        for item in types[:9]:
            rows.append(
                f'<tr><td>{esc(item["name"])}</td>'
                f'<td align="right"><font color="{MUTED}">'
                f'{fmt_int(item["finished"])} / {fmt_int(item["total"])}</font></td></tr>'
            )
        parts.append(_section("Карты по типам"))
        parts.append('<table width="100%" cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>")

    finishes = data.get("last_finishes") or []
    if finishes:
        rows = []
        for item in finishes[:8]:
            rows.append(
                f'<tr><td><font color="{MUTED}">{fmt_date(item.get("timestamp"))}</font></td>'
                f"<td>{esc(item.get('map'))}</td>"
                f'<td align="right"><font color="{MUTED}">{esc(item.get("type"))}</font></td>'
                f'<td align="right">{fmt_duration(item.get("time"))}</td></tr>'
            )
        parts.append(_section("Последние финиши"))
        parts.append('<table width="100%" cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>")

    history = data.get("name_history") or []
    if history:
        rows = []
        for item in history[:12]:
            current = item["name"].casefold() == name.casefold() and item["clan"] == clan
            style = f' color="{ACCENT}"' if current else ""
            clan_part = f' <font color="{MUTED}">[{esc(item["clan"])}]</font>' if item["clan"] else ""
            seen = fmt_date(item.get("last_seen"))
            hours = fmt_hours(item["seconds"] / 3600.0) if item.get("seconds") else ""
            rows.append(
                f'<tr><td><font{style}>{esc(item["name"])}</font>{clan_part}</td>'
                f'<td align="right"><font color="{MUTED}">{seen}</font></td>'
                f'<td align="right"><font color="{MUTED}">{hours}</font></td></tr>'
            )
        parts.append(_section("Ник и клан (DDStats)"))
        parts.append('<table width="100%" cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>")

    maps = data.get("most_played_maps") or []
    if maps:
        rows = []
        for item in maps:
            rows.append(
                f'<tr><td>{esc(item["name"])}</td>'
                f'<td align="right"><font color="{MUTED}">{fmt_hours(item["hours"])}</font></td></tr>'
            )
        parts.append(_section("Больше всего времени на картах"))
        parts.append('<table width="100%" cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>")

    months = data.get("playtime_months") or []
    if months:
        rows = []
        for item in months:
            rows.append(
                f'<tr><td>{esc(item["label"])}</td>'
                f'<td align="right"><font color="{MUTED}">{fmt_hours(item["hours"])}</font></td></tr>'
            )
        parts.append(_section("Часы по месяцам"))
        parts.append('<table width="100%" cellspacing="0" cellpadding="2">' + "".join(rows) + "</table>")

    if not data.get("has_official"):
        parts.append(
            f'<p><font color="{MUTED}">Официальной статистики DDNet нет — '
            f'нет финишей на рейтинговых серверах.</font></p>'
        )
    if not data.get("has_ddstats") and not data.get("has_official"):
        parts.append(
            f'<p><font color="{MUTED}">DDStats тоже не знает этот ник.</font></p>'
        )

    links = []
    if data.get("profile_url"):
        links.append(f'<a href="{data["profile_url"]}">ddnet.org</a>')
    if data.get("ddstats_url"):
        links.append(f'<a href="{data["ddstats_url"]}">ddstats.tw</a>')
    if links:
        parts.append(
            f'<p><font color="{MUTED}">Профиль: {" · ".join(links)}</font></p>'
        )

    return '<div style="font-size:10pt;">' + "".join(parts) + "</div>"
