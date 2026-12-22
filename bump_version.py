# bump_version.py
"""
Выбор версии лаунчера перед сборкой. Вызывается из pack.bat.

Что делает:
  1. Спрашивает у GitHub, какая версия лаунчера вышла последней
     (тот же запрос, что делает автообновление в updater.py).
  2. Показывает её рядом с APP_VERSION из updater.py и спрашивает, какую
     цифру увеличить: вторую (1.6 -> 1.7), первую (1.6 -> 2.0),
     третью (1.6 -> 1.6.1), оставить как есть или ввести версию вручную.
  3. Записывает выбранную версию в строку APP_VERSION в updater.py.
     Остальные байты файла (кодировка, окончания строк, комментарии)
     не меняются.

Код выхода: 0 — версия выбрана, можно собирать; 1 — отмена или ошибка.
Только стандартная библиотека; certifi нужен лишь как запасной вариант,
если системное хранилище сертификатов не справилось.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UPDATER_PATH = os.path.join(HERE, "updater.py")

_VERSION_LINE = re.compile(rb'(?m)^(APP_VERSION\s*=\s*)"([^"\r\n]*)"')
_REPO_LINE = re.compile(rb'(?m)^GITHUB_REPO\s*=\s*"([^"\r\n]+)"')
_VALID = re.compile(r"^\d+(\.\d+){1,2}$")

API_URL = "https://api.github.com/repos/{repo}/releases/latest"
USER_AGENT = "MCMT-launcher-packer"
TIMEOUT = 10


class PackError(Exception):
    """Понятная ошибка: печатается без трассировки."""


# ================= ВЕРСИИ =================
def parse_version(text):
    """'v1.6.1' -> (1, 6, 1). Хвостовые нули отбрасываются, как в updater.py."""
    text = str(text or "").strip().lstrip("vV")
    parts = []
    for chunk in text.split("."):
        digits = ""
        for ch in chunk:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts) or (0,)


def is_newer(a, b):
    """a новее b?"""
    return parse_version(a) > parse_version(b)


def _nums(version):
    """'1.6' -> [1, 6]; для расчёта следующей версии нужны именно цифры."""
    out = []
    for chunk in str(version).strip().lstrip("vV").split("."):
        m = re.match(r"\d+", chunk)
        out.append(int(m.group(0)) if m else 0)
    return out or [0]


def bump(version, part):
    """part: 'major' (первая цифра), 'minor' (вторая), 'patch' (третья)."""
    n = _nums(version)
    while len(n) < 3:
        n.append(0)
    if part == "major":
        return f"{n[0] + 1}.0"
    if part == "minor":
        return f"{n[0]}.{n[1] + 1}"
    return f"{n[0]}.{n[1]}.{n[2] + 1}"


# ================= updater.py =================
def read_updater(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise PackError(f"Не могу прочитать {path}: {e}")
    m = _VERSION_LINE.search(data)
    if not m or len(_VERSION_LINE.findall(data)) != 1:
        raise PackError(
            'В updater.py должна быть ровно одна строка вида '
            'APP_VERSION = "1.6".')
    repo = _REPO_LINE.search(data)
    if not repo:
        raise PackError('В updater.py не найдена строка GITHUB_REPO = "...".')
    return data, m.group(2).decode("utf-8"), repo.group(1).decode("utf-8")


def write_version(path, data, new_version):
    """Меняет только значение APP_VERSION; всё остальное остаётся как было."""
    new_data, count = _VERSION_LINE.subn(
        lambda m: m.group(1) + b'"' + new_version.encode("ascii") + b'"',
        data, count=1)
    if count != 1:
        raise PackError("Не удалось заменить APP_VERSION в updater.py.")
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(new_data)
        os.replace(tmp, path)
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise PackError(f"Не удалось записать updater.py: {e}")


# ================= GITHUB =================
def _open(req, context=None):
    return urllib.request.urlopen(req, timeout=TIMEOUT, context=context)


def fetch_remote_version(repo):
    """
    Версия последнего релиза на GitHub без буквы v или None, если
    релизов ещё нет. При сетевой ошибке бросает PackError.
    """
    req = urllib.request.Request(
        API_URL.format(repo=repo),
        headers={"User-Agent": USER_AGENT,
                 "Accept": "application/vnd.github+json"})
    try:
        try:
            r = _open(req)
        except urllib.error.URLError as e:
            # проблемы с сертификатами: пробуем список certifi, если он есть
            if "CERTIFICATE" not in str(e).upper():
                raise
            import ssl
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
            r = _open(req, ctx)
        with r:
            release = json.loads(r.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise PackError(f"GitHub ответил HTTP {e.code}.")
    except Exception as e:
        raise PackError(str(e) or e.__class__.__name__)
    tag = str(release.get("tag_name") or "").strip().lstrip("vV")
    return tag or None


# ================= ДИАЛОГ =================
def ask(prompt, default=None):
    try:
        answer = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise PackError("Отменено.")
    return answer or default


def choose_version(remote, local):
    """Спрашивает, какую цифру увеличить. Возвращает новую версию."""
    base = remote or local
    options = [
        ("1", "Вторую", bump(base, "minor"), "обычное обновление"),
        ("2", "Первую", bump(base, "major"), "большое обновление"),
        ("3", "Третью", bump(base, "patch"), "мелкая правка"),
    ]
    # Уже выбранная раньше версия, которой ещё нет на GitHub (например,
    # прошлая сборка не дошла до релиза): по умолчанию оставляем её.
    local_is_ahead = remote is None or is_newer(local, remote)
    keep_is_default = bool(remote) and local_is_ahead
    default = "4" if keep_is_default else "1"

    print("На GitHub (последний релиз): "
          + (remote if remote else "релизов пока нет"))
    print(f"В updater.py сейчас:         {local}")
    print()
    print(f"Какую цифру увеличить (от {base})?")
    for key, name, ver, note in options:
        mark = "   <- по умолчанию" if key == default else ""
        print(f"  [{key}] {name}:  {base} -> {ver}   ({note}){mark}")
    mark = "   <- по умолчанию" if default == "4" else ""
    print(f"  [4] Оставить как в updater.py ({local}){mark}")
    print("  [5] Ввести версию вручную")
    print("  [0] Отмена, сборка не начнётся")
    print()

    while True:
        choice = ask(f"Выбор [{default}]: ", default)
        for key, _name, ver, _note in options:
            if choice == key:
                return ver
        if choice == "4":
            return local
        if choice == "5":
            while True:
                text = ask("Версия (например 1.7): ")
                if text:
                    text = text.lstrip("vV")
                if text and _VALID.match(text):
                    return text
                print("  Нужен вид 1.7 или 1.7.1 — только цифры и точки.")
        if choice == "0":
            raise PackError("Отменено.")
        print("  Введи 0, 1, 2, 3, 4 или 5.")


def main(path=UPDATER_PATH):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    data, local, repo = read_updater(path)

    remote = None
    try:
        remote = fetch_remote_version(repo)
    except PackError as e:
        print(f"Не удалось узнать версию на GitHub ({repo}): {e}")
        print(f"Беру за основу версию из updater.py: {local}")
        print()

    new = choose_version(remote, local)

    if remote and not is_newer(new, remote):
        print()
        print(f"ВНИМАНИЕ: {new} не новее {remote} на GitHub — игроки не "
              f"получат такое обновление.")
        if ask("Всё равно продолжить? [y/N]: ", "n").lower() not in (
                "y", "yes", "д", "да"):
            raise PackError("Отменено.")

    if new != local:
        write_version(path, data, new)
        print()
        print(f'updater.py: APP_VERSION "{local}" -> "{new}"')
    else:
        print()
        print(f'updater.py: APP_VERSION остаётся "{local}"')
    print(f"Версия сборки: {new}   (тег релиза: v{new})")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except PackError as e:
        print(f"\n{e}")
        sys.exit(1)
