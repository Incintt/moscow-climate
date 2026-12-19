#!/usr/bin/env python3
"""Собирает reports/harness.html: схема связки с агентом по реальным файлам проекта."""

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
GLOBAL_CONFIG = Path.home() / ".config" / "opencode" / "opencode.json"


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


def build_scheme() -> str:
    boxes = [
        ("Пользователь", "запрос, подтверждения"),
        ("opencode 2.5.1", "модель deepseek-v4.1-flash-free"),
        ("AGENTS.md", "правила проекта и данные"),
        ("Субагент · skill · команда · MCP", "plan-reviewer, html-report, /build-reports, basic-memory / playwright / github"),
        ("scripts/", "fetch.py → analyze.py → build_report.py / build_harness.py"),
        ("data/", "data/raw/ → data/processed/"),
        ("reports/", "report.html, harness.html"),
    ]
    width = 880
    box_w, box_h, gap = 210, 78, 22
    x = (width - box_w) / 2
    parts = [f'<svg viewBox="0 0 {width} {int(box_h * 7 + gap * 6 + 8)}" role="img" aria-label="Схема связки с агентом" xmlns="http://www.w3.org/2000/svg">']
    for i, (title, subtitle) in enumerate(boxes):
        y = 4 + i * (box_h + gap)
        fill = "#0f9d8a" if i in (0, 6) else "#12355b" if i in (1, 4) else "#ffffff"
        stroke = "#0f9d8a" if i in (0, 6) else "#12355b" if i in (1, 4) else "#c9d4e2"
        text_color = "#ffffff" if i in (0, 1, 4, 6) else "#172033"
        sub_color = "#d7f3ee" if i in (0, 6) else "#dbe8f5" if i == 1 else "#5d6b82"
        parts.append(
            f'<rect x="{x:.0f}" y="{y}" width="{box_w}" height="{box_h}" rx="14" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<text x="{width / 2:.0f}" y="{y + 30}" text-anchor="middle" font-size="14" font-weight="700" fill="{text_color}">{esc(title)}</text>'
        )
        parts.append(
            f'<text x="{width / 2:.0f}" y="{y + 51}" text-anchor="middle" font-size="10.5" fill="{sub_color}">{esc(subtitle)}</text>'
        )
        if i < len(boxes) - 1:
            y1 = y + box_h
            y2 = y + box_h + gap
            parts.append(
                f'<line x1="{width / 2:.0f}" y1="{y1}" x2="{width / 2:.0f}" y2="{y2 - 7}" stroke="#8aa0b8" stroke-width="2"/>'
            )
            parts.append(
                f'<path d="M {width / 2 - 5:.0f} {y2 - 11} L {width / 2:.0f} {y2 - 2} L {width / 2 + 5:.0f} {y2 - 11}" fill="none" stroke="#8aa0b8" stroke-width="2"/>'
            )
    parts.append("</svg>")
    return '<div class="scheme">' + "".join(parts) + "</div>"


def main() -> None:
    project_cfg = json.loads((ROOT / "opencode.json").read_text(encoding="utf-8"))
    global_cfg = json.loads(GLOBAL_CONFIG.read_text(encoding="utf-8")) if GLOBAL_CONFIG.exists() else {}
    project_perm = project_cfg.get("permissions", [])
    global_mcp = global_cfg.get("mcp", {}).get("servers", {})
    plugins = global_cfg.get("plugins", [])

    agent_files = sorted((ROOT / ".opencode" / "agents").glob("*.md"))
    agents = []
    for path in agent_files:
        fm = read_frontmatter(path)
        permissions = []
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*-\s*\{\s*action:\s*\"([^\"]+)\",\s*resource:\s*\"([^\"]+)\",\s*effect:\s*\"([^\"]+)\"\s*\}", line)
            if m:
                permissions.append({"action": m.group(1), "resource": m.group(2), "effect": m.group(3)})
        agents.append(
            {
                "name": path.stem,
                "file": str(path.relative_to(ROOT)),
                "description": fm.get("description", ""),
                "mode": fm.get("mode", "—"),
                "permissions": norm_effect(permissions),
            }
        )

    skills_dir = ROOT / ".opencode" / "skills"
    skills = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        fm = read_frontmatter(skill_md)
        files = ", ".join(p.name for p in sorted(skill_md.parent.iterdir()) if p.is_file())
        skills.append(
            {
                "name": fm.get("name", skill_md.parent.name),
                "file": str(skill_md.parent.relative_to(ROOT)) + "/",
                "files": files,
                "description": fm.get("description", ""),
                "permissions": "нет своих прав; запускается основным агентом",
            }
        )

    commands_dir = ROOT / ".opencode" / "commands"
    commands = []
    for cmd_md in sorted(commands_dir.glob("*.md")):
        text = cmd_md.read_text(encoding="utf-8")
        fm = read_frontmatter(cmd_md)
        body = text.split("---", 2)[-1].strip().splitlines()[0] if "---" in text else ""
        commands.append(
            {
                "name": "/" + cmd_md.stem,
                "file": str(cmd_md.relative_to(ROOT)),
                "description": fm.get("description", body),
                "permissions": "наследует права основной сессии",
            }
        )

    # MCP и плагины из глобального конфига (проектный opencode.json MCP не задаёт)
    mcp_rows = []
    for name, cfg in sorted(global_mcp.items()):
        if cfg.get("disabled"):
            continue
        kind = "remote" if cfg.get("type") == "remote" else "local"
        cmd = cfg.get("url") or " ".join(cfg.get("command", []))
        mcp_rows.append(
            {
                "name": name,
                "type": "MCP (" + kind + ")",
                "file": "~/.config/opencode/opencode.json (глобально)",
                "what": f"Подключён командой {cmd}",
                "why": {
                    "basic-memory": "Память курса и заметки; в проекте не обязателен для пересборки.",
                    "playwright": "Открыть источник в браузере и сверить цифры вручную.",
                    "github": "Проверка репозитория и публикация через GitHub CLI/MCP.",
                }.get(name, "Подключён в глобальной конфигурации OpenCode."),
                "permissions": "права MCP-инструментов; проектные permissions их не переопределяют",
            }
        )

    disabled_global = [name for name, cfg in global_mcp.items() if cfg.get("disabled")]
    plugin_rows = []
    for plugin in plugins:
        is_desktop = "desktop-notify" in plugin
        plugin_rows.append(
            {
                "name": "desktop-notify" if is_desktop else "superpowers",
                "type": "плагин (глобальный)",
                "file": "~/.config/opencode/opencode.json",
                "what": (
                    "Toast-уведомления Windows на permission.asked и завершение/ошибку сессии"
                    if is_desktop
                    else "Набор процессных skills (brainstorming, systematic-debugging и др.)"
                ),
                "why": (
                    "Уведомлять о запросах прав и конце долгих запусков; в репозиторий не входит"
                    if is_desktop
                    else "Дисциплина планирования, ревью и отладки в ходе проекта"
                ),
                "permissions": "shell:sudo * → deny (глобальная policy); остальное по правилам сессии",
            }
        )

    rows = []
    for a in agents:
        rows.append(
            {
                "name": a["name"],
                "type": "субагент",
                "file": a["file"],
                "what": a["description"],
                "why": "Gate перед сбором данных: проверяет план и реально запрашивает источник",
                "permissions": a["permissions"],
            }
        )
    for s in skills:
        rows.append(
            {
                "name": s["name"],
                "type": "skill",
                "file": s["file"],
                "what": s["description"],
                "why": f"Единый офлайн-HTML по шаблону ({s['files']}) при каждой пересборке",
                "permissions": s["permissions"],
            }
        )
    for c in commands:
        rows.append(
            {
                "name": c["name"],
                "type": "команда",
                "file": c["file"],
                "what": c["description"],
                "why": "Одна команда для пересборки данных и обоих отчётов",
                "permissions": c["permissions"],
            }
        )
    for m in mcp_rows:
        rows.append(m)
    for p in plugin_rows:
        rows.append(p)

    # Элементы, описанные в правилах/файлах
    rows.append(
        {
            "name": "AGENTS.md",
            "type": "правила проекта",
            "file": "AGENTS.md",
            "what": "Источник, структура папок, запрет ручной правки HTML и data/raw, безопасность",
            "why": "Агент читает правила до любых действий в репозитории",
            "permissions": "инструкции, не технические права",
        }
    )
    rows.append(
        {
            "name": "opencode.json",
            "type": "конфиг проекта",
            "file": "opencode.json",
            "what": "Проектные permissions: shell → ask, git status/diff/log и python3 scripts/* → allow, правка data/raw/* → deny",
            "why": "Ограничить опасные команды и защитить сырые данные",
            "permissions": norm_effect(project_perm),
        }
    )

    harness_table = table(
        ["Элемент", "Тип", "Где настроен", "Что делает", "Зачем в проекте", "Права"],
        [[r["name"], r["type"], r["file"], r["what"], r["why"], r["permissions"]] for r in rows],
    )

    not_connected = [
        "Свой MCP-сервер для Open-Meteo — не нужен: источник отдаёт один JSON по HTTPS, хватает scripts/fetch.py на стандартной библиотеке Python.",
        "context7 MCP — в глобальном конфиге помечен disabled; проект использует только стандартную библиотеку Python, поэтому свежая документация библиотек не требуется.",
        "Внешние библиотеки (pandas, plotly, requests) — не подключались: расчёты, SVG-графики и HTML собираются стандартной библиотекой, установка зависимостей не нужна.",
        "Публикация и необратимые действия — только после подтверждения пользователя; секреты и .env не коммитятся.",
    ]
    if disabled_global:
        not_connected.append(
            "Отключённые MCP в глобальном конфиге: " + ", ".join(sorted(disabled_global)) + "."
        )
    not_html = "".join(f"        <li>{esc(item)}</li>\n" for item in not_connected)

    kpi_html = kpis(
        [
            ("Субагентов в проекте", str(len(agents)), "plan-reviewer · gate плана", "up"),
            ("Skills в проекте", str(len(skills)), "html-report · шаблон отчёта", "up"),
            ("Команд в проекте", str(len(commands)), "/build-reports · одна сборка", "up"),
            ("MCP подключено", str(len(mcp_rows)), "глобально · не в репозитории", "flat"),
        ]
    )

    body = "\n\n".join(
        [
            hero(
                "HARNESS · OPENCODE 2.5.1 · DEEPSEEK-V4.1-FLASH-FREE",
                "Как устроена работа с агентом",
                "Проект moscow-climate · источник: AGENTS.md, opencode.json, .opencode/, глобальный конфиг OpenCode",
                "Связка строится вокруг правил проекта и субагента-ревьюера: план проверяется до сбора данных, цифры считает Python, отчёт собирается по шаблону skill html-report. Проектные permissions защищают сырые данные и опасные команды.",
            ),
            kpi_html,
            '  <section class="card">\n    <h2>Схема связки</h2>\n    <p class="subtitle">Я → opencode (модель) → AGENTS.md → субагенты, skills, команды, MCP → scripts/ → data/ → reports/.</p>\n'
            f"    {build_scheme()}\n  </section>",
            '  <section class="card">\n    <h2>Элементы харнесса</h2>\n    <p class="subtitle">Каждая строка сверена с файлами репозитория и глобальным конфигом OpenCode.</p>\n'
            f"    {harness_table}\n  </section>",
            '  <section class="card">\n    <h2>Что намеренно не подключено</h2>\n    <ul class="clean">\n'
            + not_html
            + "    </ul>\n  </section>",
            footer("2026-12-19", "moscow-climate · harness"),
        ]
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render_page("Харнесс проекта moscow-climate — отчёт", body), encoding="utf-8")
    print(f"Собран отчёт: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
