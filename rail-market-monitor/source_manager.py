#!/usr/bin/env python3
"""
CLI utility for managing sources.json.

Usage examples:
  python source_manager.py list
  python source_manager.py list --type telegram
  python source_manager.py list --tag ports
  python source_manager.py add telegram @channel_name "Name" --tags "general,wagons" --priority medium
  python source_manager.py add website "https://example.com/news/" "Name" --tags "general" --selector "article"
  python source_manager.py toggle @rzdpartner
  python source_manager.py toggle "https://example.com/news/"
  python source_manager.py remove @old_channel
  python source_manager.py check
  python source_manager.py stats
"""

import argparse
import json
import sys
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Try to import rich; fall back to plain output if not installed
# ---------------------------------------------------------------------------
try:
    from rich.console import Console
    from rich.table import Table
    from rich import print as rprint

    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    console = None  # type: ignore

SOURCES_FILE = Path(__file__).parent / "sources.json"
REQUEST_TIMEOUT = 10


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load() -> dict:
    with open(SOURCES_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict) -> None:
    with open(SOURCES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Saved {SOURCES_FILE}")


def _priority_emoji(p: str) -> str:
    return {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(p, "⚪")


def _active_mark(active: bool) -> str:
    return "✅" if active else "❌"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_list(args: argparse.Namespace) -> None:
    data = _load()
    type_filter = getattr(args, "type", None)
    tag_filter = getattr(args, "tag", None)

    tg_channels = data.get("telegram_channels", [])
    websites = data.get("websites", [])

    def tag_match(source: dict) -> bool:
        if not tag_filter:
            return True
        return tag_filter in source.get("tags", [])

    if HAS_RICH:
        if type_filter != "website":
            tg = [c for c in tg_channels if tag_match(c)]
            if tg:
                table = Table(title="Telegram каналы", show_lines=True)
                table.add_column("Handle", style="cyan", no_wrap=True)
                table.add_column("Название", style="white")
                table.add_column("Теги", style="yellow")
                table.add_column("Приоритет")
                table.add_column("Активен")
                for c in tg:
                    table.add_row(
                        c["handle"],
                        c.get("name", ""),
                        ", ".join(c.get("tags", [])),
                        _priority_emoji(c.get("priority", "medium")) + " " + c.get("priority", ""),
                        _active_mark(c.get("active", True)),
                    )
                console.print(table)

        if type_filter != "telegram":
            ws = [s for s in websites if tag_match(s)]
            if ws:
                table = Table(title="Веб-сайты", show_lines=True)
                table.add_column("URL", style="blue")
                table.add_column("Название", style="white")
                table.add_column("Теги", style="yellow")
                table.add_column("Приоритет")
                table.add_column("Активен")
                for s in ws:
                    table.add_row(
                        s["url"],
                        s.get("name", ""),
                        ", ".join(s.get("tags", [])),
                        _priority_emoji(s.get("priority", "medium")) + " " + s.get("priority", ""),
                        _active_mark(s.get("active", True)),
                    )
                console.print(table)
    else:
        # Plain text fallback
        if type_filter != "website":
            print("\n=== TELEGRAM КАНАЛЫ ===")
            print(f"{'Handle':<25} {'Название':<30} {'Теги':<30} {'Приор.':<8} {'Акт.'}")
            print("-" * 100)
            for c in tg_channels:
                if not tag_match(c):
                    continue
                print(
                    f"{c['handle']:<25} {c.get('name',''):<30} "
                    f"{','.join(c.get('tags',[])):<30} {c.get('priority',''):<8} "
                    f"{'да' if c.get('active',True) else 'нет'}"
                )

        if type_filter != "telegram":
            print("\n=== ВЕБ-САЙТЫ ===")
            print(f"{'URL':<50} {'Название':<25} {'Теги':<25} {'Приор.':<8} {'Акт.'}")
            print("-" * 120)
            for s in websites:
                if not tag_match(s):
                    continue
                print(
                    f"{s['url']:<50} {s.get('name',''):<25} "
                    f"{','.join(s.get('tags',[])):<25} {s.get('priority',''):<8} "
                    f"{'да' if s.get('active',True) else 'нет'}"
                )


def cmd_add(args: argparse.Namespace) -> None:
    data = _load()
    source_type = args.source_type
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
    priority = args.priority or "medium"

    if source_type == "telegram":
        handle = args.identifier
        if not handle.startswith("@"):
            handle = "@" + handle
        # check for duplicates
        for c in data["telegram_channels"]:
            if c["handle"] == handle:
                print(f"Канал {handle} уже существует.")
                sys.exit(1)
        entry = {
            "handle": handle,
            "name": args.name,
            "tags": tags,
            "active": True,
            "priority": priority,
        }
        data["telegram_channels"].append(entry)
        print(f"Добавлен Telegram канал: {handle} ({args.name})")

    elif source_type == "website":
        url = args.identifier
        for s in data["websites"]:
            if s["url"] == url:
                print(f"Сайт {url} уже существует.")
                sys.exit(1)
        entry = {
            "url": url,
            "name": args.name,
            "tags": tags,
            "selector": args.selector or "article",
            "active": True,
            "priority": priority,
        }
        data["websites"].append(entry)
        print(f"Добавлен сайт: {url} ({args.name})")

    _save(data)


def cmd_toggle(args: argparse.Namespace) -> None:
    data = _load()
    identifier = args.identifier

    for c in data.get("telegram_channels", []):
        if c["handle"] == identifier or c["handle"] == "@" + identifier:
            c["active"] = not c.get("active", True)
            print(f"Telegram {c['handle']}: {'активен' if c['active'] else 'отключён'}")
            _save(data)
            return

    for s in data.get("websites", []):
        if s["url"] == identifier:
            s["active"] = not s.get("active", True)
            print(f"Сайт {s['url']}: {'активен' if s['active'] else 'отключён'}")
            _save(data)
            return

    print(f"Источник не найден: {identifier}")
    sys.exit(1)


def cmd_remove(args: argparse.Namespace) -> None:
    data = _load()
    identifier = args.identifier
    removed = False

    orig_tg = data.get("telegram_channels", [])
    data["telegram_channels"] = [
        c for c in orig_tg
        if c["handle"] != identifier and c["handle"] != "@" + identifier
    ]
    if len(data["telegram_channels"]) < len(orig_tg):
        print(f"Удалён Telegram канал: {identifier}")
        removed = True

    if not removed:
        orig_ws = data.get("websites", [])
        data["websites"] = [s for s in orig_ws if s["url"] != identifier]
        if len(data["websites"]) < len(orig_ws):
            print(f"Удалён сайт: {identifier}")
            removed = True

    if not removed:
        print(f"Источник не найден: {identifier}")
        sys.exit(1)

    _save(data)


def cmd_check(args: argparse.Namespace) -> None:
    data = _load()
    websites = [s for s in data.get("websites", []) if s.get("active", True)]

    print(f"Проверяем {len(websites)} веб-сайтов...\n")
    ok = 0
    fail = 0

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )
    }

    for site in websites:
        url = site["url"]
        name = site.get("name", url)
        try:
            resp = requests.head(url, headers=headers, timeout=REQUEST_TIMEOUT, allow_redirects=True)
            status = resp.status_code
            if status < 400:
                marker = "✅" if HAS_RICH else "[OK]"
                print(f"{marker} {name:<35} {url:<55} HTTP {status}")
                ok += 1
            else:
                marker = "❌" if HAS_RICH else "[FAIL]"
                print(f"{marker} {name:<35} {url:<55} HTTP {status}")
                fail += 1
        except requests.RequestException as exc:
            marker = "❌" if HAS_RICH else "[ERR]"
            print(f"{marker} {name:<35} {url:<55} {exc}")
            fail += 1

    print(f"\nИтого: {ok} доступных, {fail} недоступных.")


def cmd_stats(args: argparse.Namespace) -> None:
    try:
        from storage import get_source_stats, init_db
        init_db()
        stats = get_source_stats(days=7)
    except Exception as exc:
        print(f"Ошибка получения статистики: {exc}")
        return

    if not stats:
        print("Нет данных за последние 7 дней.")
        return

    if HAS_RICH:
        table = Table(title="Статистика источников (7 дней)", show_lines=True)
        table.add_column("Источник", style="cyan")
        table.add_column("Тип", style="yellow")
        table.add_column("Материалов", justify="right", style="green")
        for row in stats:
            table.add_row(row["source"], row["source_type"], str(row["item_count"]))
        console.print(table)
    else:
        print(f"\n{'Источник':<40} {'Тип':<12} {'Материалов':>10}")
        print("-" * 65)
        for row in stats:
            print(f"{row['source']:<40} {row['source_type']:<12} {row['item_count']:>10}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Управление источниками Rail Market Monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    # list
    p_list = sub.add_parser("list", help="Показать все источники")
    p_list.add_argument("--type", choices=["telegram", "website"], help="Фильтр по типу")
    p_list.add_argument("--tag", help="Фильтр по тегу")

    # add
    p_add = sub.add_parser("add", help="Добавить источник")
    p_add.add_argument("source_type", choices=["telegram", "website"])
    p_add.add_argument("identifier", help="@handle для Telegram или URL для сайта")
    p_add.add_argument("name", help="Отображаемое название")
    p_add.add_argument("--tags", default="general", help="Теги через запятую")
    p_add.add_argument("--priority", choices=["high", "medium", "low"], default="medium")
    p_add.add_argument("--selector", default="article", help="CSS-селектор (только для website)")

    # toggle
    p_toggle = sub.add_parser("toggle", help="Включить/выключить источник")
    p_toggle.add_argument("identifier", help="@handle или URL")

    # remove
    p_remove = sub.add_parser("remove", help="Удалить источник")
    p_remove.add_argument("identifier", help="@handle или URL")

    # check
    sub.add_parser("check", help="Проверить доступность сайтов")

    # stats
    sub.add_parser("stats", help="Статистика за 7 дней")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    commands = {
        "list": cmd_list,
        "add": cmd_add,
        "toggle": cmd_toggle,
        "remove": cmd_remove,
        "check": cmd_check,
        "stats": cmd_stats,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
