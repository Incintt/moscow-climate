#!/usr/bin/env python3
"""Собирает reports/report.html из data/processed/ и шаблона skill html-report."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from report_common import (
    ROOT,
    chart_card,
    esc,
    footer,
    hero,
    kpis,
    line_chart_svg,
    method_card,
    ru_num,
    render_page,
    table,
    two_col_cards,
)

PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "report.html"


def read_csv(name: str) -> list[dict]:
    with (PROCESSED / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> None:
    meta = json.loads((PROCESSED / "meta.json").read_text(encoding="utf-8"))
    trends = json.loads((PROCESSED / "trends.json").read_text(encoding="utf-8"))
    annual = read_csv("annual_temperature.csv")
    winters = read_csv("winters.csv")
    heating = read_csv("heating_seasons.csv")
    summer = read_csv("summer_heat.csv")

    by_metric = {t["metric"]: t for t in trends}
    annual_t = by_metric["Среднегодовая температура"]
    winter_t = by_metric["Средняя температура зимы (дек–фев)"]
    thaw_t = by_metric["Зимние дни с оттепелью (Tmean > 0 °C)"]
    frost_t = by_metric["Зимние дни с сильным морозом (Tmin ≤ −20 °C)"]
    heat_t = by_metric["Отопительный сезон (Tmean < 8 °C)"]
    hot25_t = by_metric["Жаркие дни (Tmax ≥ 25 °C)"]
    hot30_t = by_metric["Жаркие дни (Tmax ≥ 30 °C)"]

    annual_max = max(annual, key=lambda r: float(r["mean_temperature_c"]))
    annual_min = min(annual, key=lambda r: float(r["mean_temperature_c"]))
    winter_max = max(winters, key=lambda r: float(r["mean_temperature_c"]))
    winter_min = min(winters, key=lambda r: float(r["mean_temperature_c"]))
    heat_max = max(heating, key=lambda r: int(r["heating_days_tmean_lt_8"]))
    heat_min = min(heating, key=lambda r: int(r["heating_days_tmean_lt_8"]))

    summary = (
        f"Среднегодовая температура в Москве растёт: тренд {ru_num(annual_t['slope_per_decade'], 2, True)} °C за 10 лет "
        f"(R² {ru_num(annual_t['r2'], 2)}), максимум ряда — {annual_max['year']} год ({ru_num(float(annual_max['mean_temperature_c']), 2)} °C). "
        f"Отопительный сезон сокращается на {ru_num(abs(heat_t['slope_per_decade']), 2)} дня за 10 лет, "
        f"а число зимних дней с сильным морозом уменьшается на {ru_num(abs(frost_t['slope_per_decade']), 2)} дня; "
        f"у большинства сезонных метрик низкий R², поэтому это описательные тренды, а не прогноз."
    )

    period = (
        f"{meta['start']} — {meta['end']} · ERA5 · {meta['days']} дней · "
        f"зимы {meta['winters']} · отопительные сезоны {meta['heating_seasons']} · выгрузка {meta['fetched_date']}"
    )

    def tone(value: float) -> str:
        return "up" if value > 0 else "down" if value < 0 else "flat"

    kpi_html = kpis(
        [
            (
                "Среднегодовая температура",
                f"{ru_num(annual_t['slope_per_decade'], 2, True)} °C",
                f"за 10 лет · R² {ru_num(annual_t['r2'], 2)}",
                tone(annual_t["slope_per_decade"]),
            ),
            (
                "Средняя температура зимы",
                f"{ru_num(winter_t['slope_per_decade'], 2, True)} °C",
                f"за 10 лет · среднее {ru_num(winter_t['mean'], 2)} °C",
                tone(winter_t["slope_per_decade"]),
            ),
            (
                "Отопительный сезон",
                f"{ru_num(heat_t['slope_per_decade'], 2, True)} дн.",
                f"за 10 лет · среднее {ru_num(heat_t['mean'], 0)} дн.",
                tone(heat_t["slope_per_decade"]),
            ),
            (
                "Дни с Tmax ≥ +25 °C",
                f"{ru_num(hot25_t['slope_per_decade'], 2, True)} дн.",
                f"за 10 лет · R² {ru_num(hot25_t['r2'], 2)}",
                tone(hot25_t["slope_per_decade"]),
            ),
        ]
    )

    # График 1: среднегодовая температура
    years = [int(r["year"]) for r in annual]
    annual_svg = line_chart_svg(
        [str(y) for y in years],
        [float(y) for y in years],
        [{"name": "Среднегодовая температура", "values": [float(r["mean_temperature_c"]) for r in annual], "color": "#0f9d8a", "trend": True}],
        y_digits=1,
        y_suffix=" °C",
    )
    chart1 = chart_card(
        "Среднегодовая температура, 1996–2025",
        "Точки — среднее temperature_2m_mean за календарный год; пунктир — линейный тренд (МНК).",
        annual_svg,
        note=(
            f"Минимум ряда — {annual_min['year']} год ({ru_num(float(annual_min['mean_temperature_c']), 2)} °C), "
            f"максимум — {annual_max['year']} год ({ru_num(float(annual_max['mean_temperature_c']), 2)} °C). "
            f"Среднее за 30 лет — {ru_num(annual_t['mean'], 2)} °C."
        ),
    )

    # График 2: зимы
    winter_labels = [r["season"] for r in winters]
    winter_xs = [float(r["season"].split("/")[0]) for r in winters]
    winter_svg = line_chart_svg(
        winter_labels,
        winter_xs,
        [{"name": "Средняя температура зимы", "values": [float(r["mean_temperature_c"]) for r in winters], "color": "#12355b", "trend": True}],
        y_digits=1,
        y_suffix=" °C",
    )
    chart2 = chart_card(
        "Средняя температура зимы (декабрь–февраль)",
        "29 полных зим 1996/97–2024/25; пунктир — линейный тренд.",
        winter_svg,
        note=(
            f"Самая тёплая зима — {winter_max['season']} ({ru_num(float(winter_max['mean_temperature_c']), 2)} °C), "
            f"самая холодная — {winter_min['season']} ({ru_num(float(winter_min['mean_temperature_c']), 2)} °C). "
            f"Дни с оттепелью: тренд {ru_num(thaw_t['slope_per_decade'], 2, True)} дн./10 лет (R² {ru_num(thaw_t['r2'], 2)}); "
            f"дни с Tmin ≤ −20 °C: {ru_num(frost_t['slope_per_decade'], 2, True)} дн./10 лет (R² {ru_num(frost_t['r2'], 2)})."
        ),
    )

    # График 3: отопительный сезон
    heat_labels = [r["season"] for r in heating]
    heat_xs = [float(r["season"].split("/")[0]) for r in heating]
    heat_svg = line_chart_svg(
        heat_labels,
        heat_xs,
        [{"name": "Дней с Tmean < 8 °C", "values": [int(r["heating_days_tmean_lt_8"]) for r in heating], "color": "#0f9d8a", "trend": True}],
        y_digits=0,
        y_suffix=" дн.",
    )
    chart3 = chart_card(
        "Отопительный сезон: число дней с Tmean < 8 °C",
        "Сезоны июль–июнь 1996/97–2024/25; пунктир — линейный тренд.",
        heat_svg,
        note=(
            f"Самый длинный сезон — {heat_max['season']} ({heat_max['heating_days_tmean_lt_8']} дн.), "
            f"самый короткий — {heat_min['season']} ({heat_min['heating_days_tmean_lt_8']} дн.). "
            f"Тренд {ru_num(heat_t['slope_per_decade'], 2, True)} дн./10 лет, R² {ru_num(heat_t['r2'], 2)}."
        ),
    )

    # График 4: летняя жара
    summer_years = [int(r["year"]) for r in summer]
    heat_svg2 = line_chart_svg(
        [str(y) for y in summer_years],
        [float(y) for y in summer_years],
        [
            {"name": "Tmax ≥ 25 °C", "values": [int(r["days_tmax_ge_25"]) for r in summer], "color": "#0f9d8a", "trend": True},
            {"name": "Tmax ≥ 30 °C", "values": [int(r["days_tmax_ge_30"]) for r in summer], "color": "#12355b", "trend": True},
        ],
        y_digits=0,
        y_suffix=" дн.",
    )
    chart4 = chart_card(
        "Жаркие дни: Tmax ≥ 25 °C и ≥ 30 °C",
        "Число дней по календарным годам 1996–2025; пунктир — линейные тренды.",
        heat_svg2,
        note=(
            f"Тренды: ≥25 °C — {ru_num(hot25_t['slope_per_decade'], 2, True)} дн./10 лет (R² {ru_num(hot25_t['r2'], 2)}), "
            f"≥30 °C — {ru_num(hot30_t['slope_per_decade'], 2, True)} дн./10 лет (R² {ru_num(hot30_t['r2'], 2)}). "
            f"Среднее за 30 лет: {ru_num(hot25_t['mean'], 1)} и {ru_num(hot30_t['mean'], 1)} дня соответственно."
        ),
    )

    # Таблица трендов
    trend_rows = [
        [
            t["metric"],
            t["period"],
            f"{ru_num(t['slope_per_decade'], 2, True)} {t['unit']}",
            ru_num(t["r2"], 3),
            ru_num(t["mean"], 2),
            str(t["n"]),
        ]
        for t in trends
    ]
    trends_table = table(
        ["Метрика", "Период", "Наклон", "R²", "Среднее", "Точек"],
        trend_rows,
        numeric={2, 3, 4, 5},
    )
    trends_card = (
        '  <section class="card">\n'
        "    <h2>Сводка трендов</h2>\n"
        '    <p class="subtitle">Линейная аппроксимация по годовым значениям; наклон умножен на 10 (на десятилетие).</p>\n'
        f"    {trends_table}\n"
        "  </section>"
    )

    # Таблица зим
    winter_table_rows = [
        [
            r["season"],
            ru_num(float(r["mean_temperature_c"]), 2),
            r["thaw_days_tmean_gt_0"],
            r["severe_frost_days_tmin_le_minus20"],
            r["days"],
        ]
        for r in winters
    ]
    winters_table = table(
        ["Зима", "Средняя температура, °C", "Дни с оттепелью (Tmean > 0 °C)", "Дни с Tmin ≤ −20 °C", "Всего дней"],
        winter_table_rows,
        numeric={1, 2, 3, 4},
    )
    winters_card = (
        '  <section class="card">\n'
        "    <h2>Зимы по годам <small>декабрь–февраль</small></h2>\n"
        f"    {winters_table}\n"
        "  </section>"
    )

    # Таблица летней жары
    summer_table_rows = [[r["year"], r["days_tmax_ge_25"], r["days_tmax_ge_30"]] for r in summer]
    summer_table = table(
        ["Год", "Дней с Tmax ≥ 25 °C", "Дней с Tmax ≥ 30 °C"],
        summer_table_rows,
        numeric={0, 1, 2},
    )
    summer_card = (
        '  <section class="card">\n'
        "    <h2>Летняя жара по годам</h2>\n"
        f"    {summer_table}\n"
        "  </section>"
    )

    method = method_card(
        source=f"Open-Meteo Historical Weather API · ERA5 · 55.7558, 37.6173 · ответ API: {meta['returned_latitude']}, {meta['returned_longitude']}, {meta['elevation']} м",
        script="scripts/fetch.py → scripts/analyze.py → scripts/build_report.py (запуск: python3 scripts/build.py)",
        period=f"{meta['start']} — {meta['end']} · {meta['days']} дней · выгрузка {meta['fetched_date']}",
        bullets=[
            f"Сырьё: data/raw/{meta['raw_file']} — {meta['days']} дневных значений без пропусков, модель {meta['model']}, часовой пояс {meta['timezone']}.",
            "Среднегодовая температура — среднее temperature_2m_mean по календарному году (30 значений, 1996–2025).",
            "Зима Y/Y+1 — декабрь года Y + январь–февраль года Y+1; 29 полных зим 1996/97–2024/25 (декабрь 2025 не входит).",
            "Отопительный сезон — число дней с temperature_2m_mean < 8 °C с июля по июнь; 29 полных сезонов 1996/97–2024/25.",
            "Жаркие дни — число дней с temperature_2m_max ≥ 25 °C и ≥ 30 °C в календарном году.",
            "Тренд — МНК-наклон по годовым значениям × 10 (на десятилетие); R² — доля объяснённой дисперсии; статистическая значимость не проверялась.",
        ],
    )

    limitations = [
        "ERA5 — реанализ на сетке 0.25° (узел 55.75, 37.5, около 25 км): это модельные данные, а не наблюдения станции Москва; городской остров тепла не отражён.",
        "30 лет — короткий период для климатических выводов; тренд зависит от границ ряда и крайних лет. R² сезонных метрик низкий (0,01–0,18), это описательные оценки без проверки статистической значимости.",
        "Линейный тренд не описывает нелинейность и резкие смены режима; отдельные экстремальные годы (например, 2010) сильно влияют на средние и тренды.",
        "Порог отопительного сезона Tmean < 8 °C условный; зима определена как декабрь–февраль, поэтому декабрь 2025 и неполная зима 2025/26 в тренд зим не входят.",
        f"Данные Open-Meteo могут пересчитываться при обновлении ERA5; в отчёте зафиксирована выгрузка от {meta['fetched_date']}.",
    ]
    actions = [
        "Сверить направление и величину трендов с данными метеостанции Москва (ВДНХ) или другим реанализом.",
        "Добавить анализ осадков и снежного покрова: precipitation_sum уже есть в сырой выгрузке.",
        "Проверить устойчивость трендов: исключить крайние годы, посчитать доверительные интервалы или бутстрап.",
    ]

    body = "\n\n".join(
        [
            hero(
                "МОСКВА · КЛИМАТ 1996–2025",
                "Климат Москвы за 30 лет",
                period,
                summary,
            ),
            kpi_html,
            chart1,
            chart2,
            chart3,
            chart4,
            trends_card,
            winters_card,
            summer_card,
            method,
            two_col_cards(limitations, actions),
            footer(meta["fetched_date"], "moscow-climate · Open-Meteo ERA5"),
        ]
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render_page("Климат Москвы за 30 лет — отчёт", body), encoding="utf-8")
    print(f"Собран отчёт: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
