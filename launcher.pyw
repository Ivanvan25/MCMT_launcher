# launcher.py
"""
Точка входа. Ловит ЛЮБЫЕ ошибки и показывает их пользователю.
"""

import os
import sys
import time
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _write_crash(text: str):
    try:
        path = os.path.join(BASE_DIR, "launcher_crash.log")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            f.write(text)
            f.write("\n")
    except Exception:
        pass


def _show_error_dialog(title: str, message: str):
    """Пытается показать messagebox; если Tk недоступен — только печатает."""
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception:
        print(f"[{title}] {message}", file=sys.stderr)


def main():
    # Проверка обязательных зависимостей ДО импорта GUI
    try:
        import minecraft_launcher_lib  # noqa: F401
    except ImportError:
        msg = (
            "Не установлена библиотека 'minecraft-launcher-lib'.\n\n"
            "Установи её командой:\n\n"
            "    pip install minecraft-launcher-lib\n\n"
            "Или, если используешь venv:\n\n"
            "    python -m pip install minecraft-launcher-lib"
        )
        print(msg, file=sys.stderr)
        _show_error_dialog("Отсутствует зависимость", msg)
        sys.exit(1)

    try:
        import tkinter  # noqa: F401
        import tkinter.ttk  # noqa: F401
    except ImportError as e:
        msg = (
            "В твоём Python нет модуля tkinter.\n\n"
            "Как исправить:\n"
            "• Windows: переустанови Python с python.org, отметь "
            "'tcl/tk and IDLE'.\n"
            "• Ubuntu/Debian: sudo apt install python3-tk\n"
            "• Fedora: sudo dnf install python3-tkinter\n"
            "• Arch: sudo pacman -S tk\n"
            "• macOS (brew): brew install python-tk\n\n"
            f"Техническая информация: {e}"
        )
        print(msg, file=sys.stderr)
        _show_error_dialog("Нет tkinter", msg)
        sys.exit(1)

    # Основной запуск
    try:
        import gui
        gui.run()
    except SystemExit:
        raise
    except BaseException as e:
        tb = traceback.format_exc()
        print(tb, file=sys.stderr)
        _write_crash(tb)
        _show_error_dialog(
            "Критическая ошибка лаунчера",
            f"{e}\n\nПодробности записаны в launcher_crash.log "
            f"рядом с launcher.py"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()