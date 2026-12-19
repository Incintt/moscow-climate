#!/usr/bin/env python3
"""Собирает reports/harness.html только из файлов проекта.

Генератор не читает глобальный конфиг OpenCode и другие файлы пользователя:
отчёт должен одинаково собираться на другой машине после клонирования репозитория.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from report_common import (
    ROOT,
    esc,
    footer,
    hero,
    kpis,
    render_page,
    table,
)

OUT = ROOT / "reports" / "harness.html"

# Факты аудита по истории инструментальных вызовов при создании исследования.
# В истории сессий проекта нет вызовов MCP-инструментов: использованы только
# встроенные инструменты OpenCode, субагент plan-reviewer и локальные CLI.
CREATION_TOOLS = [
    [
        "shell",
        "встроенный инструмент OpenCode",
        "Запуск curl, git, gh, python3, node и opencode run --agent plan-reviewer; через него же собирались отчёты и проверялись цифры.",
    ],
    [
        "read / write / edit",
        "встроенные инструменты OpenCode",
        "Чтение уроков и шаблона html-report, создание файлов проекта, правка PLAN.md после первого ревью и точечные правки README.md.",
    ],
    [
        "webfetch",
        "встроенный инструмент OpenCode",
        "Запрос документации Open-Meteo Historical Weather API при выборе источника.",
    ],
    [
        "question",
        "встроенный инструмент OpenCode",
        "Выбор темы исследования и подтверждение публикации репозитория на GitHub.",
    ],
    [
        "execute / glob",
        "встроенные инструменты OpenCode",
        "HTTP-запрос к Open-Meteo и поиск файлов в двух сессиях субагента plan-reviewer.",
    ],
    [
        "plan-reviewer",
        "субагент OpenCode (.opencode/agents/plan-reviewer.md)",
        "Два запуска через opencode run --agent plan-reviewer: проверка PLAN.md, реальный запрос к источнику и запись PLAN_REVIEW.md до APPROVED.",
    ],
    [
        "curl, git, gh, python3",
        "локальные CLI, запущенные через shell",
        "Проверка API, git-коммиты, создание публичного репозитория GitHub через gh, расчёты и сборка отчётов.",
    ],
    [
        "playwright-core + Chromium",
        "локальная Node-библиотека через shell (не MCP)",
        "Открытие страниц курса при чтении уроков и визуальная проверка HTML; в скрипты сборки проекта не входит.",
    ],
    [
        "MCP-серверы",
        "0 использованных серверов",
        "В истории инструментальных вызовов при создании исследования нет обращений к MCP; в проектном opencode.json секции mcp нет.",
    ],
]

REBUILD_TOOLS = [
    [
        "Python 3.10+ (стандартная библиотека)",
        "среда выполнения",
        "Обязательно",
        "csv, json, urllib.request, statistics, pathlib, html: внешние пакеты и pip не нужны.",
    ],
    [
        "scripts/build.py",
        "точка входа",
        "Обязательно",
        "Последовательно запускает fetch.py → analyze.py → build_report.py → build_harness.py.",
    ],
    [
        "scripts/fetch.py",
        "загрузка и проверка сырья",
        "Обязательно",
        "Проверяет сохранённый JSON (10 958 дней, без пропусков и дублей); сеть нужна только для --refresh или первой загрузки.",
    ],
    [
        "scripts/analyze.py",
        "расчёты",
        "Обязательно",
        "Считает годовые, зимние и сезонные метрики и МНК-тренды, пишет data/processed/ и meta.json.",
    ],
    [
        "scripts/build_report.py + report_common.py",
        "сборка report.html",
        "Обязательно",
        "Берёт только data/processed/ и CSS из template.html; цифры в HTML не вводятся руками.",
    ],
    [
        "scripts/build_harness.py",
        "сборка harness.html",
        "Обязательно",
        "Читает только файлы репозитория и константы аудита; глобальный конфиг OpenCode не использует.",
    ],
    [
        ".opencode/skills/html-report/template.html",
        "шаблон и стили",
        "Обязательно",
        "Единый офлайн-шаблон обоих HTML-отчётов; подключается из scripts/report_common.py.",
    ],
    [
        "data/raw/moscow_daily_2026-12-19.json",
        "снимок источника",
        "Обязательно для офлайна",
        "Позволяет пересобрать отчёты без сети; при --refresh скачивается заново и проверяется.",
    ],
    [
        "opencode + команда /build-reports",
        "необязательная обёртка",
        "Необязательно",
        "Только запускает python3 scripts/build.py; без OpenCode сборка полностью воспроизводится из терминала.",
    ],
    [
        "MCP-серверы, Node.js, pip-пакеты",
        "внешние инструменты",
        "Не нужны",
        "Для повторной сборки не требуются: отчёты и графики строятся стандартной библиотекой Python.",
    ],
]


def read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    block = text[3:end].strip().splitlines()
    data: dict[str, str] = {}
    for line in block:
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data


def norm_effect(entries: list[dict]) -> str:
    if not entries:
        return "не заданы (наследуются)"
    parts = [f"{e.get('action', '?')} {e.get('resource', '*')} → {e.get('effect', '?')}" for e in entries]
    return "; ".join(parts)


def parse_agent_permissions(path: Path) -> list[dict]:
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(
            r'\s*-\s*\{\s*action:\s*"([^"]+)",\s*resource:\s*"([^"]+)",\s*effect:\s*"([^"]+)"\s*\}',
            line,
        )
        if match:
            entries.append({"action": match.group(1), "resource": match.group(2), "effect": match.group(3)})
    return entries


def build_scheme() -> str:
    boxes = [
        ("Я", "запрос и подтверждения"),
        ("opencode (модель)", "модель из настроек OpenCode"),
        ("AGENTS.md", "правила проекта и данные"),
        ("Субагенты · skills · MCP", "plan-reviewer · html-report; MCP: 0"),
        ("scripts/", "fetch.py → analyze.py → build_report.py / build_harness.py"),
        ("data/", "data/raw/ → data/processed/"),
        ("reports/", "report.html, harness.html"),
    ]
    width = 880
    box_w, box_h, gap = 250, 80, 22
    x = (width - box_w) / 2
    parts = [
        f'<svg viewBox="0 0 {width} {int(box_h * 7 + gap * 6 + 8)}" role="img" '
        'aria-label="Схема связки с агентом" xmlns="http://www.w3.org/2000/svg">'
    ]
    for i, (title, subtitle) in enumerate(boxes):
        y = 4 + i * (box_h + gap)
        fill = "#0f9d8a" if i in (0, 6) else "#12355b" if i in (1, 4) else "#ffffff"
        stroke = "#0f9d8a" if i in (0, 6) else "#12355b" if i in (1, 4) else "#c9d4e2"
        text_color = "#ffffff" if i in (0, 1, 4, 6) else "#172033"
        sub_color = "#d7f3ee" if i in (0, 6) else "#dbe8f5" if i == 1 else "#5d6b82"
        parts.append(
            f'<rect x="{x:.0f}" y="{y}" width="{box_w}" height="{box_h}" rx="14" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{width / 2:.0f}" y="{y + 31}" text-anchor="middle" font-size="14" '
            f'font-weight="700" fill="{text_color}">{esc(title)}</text>'
        )
        parts.append(
            f'<text x="{width / 2:.0f}" y="{y + 53}" text-anchor="middle" font-size="10.5" '
            f'fill="{sub_color}">{esc(subtitle)}</text>'
        )
        if i < len(boxes) - 1:
            y1 = y + box_h
            y2 = y + box_h + gap
            parts.append(
                f'<line x1="{width / 2:.0f}" y1="{y1}" x2="{width / 2:.0f}" y2="{y2 - 7}" '
                'stroke="#8aa0b8" stroke-width="2"/>'
            )
            parts.append(
                f'<path d="M {width / 2 - 5:.0f} {y2 - 11} L {width / 2:.0f} {y2 - 2} '
                f'L {width / 2 + 5:.0f} {y2 - 11}" fill="none" stroke="#8aa0b8" stroke-width="2"/>'
            )
    parts.append("</svg>")
    return '<div class="scheme">' + "".join(parts) + "</div>"


def project_elements() -> tuple[list[list[str]], dict]:
    project_cfg = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))
    project_perm = project_cfg.get("permissions", [])
    has_mcp = bool(project_cfg.get("mcp"))
    agent_path = ROOT / ".opencode" / "agents" / "plan-reviewer.md"
    agent_perm = parse_agent_permissions(agent_path)
    agent_fm = read_frontmatter(agent_path)

    skill_dir = ROOT / ".opencode" / "skills" / "html-report"
    skill_fm = read_frontmatter(skill_dir / "SKILL.md")
    skill_files = ", ".join(p.name for p in sorted(skill_dir.iterdir()) if p.is_file())

    command_path = ROOT / ".opencode" / "commands" / "build-reports.md"
    command_fm = read_frontmatter(command_path)

    rows = [
        [
            "AGENTS.md",
            "правила проекта",
            "AGENTS.md",
            "Фиксирует тему, источник, структуру папок, запрет ручной правки data/raw и HTML, порядок plan-reviewer → APPROVED → сбор данных, безопасность.",
            "Агент читает правила до любых действий в репозитории.",
            "Инструкции; технических прав не даёт.",
        ],
        [
            agent_path.stem,
            "субагент",
            str(agent_path.relative_to(ROOT)),
            agent_fm.get("description", "Проверяет PLAN.md и реально запрашивает источник; сам ничего не правит, кроме PLAN_REVIEW.md."),
            "Gate перед сбором данных: без APPROVED в PLAN_REVIEW.md данные не собираем.",
            norm_effect(agent_perm),
        ],
        [
            skill_fm.get("name", "html-report"),
            "skill",
            str(skill_dir.relative_to(ROOT)) + "/",
            f"{skill_fm.get('description', '')} Файлы: {skill_files}. Шаблон задаёт офлайн-вёрстку и секции отчётов.",
            "Единый вид report.html и harness.html при каждой пересборке; CSS берётся из template.html.",
            "Своих прав нет; шаблон читает scripts/report_common.py при сборке.",
        ],
        [
            "/" + command_path.stem,
            "команда OpenCode",
            str(command_path.relative_to(ROOT)),
            command_fm.get("description", "Пересобирает данные и оба отчёта командой python3 scripts/build.py."),
            "Одна команда для повторной сборки из чата OpenCode; необязательна, если запускать build.py из терминала.",
            "Наследует права основной сессии.",
        ],
        [
            "opencode.json",
            "конфиг проекта",
            "opencode.json",
            "Задаёт permissions проекта; секции mcp нет, MCP-серверы не подключены.",
            "Ограничивает опасные действия и защищает сырые данные; переносим вместе с репозиторием.",
            norm_effect(project_perm),
        ],
    ]
    meta = {"mcp_configured": has_mcp}
    return rows, meta


def main() -> None:
    elements, meta = project_elements()

    elements_table = table(
        ["Элемент", "Тип", "Файл с настройкой", "Что делает", "Зачем в проекте", "Какие права"],
        elements,
    )
    creation_table = table(
        ["Инструмент", "Тип", "Что делал при создании исследования"],
        CREATION_TOOLS,
    )
    rebuild_table = table(
        ["Инструмент или файл", "Тип", "Обязателен", "Зачем нужен при пересборке"],
        REBUILD_TOOLS,
    )

    not_connected = [
        "MCP-серверы — не подключены и не использовались: в проектном opencode.json нет секции mcp, в истории создания нет MCP-вызовов. Open-Meteo доступен по HTTPS/JSON через curl, webfetch и urllib, GitHub — через gh CLI; проект не зависит от глобальных MCP пользователя.",
        "Внешние Python-библиотеки (pandas, numpy, matplotlib, requests) — не подключены: расчёты, SVG-графики, HTML и проверка данных работают на стандартной библиотеке, установка пакетов не нужна.",
        "Node.js, playwright-core и браузер — не входят в сборку: использовались только при создании для чтения уроков и визуальной проверки HTML; скрипты сборки их не вызывают.",
        "Глобальные плагины и настройки OpenCode — не читаются скриптами проекта; build_harness.py берёт данные только из файлов репозитория и констант аудита.",
        "Секреты, токены и ключи API — не нужны: Open-Meteo открыт без ключа, .env исключён через .gitignore, в репозитории секретов нет.",
        "CI и внешний линтер — не подключены: проверка воспроизводимости выполняется запуском python3 scripts/build.py.",
    ]
    not_html = "".join(f"        <li>{esc(item)}</li>\n" for item in not_connected)

    kpi_html = kpis(
        [
            ("MCP использовано", "0", "в истории вызовов MCP нет", "flat"),
            ("Субагентов в проекте", "1", "plan-reviewer · gate плана", "up"),
            ("Skills в проекте", "1", "html-report · шаблон отчёта", "up"),
            ("Команд в проекте", "1", "/build-reports · сборка", "up"),
        ]
    )

    body = "\n\n".join(
        [
            hero(
                "HARNESS · OPENCODE · MCP НЕ ИСПОЛЬЗОВАЛИСЬ",
                "Как устроена работа с агентом",
                "Проект moscow-climate · источники: AGENTS.md, opencode.json, PLAN_REVIEW.md, .opencode/, scripts/",
                "Связка проекта состоит из правил AGENTS.md, субагента plan-reviewer, skill html-report с шаблоном и команды /build-reports. MCP-серверы при создании не использовались; повторная сборка выполняется стандартной библиотекой Python и не зависит от глобального конфига OpenCode.",
            ),
            kpi_html,
            '  <section class="card">\n    <h2>Схема связки</h2>\n    <p class="subtitle">Я → opencode (модель) → AGENTS.md → субагенты, skills, MCP → scripts/ → data/ → reports/.</p>\n'
            f"    {build_scheme()}\n"
            '    <p class="note">MCP-серверы в проекте не настроены и при создании не использовались; на схеме ветка MCP равна нулю.</p>\n  </section>',
            '  <section class="card">\n    <h2>Инструменты, участвовавшие в создании исследования</h2>\n    <p class="subtitle">Только фактические вызовы из истории работы над проектом: встроенные инструменты OpenCode, субагент и локальные CLI. MCP-вызовов нет.</p>\n'
            f"    {creation_table}\n  </section>",
            '  <section class="card">\n    <h2>Инструменты, необходимые для повторной сборки</h2>\n    <p class="subtitle">Минимальный набор для <code>python3 scripts/build.py</code>: Python 3.10+ и файлы репозитория. MCP, Node.js, браузер и внешние пакеты не требуются.</p>\n'
            f"    {rebuild_table}\n  </section>",
            '  <section class="card">\n    <h2>Элементы харнесса проекта и права</h2>\n    <p class="subtitle">Каждая строка сверена с файлами репозитория; глобальные настройки пользователя не учитываются.</p>\n'
            f"    {elements_table}\n"
            '    <p class="note">MCP-серверов в репозитории нет: в opencode.json отсутствует секция mcp'
            + (" (обнаружена неожиданная секция — проверьте конфиг)." if meta["mcp_configured"] else ".")
            + "</p>\n  </section>",
            '  <section class="card">\n    <h2>Что намеренно не подключено</h2>\n    <ul class="clean">\n'
            + not_html
            + "    </ul>\n  </section>",
            footer("2026-12-19", "moscow-climate · harness · сборка без глобального конфига"),
        ]
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render_page("Харнесс проекта moscow-climate — отчёт", body), encoding="utf-8")
    print(f"Собран отчёт: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
