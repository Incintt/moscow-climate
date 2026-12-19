#!/usr/bin/env python3
"""Общие функции сборки HTML-отчётов по шаблону skill html-report."""

from __future__ import annotations

import html
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / ".opencode" / "skills" / "html-report" / "template.html"

EXTRA_CSS = """
  .subtitle { color: var(--muted); font-size: 13px; margin: -8px 0 12px; }
  .chart svg { width: 100%; height: auto; display: block; }
  .legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--muted); margin: 4px 0 10px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { width: 18px; height: 4px; border-radius: 2px; display: inline-block; }
  .table-scroll { overflow-x: auto; }
  .note { color: var(--muted); font-size: 13px; margin: 8px 0 0; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; background: #f1f4f9; padding: 1px 5px; border-radius: 4px; overflow-wrap: anywhere; }
  .scheme svg { width: 100%; height: auto; display: block; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 700; background: #eef1f6; color: var(--muted); }
  .badge.ok { background: var(--accent-soft); color: #0b6f62; }
"""


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def ru_num(value: float, digits: int = 2, signed: bool = False) -> str:
    text = f"{abs(value):.{digits}f}".replace(".", ",")
    if value < 0:
        return "−" + text
    if signed:
        return "+" + text
    return text


def css_from_template() -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    match = re.search(r"<style>(.*?)</style>", text, flags=re.S)
    if not match:
        raise ValueError(f"В шаблоне {TEMPLATE} не найден <style>")
    return match.group(1)


def render_page(title: str, body: str) -> str:
    css = css_from_template()
    return (
        "<!doctype html>\n"
        '<html lang="ru">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n"
        f"<style>{css}{EXTRA_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        '<div class="page">\n'
        f"{body}\n"
        "</div>\n"
        "</body>\n"
        "</html>\n"
    )


def hero(brand: str, title: str, period: str, summary: str) -> str:
    return (
        '  <header class="hero">\n'
        f'    <div class="brand">{esc(brand)}</div>\n'
        f"    <h1>{esc(title)}</h1>\n"
        f'    <p class="period">{esc(period)}</p>\n'
        f'    <p class="summary">{esc(summary)}</p>\n'
        "  </header>"
    )


def kpis(items: list[tuple[str, str, str, str]]) -> str:
    cards = []
    for label, value, note, tone in items:
        cards.append(
            '    <div class="kpi">\n'
            f'      <span class="kpi-label">{esc(label)}</span>\n'
            f'      <b class="kpi-value">{esc(value)}</b>\n'
            f'      <i class="kpi-note {esc(tone)}">{esc(note)}</i>\n'
            "    </div>"
        )
    return '  <section class="kpis" aria-label="Ключевые показатели">\n' + "\n".join(cards) + "\n  </section>"


def table(headers: list[str], rows: list[list], numeric: set[int] | None = None, footer: list | None = None) -> str:
    numeric = numeric or set()
    head = "".join(f'<th class="num">{esc(h)}</th>' if i in numeric else f"<th>{esc(h)}</th>" for i, h in enumerate(headers))
    body_rows = []
    for row in rows:
        cells = "".join(
            f'<td class="num">{esc(cell)}</td>' if i in numeric else f"<td>{esc(cell)}</td>"
            for i, cell in enumerate(row)
        )
        body_rows.append(f"        <tr>{cells}</tr>")
    foot = ""
    if footer:
        cells = "".join(
            f'<td class="num">{esc(cell)}</td>' if i in numeric else f"<td>{esc(cell)}</td>"
            for i, cell in enumerate(footer)
        )
        foot = f"\n      <tfoot>\n        <tr>{cells}</tr>\n      </tfoot>"
    return (
        '<div class="table-scroll">\n    <table>\n'
        f"      <thead>\n        <tr>{head}</tr>\n      </thead>\n"
        "      <tbody>\n" + "\n".join(body_rows) + "\n      </tbody>" + foot + "\n    </table>\n  </div>"
    )


def ols_trend(xs: list[float], ys: list[float]) -> tuple[float, float]:
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    return slope, intercept


def line_chart_svg(
    labels: list[str],
    xs: list[float],
    series: list[dict],
    y_digits: int = 1,
    width: int = 860,
    height: int = 300,
    y_suffix: str = "",
) -> str:
    """Простую линейную диаграмму с осями и опциональными пунктирными трендами рисуем инлайн-SVG."""
    left, right, top, bottom = 56, 20, 28, 42
    plot_w = width - left - right
    plot_h = height - top - bottom
    all_values: list[float] = []
    for item in series:
        all_values.extend(v for v in item["values"] if v is not None)
    ymin, ymax = min(all_values), max(all_values)
    span = ymax - ymin or 1.0
    ymin -= span * 0.1
    ymax += span * 0.1

    def px(i: int) -> float:
        return left + (plot_w * i / (len(labels) - 1) if len(labels) > 1 else plot_w / 2)

    def py(value: float) -> float:
        return top + plot_h - (value - ymin) / (ymax - ymin) * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Линейный график" xmlns="http://www.w3.org/2000/svg">'
    ]
    # сетка и подписи Y
    ticks = 5
    for k in range(ticks):
        val = ymin + (ymax - ymin) * k / (ticks - 1)
        y = py(val)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#e6ebf2" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5d6b82">{esc(ru_num(val, y_digits))}{esc(y_suffix)}</text>'
        )
    # подписи X
    step = max(1, math.ceil(len(labels) / 6))
    idxs = list(range(0, len(labels), step))
    if len(labels) - 1 not in idxs:
        idxs.append(len(labels) - 1)
    for i in idxs:
        x = px(i)
        parts.append(
            f'<text x="{x:.1f}" y="{height - 14}" text-anchor="middle" font-size="11" fill="#5d6b82">{esc(labels[i])}</text>'
        )
    # ряды и тренды
    for item in series:
        color = item.get("color", "#0f9d8a")
        vals = item["values"]
        points = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(vals) if v is not None)
        if item.get("trend"):
            slope, intercept = ols_trend(xs, vals)
            x1, x2 = xs[0], xs[-1]
            y1, y2 = intercept + slope * x1, intercept + slope * x2
            parts.append(
                f'<line x1="{px(0):.1f}" y1="{py(y1):.1f}" x2="{px(len(vals) - 1):.1f}" y2="{py(y2):.1f}" '
                f'stroke="{color}" stroke-width="2" stroke-dasharray="6 4" opacity="0.65"/>'
            )
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for i, v in enumerate(vals):
            if v is not None:
                parts.append(f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="2.6" fill="{color}"/>')
    parts.append("</svg>")
    legend_items = []
    for item in series:
        legend_items.append(
            f'<span><i style="background:{item.get("color", "#0f9d8a")}"></i>{esc(item["name"])}</span>'
        )
    if any(item.get("trend") for item in series):
        legend_items.append("<span><i style=\"background:repeating-linear-gradient(90deg,#5d6b82 0 4px,transparent 4px 7px)\"></i>пунктир — линейный тренд (МНК)</span>")
    legend = '<div class="legend">' + "".join(legend_items) + "</div>"
    return legend + "".join(parts)


def chart_card(title: str, subtitle: str, svg: str, note: str = "") -> str:
    note_html = f'<p class="note">{esc(note)}</p>' if note else ""
    return (
        '  <section class="card">\n'
        f"    <h2>{esc(title)}</h2>\n"
        f'    <p class="subtitle">{esc(subtitle)}</p>\n'
        f'    <div class="chart">{svg}</div>\n'
        f"{note_html}\n"
        "  </section>"
    )


def method_card(source: str, script: str, period: str, bullets: list[str]) -> str:
    items = "".join(
        f'<div class="method-item"><span>{esc(label)}</span><b>{esc(value)}</b></div>'
        for label, value in (("Источник", source), ("Скрипт", script), ("Период", period))
    )
    lis = "".join(f"        <li>{esc(b)}</li>\n" for b in bullets)
    return (
        '  <section class="card">\n'
        "    <h2>Как считали</h2>\n"
        f'    <div class="method-grid">{items}</div>\n'
        '    <ul class="clean" style="margin-top: 14px;">\n'
        f"{lis}"
        "    </ul>\n"
        "  </section>"
    )


def two_col_cards(limitations: list[str], actions: list[str]) -> str:
    lim = "".join(f"        <li>{esc(s)}</li>\n" for s in limitations)
    act = "".join(f"        <li>{esc(s)}</li>\n" for s in actions)
    return (
        '  <section class="two-col">\n'
        '    <div class="card">\n'
        "      <h2>Ограничения</h2>\n"
        '      <ul class="clean">\n' + lim + "      </ul>\n"
        "    </div>\n"
        '    <div class="card">\n'
        "      <h2>Что делать дальше</h2>\n"
        '      <ul class="clean">\n' + act + "      </ul>\n"
        "    </div>\n"
        "  </section>"
    )


def footer(date_text: str, project_note: str) -> str:
    return f'  <footer>Подготовлено {esc(date_text)} · {esc(project_note)} · отчёт открывается офлайн, без внешних ресурсов</footer>'
