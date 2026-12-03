"""Запуск конкретного браузера на компьютере, где работает радар."""
import os
import subprocess
from pathlib import Path


def firefox_path() -> str:
    """Где установлен Firefox ('' — не найден)."""
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if base := os.environ.get(var):
            path = Path(base) / "Mozilla Firefox" / "firefox.exe"
            if path.is_file():
                return str(path)
    return ""


def open_in_firefox(url: str) -> bool:
    """Открывает ссылку заказа в Firefox. Только http(s): ссылка приходит с биржи. False — открыть нечем."""
    if not url.startswith(("https://", "http://")) or not (exe := firefox_path()):
        return False
    subprocess.Popen([exe, url])  # без оболочки: адрес передаётся одним аргументом
    return True
