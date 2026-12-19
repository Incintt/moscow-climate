# Москва: климат за 30 лет

Исследование того, как менялся климат Москвы с 1996 по 2025 год: среднегодовая температура, зимы, отопительный сезон и летняя жара.

## Источник данных

Open-Meteo Historical Weather API (архив погоды), набор ERA5, координаты Москвы 55.7558, 37.6173, часовой пояс Europe/Moscow. Данные бесплатные, без ключа API.

- Документация: https://open-meteo.com/en/docs/historical-weather-api
- Эндпоинт: https://archive-api.open-meteo.com/v1/archive

## Структура проекта

```text
.
├── AGENTS.md                 правила для агента
├── PLAN.md                   вопросы, источник и метод
├── PLAN_REVIEW.md            ревью плана субагентом plan-reviewer
├── README.md
├── data/
│   ├── raw/                  сырые выгрузки из API
│   └── processed/            таблицы для отчёта
├── reports/
│   ├── report.html           отчёт по теме
│   └── harness.html          отчёт о связке с агентом
├── scripts/                  сбор данных, расчёты и сборка отчётов
└── .opencode/                субагенты, skills и команды
```

## Как воспроизвести

Нужен Python 3.10+ и доступ в интернет только для первой загрузки данных или `--refresh`. Внешние библиотеки, MCP-серверы, Node.js, браузер и глобальный конфиг OpenCode не требуются — всё на стандартной библиотеке Python.

```bash
python3 scripts/build.py
```

Команда последовательно запускает:

1. `scripts/fetch.py` — если в `data/raw/` уже есть выгрузка, проверяет её и использует повторно; `--force` скачивает свежую;
2. `scripts/analyze.py` — считает метрики и тренды, пишет CSV/JSON в `data/processed/`;
3. `scripts/build_report.py` — собирает `reports/report.html`;
4. `scripts/build_harness.py` — собирает `reports/harness.html`.

Чтобы заново скачать данные из Open-Meteo:

```bash
python3 scripts/build.py --refresh
```

HTML-отчёты открываются офлайн одним файлом. Команда OpenCode `/build-reports` запускает ту же сборку.

## Правила проекта

- `AGENTS.md` — правила для агента (источник, запрет ручной правки `data/raw/` и HTML, безопасность).
- `PLAN.md` — вопросы, источник, метод и ограничения.
- `PLAN_REVIEW.md` — ревью плана субагентом `plan-reviewer`, вердикт `APPROVED`.
- `opencode.json` — permissions проекта; MCP-серверы не подключены (конфигурация переносима вместе с репозиторием).

