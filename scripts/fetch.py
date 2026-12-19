#!/usr/bin/env python3
"""Скачивает дневные данные Open-Meteo (ERA5) для Москвы за 1996-2025 в data/raw/."""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

LAT = 55.7558
LON = 37.6173
START = "1996-01-01"
END = "2025-12-31"
TIMEZONE = "Europe/Moscow"
MODEL = "era5"
DAILY_VARS = [
    "temperature_2m_mean",
    "temperature_2m_min",
    "temperature_2m_max",
    "precipitation_sum",
]
EXPECTED_DAYS = 10958


def build_url() -> str:
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": START,
        "end_date": END,
        "daily": ",".join(DAILY_VARS),
        "timezone": TIMEZONE,
        "models": MODEL,
    }
    return "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode(params, safe=",")


def expected_dates() -> list[str]:
    start = date.fromisoformat(START)
    end = date.fromisoformat(END)
    return [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]


def validate(payload: dict) -> None:
    if "daily" not in payload:
        raise ValueError(f"В ответе нет daily: {str(payload)[:300]}")
    daily = payload["daily"]
    dates = daily.get("time") or []
    if len(dates) != EXPECTED_DAYS:
        raise ValueError(f"Ожидали {EXPECTED_DAYS} дней, получили {len(dates)}")
    if dates != expected_dates():
        raise ValueError("Даты не совпадают с непрерывным периодом 1996-01-01..2025-12-31")
    if len(set(dates)) != len(dates):
        raise ValueError("В датах есть дубли")
    for var in DAILY_VARS:
        values = daily.get(var)
        if values is None or len(values) != EXPECTED_DAYS:
            raise ValueError(f"Переменная {var} отсутствует или неверной длины")
        missing = sum(1 for v in values if v is None)
        if missing:
            raise ValueError(f"В {var} {missing} пропусков (null)")


def fetch(destination: Path | None = None) -> Path:
    url = build_url()
    request = urllib.request.Request(url, headers={"User-Agent": "moscow-climate-course-project/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        body = response.read()
        status = response.status
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    payload = json.loads(body)
    validate(payload)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if destination is None:
        destination = RAW_DIR / f"moscow_daily_{datetime.now().date().isoformat()}.json"
    destination.write_bytes(body)
    print(f"Скачано: {destination.relative_to(ROOT)} ({len(body)} байт, {EXPECTED_DAYS} дней)")
    return destination


def latest_raw() -> Path | None:
    files = sorted(RAW_DIR.glob("moscow_daily_*.json"))
    return files[-1] if files else None


if __name__ == "__main__":
    force = "--force" in sys.argv
    existing = latest_raw()
    if existing and not force:
        payload = json.loads(existing.read_text(encoding="utf-8"))
        validate(payload)
        print(f"Использую сохранённую выгрузку: {existing.relative_to(ROOT)} (для новой скачайте с --force)")
    else:
        fetch()
