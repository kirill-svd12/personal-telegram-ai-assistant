"""Offline deployment preflight. Never prints secret values."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv


def check() -> int:
    root = Path(__file__).resolve().parent
    env_file = root / ".env"
    load_dotenv(env_file)
    problems: list[str] = []
    if sys.version_info < (3, 11):
        problems.append("Нужен Python 3.11 или новее")
    if not env_file.is_file():
        problems.append("Нет .env: скопируйте .env.example и заполните значения")
    required = (
        "TG_API_ID", "TG_API_HASH", "TG_PHONE", "TG_BOT_TOKEN",
        "CONTROL_CHAT_ID", "OWNER_USER_ID",
    )
    required += ("CF_GATEWAY_SECRET",) if os.getenv("CF_GATEWAY_URL") else ("CF_ACCOUNT_ID", "CF_API_TOKEN")
    problems.extend(f"Не задано {name}" for name in required if not os.getenv(name))
    for name in ("TG_API_ID", "CONTROL_CHAT_ID", "OWNER_USER_ID"):
        if os.getenv(name):
            try:
                int(os.environ[name])
            except ValueError:
                problems.append(f"{name} должен быть целым числом")
    try:
        ZoneInfo(os.getenv("TIMEZONE", "Europe/Moscow"))
    except ZoneInfoNotFoundError:
        problems.append("Некорректный TIMEZONE")
    session_path = Path(os.getenv("SESSION_PATH", "telegram.session"))
    if not session_path.is_absolute():
        session_path = root / session_path
    if not session_path.is_file() and not os.getenv("TG_STRING_SESSION") and not (root / "telegram.string-session").is_file():
        problems.append("Нет Telegram-сессии: запустите python login.py локально и перенесите файл сессии")
    if problems:
        print("Проверка не пройдена:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("Локальная конфигурация готова. Проверьте API и сеть на целевом сервере.")
    return 0


if __name__ == "__main__":
    raise SystemExit(check())
