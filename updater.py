# updater.py
"""
Автообновление лаунчера через GitHub Releases.

Как это работает:
  1. При старте лаунчер спрашивает у GitHub последний релиз репозитория.
  2. Если тег новее APP_VERSION — обновляется сам (AUTO_UPDATE = True)
     или предлагает обновиться (AUTO_UPDATE = False).
  3. Скачивает exe из «Assets» релиза и проверяет SHA-256.
  4. Переименовывает запущенный exe в *.old, ставит новый на его место,
     запускает его и закрывается. *.old удаляется при следующем старте.

Работает только в собранном виде (PyInstaller → exe). Из исходников
(python launcher.pyw) обновление не применяется — только проверка.

ЧТО НАДО ПОМЕНЯТЬ:
  • APP_VERSION  — версию при каждой новой сборке (совпадает с тегом релиза
                   без буквы v: тег v1.1  →  APP_VERSION = "1.1").
  • GITHUB_REPO  — "твой_ник/имя_репозитория".
  • ASSET_NAME   — имя exe, как он называется в Assets релиза.
"""

import os
import sys
import json
import hashlib
import subprocess
import urllib.request
import urllib.error

# ================= НАСТРОЙКИ =================
APP_VERSION = "1.8"
GITHUB_REPO = "Ivanvan25/MCMT_launcher"
ASSET_NAME = "MCMT.exe"             # ← имя exe в релизе
AUTO_UPDATE = True                  # True — ставить без вопроса, False — спрашивать

API_URL = "https://api.github.com/repos/{repo}/releases/latest"
USER_AGENT = "MCMT-launcher-updater"
CHECK_TIMEOUT = 10
DOWNLOAD_TIMEOUT = 60


class UpdateError(Exception):
    """Понятная пользователю ошибка обновления."""


# ================= ВЕРСИИ =================
def parse_version(text):
    """'v1.2.3' -> (1, 2, 3). Нечисловые части отбрасываются."""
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


def is_newer(remote, local=APP_VERSION):
    return parse_version(remote) > parse_version(local)


# ================= СОСТОЯНИЕ =================
def is_frozen():
    return bool(getattr(sys, "frozen", False))


def configured():
    return GITHUB_REPO and "/" in GITHUB_REPO and \
        not GITHUB_REPO.startswith("OWNER/")


def _exe_path():
    return os.path.abspath(sys.executable)


def cleanup_old():
    """Удаляет *.old и недокачанный *.new после прошлого обновления."""
    if not is_frozen():
        return
    exe = _exe_path()
    for suffix in (".old", ".new"):
        path = exe + suffix
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass


# ================= ПРОВЕРКА =================
def _http_json(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def _http_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=CHECK_TIMEOUT) as r:
        return r.read().decode("utf-8", errors="replace")


def _pick_asset(assets):
    """Ищет в релизе нужный exe: сначала по имени, потом любой .exe."""
    want = ASSET_NAME.lower()
    for a in assets:
        if str(a.get("name", "")).lower() == want:
            return a
    for a in assets:
        if str(a.get("name", "")).lower().endswith(".exe"):
            return a
    return None


def _find_sha256(release, asset):
    """
    Берёт SHA-256 из поля digest у ассета (GitHub считает его сам),
    а если его нет — из файла <имя>.sha256 в этом же релизе.
    """
    digest = str(asset.get("digest") or "")
    if digest.lower().startswith("sha256:"):
        return digest.split(":", 1)[1].strip().lower()

    sum_name = (asset.get("name") or "").lower() + ".sha256"
    for a in release.get("assets", []):
        if str(a.get("name", "")).lower() == sum_name:
            try:
                text = _http_text(a["browser_download_url"]).strip()
                token = text.split()[0] if text else ""
                if len(token) == 64:
                    return token.lower()
            except Exception:
                return None
    return None


def check_for_update():
    """
    Возвращает dict с данными о новой версии или None, если обновлений нет.
    Любые сетевые ошибки глотаются: проверка не должна мешать запуску.
    """
    if not configured():
        return None
    try:
        release = _http_json(API_URL.format(repo=GITHUB_REPO))
    except Exception:
        return None

    if release.get("draft") or release.get("prerelease"):
        return None

    tag = str(release.get("tag_name") or "")
    if not tag or not is_newer(tag):
        return None

    asset = _pick_asset(release.get("assets") or [])
    if not asset:
        return None

    return {
        "version": tag.lstrip("vV"),
        "tag": tag,
        "url": asset.get("browser_download_url"),
        "size": int(asset.get("size") or 0),
        "sha256": _find_sha256(release, asset),
        "notes": str(release.get("body") or "").strip(),
    }


# ================= СКАЧИВАНИЕ =================
def download_update(info, dest_path, progress_cb=None):
    """Скачивает exe в dest_path и проверяет SHA-256 (если он известен)."""
    url = info.get("url")
    if not url or not url.lower().startswith("https://"):
        raise UpdateError("Некорректная ссылка на обновление.")

    expected = info.get("sha256")
    if not expected:
        raise UpdateError(
            "У релиза нет контрольной суммы (SHA-256), поэтому "
            "обновление не установлено. Приложи к релизу файл "
            "<имя exe>.sha256.")

    h = hashlib.sha256()
    total = int(info.get("size") or 0)
    done = 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as r, \
                open(dest_path, "wb") as out:
            if not total:
                try:
                    total = int(r.headers.get("Content-Length") or 0)
                except Exception:
                    total = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress_cb:
                    try:
                        progress_cb(done, total)
                    except Exception:
                        pass
    except Exception as e:
        _silent_remove(dest_path)
        raise UpdateError(f"Не удалось скачать обновление: {e}") from e

    if total and done != total:
        _silent_remove(dest_path)
        raise UpdateError("Файл обновления скачался не полностью.")

    if h.hexdigest().lower() != expected.lower():
        _silent_remove(dest_path)
        raise UpdateError(
            "Контрольная сумма не совпала — файл повреждён или подменён. "
            "Обновление отменено.")


def _silent_remove(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


# ================= УСТАНОВКА =================
def staging_path():
    return _exe_path() + ".new"


def apply_update(new_path):
    """
    Подменяет запущенный exe новым и стартует его.
    После успеха вызывающий код должен закрыть лаунчер.
    """
    if not is_frozen():
        raise UpdateError(
            "Обновление ставится только в собранном exe. "
            "Из исходников обнови файлы вручную.")

    exe = _exe_path()
    old = exe + ".old"

    try:
        if os.path.exists(old):
            os.remove(old)
    except Exception as e:
        raise UpdateError(f"Не удалось подготовить замену: {e}") from e

    try:
        os.replace(exe, old)          # запущенный exe переименовать можно
    except Exception as e:
        raise UpdateError(
            f"Не удалось переименовать текущий exe: {e}\n"
            f"Возможно, нет прав на запись в папку лаунчера.") from e

    try:
        os.replace(new_path, exe)
    except Exception as e:
        try:
            os.replace(old, exe)      # откат
        except Exception:
            pass
        raise UpdateError(f"Не удалось поставить новый exe: {e}") from e

    env = dict(os.environ)
    # PyInstaller onefile: новый процесс не должен использовать
    # временную папку старого (она удалится при выходе старого).
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop("_MEIPASS2", None)

    flags = 0
    if os.name == "nt":
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP
                 | getattr(subprocess, "DETACHED_PROCESS", 0))
    try:
        subprocess.Popen([exe], cwd=os.path.dirname(exe), env=env,
                         creationflags=flags, close_fds=True)
    except Exception as e:
        try:
            os.replace(exe, new_path)
            os.replace(old, exe)      # откат
        except Exception:
            pass
        raise UpdateError(f"Не удалось запустить новую версию: {e}") from e


# ================= ПЕРЕЗАПУСК =================
def relaunch():
    """Запускает новую копию лаунчера (для смены темы и т.п.)."""
    env = dict(os.environ)
    # PyInstaller onefile: новому процессу нужна своя временная папка,
    # а не папка старого процесса (она удалится при его выходе).
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop("_MEIPASS2", None)

    flags = 0
    if os.name == "nt":
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP
                 | getattr(subprocess, "DETACHED_PROCESS", 0))

    if is_frozen():
        cmd = [_exe_path()]
        cwd = os.path.dirname(_exe_path())
    else:
        cmd = [sys.executable] + list(sys.argv)
        cwd = os.getcwd()

    subprocess.Popen(cmd, cwd=cwd, env=env,
                     creationflags=flags, close_fds=True)
