#!/usr/bin/env python3
"""Считает метрики плана по сырому JSON Open-Meteo и пишет таблицы в data/processed/."""

from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

YEAR_START = 1996
YEAR_END = 2025


def latest_raw() -> Path:
    files = sorted(RAW_DIR.glob("moscow_daily_*.json"))
    if not files:
        raise FileNotFoundError("Нет data/raw/moscow_daily_*.json — сначала запустите scripts/fetch.py")
    return files[-1]


def load_daily(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    daily = payload["daily"]
    dates = daily["time"]
    rows = []
    for i, day in enumerate(dates):
        rows.append(
            {
                "date": date.fromisoformat(day),
                "tmean": float(daily["temperature_2m_mean"][i]),
                "tmin": float(daily["temperature_2m_min"][i]),
                "tmax": float(daily["temperature_2m_max"][i]),
                "precip": float(daily["precipitation_sum"][i]),
            }
        )
    rows.sort(key=lambda r: r["date"])
    return rows


def mean(values: Iterable[float]) -> float:
    values = list(values)
    if not values:
        raise ValueError("Пустой ряд для среднего")
    return sum(values) / len(values)


def ols_trend(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Возвращает (наклон на единицу x, R²)."""
    n = len(xs)
    if n < 2:
        raise ValueError("Для тренда нужно минимум 2 точки")
    mx = mean(xs)
    my = mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx
    intercept = my - slope * mx
    if syy == 0:
        r2 = 1.0 if sxy == 0 else 0.0
    else:
        r2 = (sxy**2) / (sxx * syy)
    return slope, r2, intercept


def write_csv(path: Path, headers: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def fmt(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}"


def main() -> None:
    raw_path = latest_raw()
    rows = load_daily(raw_path)
    by_year: dict[int, list[dict]] = {}
    for row in rows:
        by_year.setdefault(row["date"].year, []).append(row)

    # 1. Среднегодовая температура
    annual_rows = []
    annual_values = []
    for year in range(YEAR_START, YEAR_END + 1):
        days = by_year[year]
        avg = mean(d["tmean"] for d in days)
        annual_rows.append([year, fmt(avg, 2), len(days)])
        annual_values.append(avg)
    write_csv(
        PROCESSED_DIR / "annual_temperature.csv",
        ["year", "mean_temperature_c", "days"],
        annual_rows,
    )

    # 2. Зимы: декабрь года Y + январь-февраль Y+1, зимы 1996/97..2024/25
    winter_rows = []
    winter_temps = []
    winter_thaws = []
    winter_frosts = []
    for start_year in range(YEAR_START, YEAR_END):
        days = [
            d
            for d in rows
            if (d["date"].year == start_year and d["date"].month == 12)
            or (d["date"].year == start_year + 1 and d["date"].month in (1, 2))
        ]
        if len(days) not in (90, 91):
            raise ValueError(f"Неполная зима {start_year}/{start_year + 1}: {len(days)} дней")
        avg = mean(d["tmean"] for d in days)
        thaws = sum(1 for d in days if d["tmean"] > 0)
        frosts = sum(1 for d in days if d["tmin"] <= -20)
        winter_rows.append([f"{start_year}/{str(start_year + 1)[2:]}", fmt(avg, 2), thaws, frosts, len(days)])
        winter_temps.append(avg)
        winter_thaws.append(thaws)
        winter_frosts.append(frosts)
    write_csv(
        PROCESSED_DIR / "winters.csv",
        ["season", "mean_temperature_c", "thaw_days_tmean_gt_0", "severe_frost_days_tmin_le_minus20", "days"],
        winter_rows,
    )

    # 3. Отопительный сезон: июль Y — июнь Y+1, сезоны 1996/97..2024/25
    heating_rows = []
    heating_days = []
    for start_year in range(YEAR_START, YEAR_END):
        days = [
            d
            for d in rows
            if (d["date"].year == start_year and d["date"].month >= 7)
            or (d["date"].year == start_year + 1 and d["date"].month <= 6)
        ]
        if len(days) not in (365, 366):
            raise ValueError(f"Неполный сезон {start_year}/{start_year + 1}: {len(days)} дней")
        count = sum(1 for d in days if d["tmean"] < 8)
        heating_rows.append([f"{start_year}/{str(start_year + 1)[2:]}", count, len(days)])
        heating_days.append(count)
    write_csv(
        PROCESSED_DIR / "heating_seasons.csv",
        ["season", "heating_days_tmean_lt_8", "days"],
        heating_rows,
    )

    # 4. Летняя жара по календарным годам
    summer_rows = []
    hot25 = []
    hot30 = []
    for year in range(YEAR_START, YEAR_END + 1):
        days = by_year[year]
        n25 = sum(1 for d in days if d["tmax"] >= 25)
        n30 = sum(1 for d in days if d["tmax"] >= 30)
        summer_rows.append([year, n25, n30])
        hot25.append(n25)
        hot30.append(n30)
    write_csv(
        PROCESSED_DIR / "summer_heat.csv",
        ["year", "days_tmax_ge_25", "days_tmax_ge_30"],
        summer_rows,
    )

    # Тренды
    annual_x = [float(y) for y in range(YEAR_START, YEAR_END + 1)]
    winter_x = [float(y) for y in range(YEAR_START, YEAR_END)]
    trend_specs = [
        ("Среднегодовая температура", "1996–2025", "°C/10 лет", annual_x, annual_values),
        ("Средняя температура зимы (дек–фев)", "1996/97–2024/25", "°C/10 лет", winter_x, winter_temps),
        ("Зимние дни с оттепелью (Tmean > 0 °C)", "1996/97–2024/25", "дн./10 лет", winter_x, winter_thaws),
        ("Зимние дни с сильным морозом (Tmin ≤ −20 °C)", "1996/97–2024/25", "дн./10 лет", winter_x, winter_frosts),
        ("Отопительный сезон (Tmean < 8 °C)", "1996/97–2024/25", "дн./10 лет", winter_x, heating_days),
        ("Жаркие дни (Tmax ≥ 25 °C)", "1996–2025", "дн./10 лет", annual_x, hot25),
        ("Жаркие дни (Tmax ≥ 30 °C)", "1996–2025", "дн./10 лет", annual_x, hot30),
    ]
    trends = []
    trend_rows = []
    for name, period, unit, xs, ys in trend_specs:
        slope, r2, intercept = ols_trend(xs, ys)
        per_decade = slope * 10
        trends.append(
            {
                "metric": name,
                "period": period,
                "unit": unit,
                "slope_per_decade": round(per_decade, 3),
                "r2": round(r2, 3),
                "n": len(xs),
                "mean": round(mean(ys), 3),
                "first": round(ys[0], 3),
                "last": round(ys[-1], 3),
            }
        )
        trend_rows.append([name, period, fmt(per_decade, 2), unit, len(xs), fmt(r2, 3), fmt(mean(ys), 2)])
    write_csv(
        PROCESSED_DIR / "trends.csv",
        ["metric", "period", "slope_per_decade", "unit", "n", "r2", "mean"],
        trend_rows,
    )
    (PROCESSED_DIR / "trends.json").write_text(json.dumps(trends, ensure_ascii=False, indent=2), encoding="utf-8")

    # Метаданные источника для отчёта
    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    match = re.search(r"(\d{4}-\d{2}-\d{2})", raw_path.name)
    meta = {
        "raw_file": raw_path.name,
        "fetched_date": match.group(1) if match else "",
        "returned_latitude": payload.get("latitude"),
        "returned_longitude": payload.get("longitude"),
        "elevation": payload.get("elevation"),
        "timezone": payload.get("timezone"),
        "model": "era5",
        "days": len(rows),
        "start": rows[0]["date"].isoformat(),
        "end": rows[-1]["date"].isoformat(),
        "winters": len(winter_rows),
        "heating_seasons": len(heating_rows),
    }
    (PROCESSED_DIR / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Краткая сводка в консоль
    print(f"Сырые данные: {raw_path.relative_to(ROOT)} ({meta['days']} дней, {meta['start']} — {meta['end']})")
    print("\nТренды:")
    for t in trends:
        print(f"  {t['metric']}: {t['slope_per_decade']:+.2f} {t['unit']} (R²={t['r2']:.3f}, n={t['n']}, среднее={t['mean']:.2f})")
    print("\nГодовые значения:")
    for row in annual_rows:
        print(f"  {row[0]}: {row[1]} °C ({row[2]} дн.)")
    print("\nЗимы:")
    for row in winter_rows:
        print(f"  {row[0]}: {row[1]} °C, оттепели {row[2]}, морозы ≤ -20: {row[3]} ({row[4]} дн.)")
    print("\nОтопительные сезоны:")
    for row in heating_rows:
        print(f"  {row[0]}: {row[1]} дн. из {row[2]}")
    print("\nЛетняя жара:")
    for row in summer_rows:
        print(f"  {row[0]}: ≥25 °C — {row[1]} дн., ≥30 °C — {row[2]} дн.")


if __name__ == "__main__":
    main()
