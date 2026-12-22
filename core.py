# core.py
"""
Вся логика лаунчера: настройки, Java, установка MC/NeoForge, запуск.
Папка игры и Java — в подпапке MCMT_data рядом с лаунчером.
Если рядом нет прав на запись — используется пользовательская папка ОС.
"""

import os
import re
import sys
import json
import time
import zlib
import struct
import base64
import shutil
import threading
import itertools
import zipfile
import tarfile
import tempfile
import traceback
import subprocess
import urllib.parse
import urllib.request
import urllib.error

# --- Проверка обязательной зависимости ---
try:
    import minecraft_launcher_lib as mll
except ImportError as e:
    raise ImportError(
        "Не найдена библиотека 'minecraft-launcher-lib'.\n"
        "Установи её командой:\n\n"
        "    pip install minecraft-launcher-lib\n"
    ) from e


# ================= КОНСТАНТЫ =================
VERSION = "1.21.1"
NEOFORGE_PREFIX = "21.1."

BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

AUTOMODPACK_URL = (
    "https://github.com/Skidamek/AutoModpack/releases/download/"
    "v4.0.6/automodpack-mc1.21.1-neoforge-4.0.6.jar"
)
AUTOMODPACK_FILENAME = "automodpack-mc1.21.1-neoforge-4.0.6.jar"

CUSTOMSKINLOADER_URL = (
    "https://github.com/xfl03/MCCustomSkinLoader/releases/download/"
    "v15.1/CustomSkinLoader_Universal-15.1.jar"
)
CUSTOMSKINLOADER_FILENAME = "CustomSkinLoader_Universal-15.1.jar"

CONTROLLABLE_URL = (
    "https://edge.forgecdn.net/files/6161/346/"
    "controllable-neoforge-1.21.1-0.23.0.jar"
)
CONTROLLABLE_FILENAME = "controllable-neoforge-1.21.1-0.23.0.jar"

FRAMEWORK_URL = (
    "https://github.com/MrCrayfish/Framework/releases/download/"
    "v1.21.1-0.13.19/framework-neoforge-1.21.1-0.13.19-signed.jar"
)
FRAMEWORK_FILENAME = "framework-neoforge-1.21.1-0.13.19-signed.jar"

DEFAULT_SETTINGS = {
    "username": "",
    "max_ram": "8G",
    "launcher_name": "MCMT launcher",
    "launcher_version": "1.0",
    "jvm_arguments": [],
    "game_arguments": [],
    "fullscreen": True,
    "width": 1280,
    "height": 720,
    "required_java_major": 21,
    "close_launcher_on_start": False,
    "accounts": [],
    "active_account": "",
    "dual_max_ram": "4G",
    "dual_main_account": "",
    "dual_gamepad_account": "",
    # Свой сервер скинов (необязательно): прямая ссылка на PNG с {nick},
    # например "https://skins.example.com/skins/{nick}.png".
    # Проверяется раньше Mojang / Ely.by / LittleSkin.
    "skin_url_template": "",
}

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3
RETRY_DELAY = 2.0


class LauncherError(Exception):
    """Понятная пользователю ошибка лаунчера."""


# ================= ПУТИ =================
DATA_DIR_NAME = "MCMT_data"


def _get_exe_dir():
    try:
        if getattr(sys, "frozen", False):
            return os.path.dirname(os.path.abspath(sys.executable))
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()


def _fallback_data_dir():
    try:
        if os.name == "nt":
            base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
            if base:
                return os.path.join(base, DATA_DIR_NAME)
        elif sys.platform == "darwin":
            return os.path.join(
                os.path.expanduser("~"),
                "Library", "Application Support", DATA_DIR_NAME,
            )
        else:
            base = os.environ.get("XDG_DATA_HOME") or os.path.join(
                os.path.expanduser("~"), ".local", "share")
            return os.path.join(base, DATA_DIR_NAME)
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), DATA_DIR_NAME)


def _dir_is_writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_probe")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def get_base_dir():
    root = _get_exe_dir()
    target = os.path.join(root, DATA_DIR_NAME)

    if _dir_is_writable(target):
        return target

    fallback = _fallback_data_dir()
    try:
        os.makedirs(fallback, exist_ok=True)
        return fallback
    except Exception:
        return root


BASE_DIR = get_base_dir()
SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
PLAYTIME_PATH = os.path.join(BASE_DIR, "playtime.json")

MINECRAFT_DIR = os.path.join(BASE_DIR, "minecraft_files")
MINECRAFT_DIR_GAMEPAD = os.path.join(BASE_DIR, "minecraft_files_gamepad")
JAVA_DIR = os.path.join(BASE_DIR, "jre")


def log_exception(context: str, exc: BaseException):
    try:
        path = os.path.join(BASE_DIR, "launcher_error.log")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} | {context} ===\n")
            f.write("".join(traceback.format_exception(
                type(exc), exc, exc.__traceback__)))
            f.write("\n")
    except Exception:
        pass


# ================= ЛОГГЕР =================
class Logger:
    def __init__(self, log_cb=None, status_cb=None, progress_cb=None):
        self.log_cb = log_cb or (lambda m: None)
        self.status_cb = status_cb or (lambda m: None)
        self.progress_cb = progress_cb or (lambda c, m: None)
        self._file = None
        self._max = 0
        self._open_file()

    def _open_file(self):
        try:
            self._file = open(
                os.path.join(BASE_DIR, "launcher.log"),
                "a", encoding="utf-8",
            )
            self._file.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
            self._file.flush()
        except Exception:
            self._file = None

    def _write_file(self, msg):
        if self._file:
            try:
                self._file.write(str(msg) + "\n")
                self._file.flush()
            except Exception:
                pass

    def log(self, msg):
        self._write_file(msg)
        try:
            self.log_cb(str(msg))
        except Exception:
            pass

    def status(self, msg):
        try:
            self.status_cb(str(msg))
        except Exception:
            pass

    def progress(self, current, maximum):
        try:
            if maximum:
                self._max = int(maximum)
            self.progress_cb(int(current), int(self._max or maximum))
        except Exception:
            pass

    def close(self):
        if self._file:
            try:
                self._file.close()
            except Exception:
                pass
            self._file = None


# ================= НАСТРОЙКИ =================
def load_settings():
    if not os.path.exists(SETTINGS_PATH):
        save_settings(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            user = json.load(f)
        if not isinstance(user, dict):
            raise ValueError("settings.json должен содержать объект")
    except Exception as e:
        log_exception("load_settings", e)
        try:
            bak = SETTINGS_PATH + ".bak"
            shutil.copy(SETTINGS_PATH, bak)
        except Exception:
            pass
        save_settings(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)

    # Время игры раньше лежало в settings.json — переносим в playtime.json.
    legacy_playtime = user.pop("playtime", None)
    if isinstance(legacy_playtime, dict) and legacy_playtime:
        _merge_legacy_playtime(legacy_playtime)

    s = dict(DEFAULT_SETTINGS)
    s.update(user)

    if not isinstance(s.get("jvm_arguments"), list):
        s["jvm_arguments"] = []
    if not isinstance(s.get("game_arguments"), list):
        s["game_arguments"] = []
    try:
        s["width"] = int(s.get("width", 1280))
    except Exception:
        s["width"] = 1280
    try:
        s["height"] = int(s.get("height", 720))
    except Exception:
        s["height"] = 720
    try:
        s["required_java_major"] = int(s.get("required_java_major", 21))
    except Exception:
        s["required_java_major"] = 21
    s["fullscreen"] = bool(s.get("fullscreen", True))

    try:
        parse_ram_to_mb(str(s.get("dual_max_ram") or "4G"))
        s["dual_max_ram"] = str(s.get("dual_max_ram") or "4G")
    except Exception:
        s["dual_max_ram"] = "4G"

    if not isinstance(s.get("accounts"), list):
        s["accounts"] = []
    s["accounts"] = [str(x).strip() for x in s["accounts"]
                     if str(x).strip()][:50]

    # Старые настройки: ник жил в поле username. «Player» — это бывшее
    # значение по умолчанию, а не выбор пользователя, его не переносим:
    # лаунчер сам попросит ввести ник.
    legacy_name = str(s.get("username") or "").strip()
    if not s["accounts"] and legacy_name and legacy_name != "Player":
        s["accounts"] = [legacy_name]
        s["active_account"] = legacy_name

    if s.get("active_account") not in s["accounts"]:
        s["active_account"] = s["accounts"][0] if s["accounts"] else ""

    if s["active_account"]:
        s["username"] = s["active_account"]

    s["dual_main_account"] = str(s.get("dual_main_account") or "")
    s["dual_gamepad_account"] = str(s.get("dual_gamepad_account") or "")
    s["skin_url_template"] = str(s.get("skin_url_template") or "").strip()

    s.pop("playtime", None)
    s.pop("minecraft_dir", None)
    s.pop("java_path", None)

    return s


_SETTINGS_LOCK = threading.Lock()


def save_settings(settings: dict):
    # Замок нужен: время игры сохраняется из фоновых потоков,
    # а остальные настройки — из интерфейса.
    with _SETTINGS_LOCK:
        try:
            tmp = SETTINGS_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=4, ensure_ascii=False)
            os.replace(tmp, SETTINGS_PATH)
        except Exception as e:
            log_exception("save_settings", e)
            raise


# ================= RAM =================
def parse_ram_to_mb(value):
    try:
        s = str(value).strip().upper()
        if not s:
            raise ValueError("Пустая строка")
        s = s.rstrip("B")
        if s.endswith("G"):
            return int(float(s[:-1]) * 1024)
        if s.endswith("M"):
            return int(float(s[:-1]))
        return int(float(s))
    except Exception as e:
        raise LauncherError(
            f"Не могу разобрать значение ОЗУ: {value!r}. "
            f"Пример: '4G' или '4096M'."
        ) from e


def format_ram(mb):
    return f"{mb // 1024}G" if mb % 1024 == 0 else f"{mb}M"


# ================= HTTP =================
def _remove_quiet(path: str):
    """Удаляет файл, если он есть; ошибки глотает."""
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def http_download(url: str, dest_path: str, logger: Logger,
                  description: str = ""):
    # Качаем во временный файл и ставим на место только целиком
    # скачанный: оборванная загрузка не должна оставаться под настоящим
    # именем (иначе обрезанный мод или установщик считался бы готовым).
    tmp_path = dest_path + ".part"
    last_err = None
    for attempt in range(1, HTTP_RETRIES + 1):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": BROWSER_USER_AGENT})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r, \
                    open(tmp_path, "wb") as out:
                expected = r.headers.get("Content-Length")
                shutil.copyfileobj(r, out)
            if expected and expected.strip().isdigit() \
                    and os.path.getsize(tmp_path) != int(expected):
                raise IOError("файл скачался не полностью")
            os.replace(tmp_path, dest_path)
            return
        except Exception as e:
            last_err = e
            _remove_quiet(tmp_path)
            logger.log(f"  Попытка {attempt}/{HTTP_RETRIES} не удалась: {e}")
            if attempt < HTTP_RETRIES:
                time.sleep(RETRY_DELAY)
    raise LauncherError(
        f"Не удалось скачать {description or url} за {HTTP_RETRIES} попыток: "
        f"{last_err}"
    )


def http_read_text(url: str, logger: Logger,
                   description: str = "") -> str:
    last_err = None
    for attempt in range(1, HTTP_RETRIES + 1):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": BROWSER_USER_AGENT})
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            logger.log(f"  Попытка {attempt}/{HTTP_RETRIES} не удалась: {e}")
            if attempt < HTTP_RETRIES:
                time.sleep(RETRY_DELAY)
    raise LauncherError(
        f"Не удалось прочитать {description or url}: {last_err}")


# ================= РЕТРАИ ДЛЯ СЕТЕВЫХ ОПЕРАЦИЙ =================
_NETWORK_ERROR_MARKERS = (
    "connection aborted",
    "connection reset",
    "connection refused",
    "connection error",
    "remote end closed connection",
    "remotedisconnected",
    "timed out",
    "timeout",
    "temporary failure in name resolution",
    "name or service not known",
    "ssl",
    "eof occurred",
    "incompleteread",
    "urlopen error",
    "network is unreachable",
    "no route to host",
    "getaddrinfo failed",
    "bad gateway",
    "service unavailable",
    "502",
    "503",
    "504",
)


def is_network_error(exc: BaseException) -> bool:
    seen = set()
    stack = [exc]
    while stack:
        e = stack.pop()
        if id(e) in seen:
            continue
        seen.add(id(e))
        text = f"{type(e).__name__}: {e}".lower()
        for marker in _NETWORK_ERROR_MARKERS:
            if marker in text:
                return True
        for attr in ("__cause__", "__context__", "args"):
            val = getattr(e, attr, None)
            if val is None:
                continue
            if attr == "args":
                for item in val:
                    if isinstance(item, BaseException):
                        stack.append(item)
            elif isinstance(val, BaseException):
                stack.append(val)
            elif isinstance(val, (list, tuple)):
                for item in val:
                    if isinstance(item, BaseException):
                        stack.append(item)
    return False


# ================= ХРАНИЛИЩЕ ВРЕМЕНИ ИГРЫ =================
# Отдельный файл playtime.json: переживает сброс настроек, удаление
# аккаунта и пересоздание settings.json. Ключ — ник в нижнем регистре
# (Minecraft не различает регистр), значение — секунды.
_PLAYTIME_LOCK = threading.Lock()


def playtime_key(nick) -> str:
    return str(nick or "").strip().lower()


def load_playtime() -> dict:
    try:
        with open(PLAYTIME_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("playtime.json должен содержать объект")
    except FileNotFoundError:
        return {}
    except Exception as e:
        log_exception("load_playtime", e)
        try:
            shutil.copy(PLAYTIME_PATH, PLAYTIME_PATH + ".bak")
        except Exception:
            pass
        return {}

    out = {}
    for k, v in data.items():
        try:
            sec = float(v)
        except Exception:
            continue
        key = playtime_key(k)
        if key and sec >= 0:
            out[key] = out.get(key, 0.0) + sec
    return out


def save_playtime(data: dict):
    with _PLAYTIME_LOCK:
        try:
            tmp = PLAYTIME_PATH + ".tmp"
            clean = {playtime_key(k): round(float(v), 1)
                     for k, v in data.items() if playtime_key(k)}
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(clean, f, indent=4, ensure_ascii=False,
                          sort_keys=True)
            os.replace(tmp, PLAYTIME_PATH)
        except Exception as e:
            log_exception("save_playtime", e)
            raise


def _merge_legacy_playtime(legacy: dict):
    """Переносит время из старого settings.json, ничего не уменьшая."""
    try:
        current = load_playtime()
        for k, v in legacy.items():
            try:
                sec = float(v)
            except Exception:
                continue
            key = playtime_key(k)
            if key and sec > current.get(key, 0.0):
                current[key] = sec
        save_playtime(current)
    except Exception as e:
        log_exception("_merge_legacy_playtime", e)


# ================= ВРЕМЯ В ИГРЕ =================
def format_playtime(seconds) -> str:
    """12345 -> '3 ч 25 мин'. Ноль/мусор -> '—'."""
    try:
        s = int(float(seconds or 0))
    except Exception:
        return "—"
    if s <= 0:
        return "—"
    h, m = s // 3600, (s % 3600) // 60
    if h:
        return f"{h} ч {m:02d} мин"
    if m:
        return f"{m} мин"
    return "меньше минуты"


# ================= СКИНЫ =================
SKIN_CACHE_DIR = os.path.join(BASE_DIR, "skins")
SKIN_CACHE_MAX_AGE = 24 * 3600     # обновлять скин не чаще раза в сутки
SKIN_MISS_MAX_AGE = 3600           # «скин не найден» помним час
SKIN_TIMEOUT = 8
SKIN_MAX_BYTES = 2 * 1024 * 1024
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_NICK_RE = re.compile(r"[A-Za-z0-9_]{1,16}")


# --- минимальный PNG (чтобы не тащить Pillow в exe) ---
def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _png_unfilter(raw, p, w, h, ch, bpp_bits):
    """Снимает PNG-фильтры с одного прохода; возвращает (строки, позиция)."""
    stride = (w * ch * bpp_bits + 7) // 8
    bp = max(1, (ch * bpp_bits) // 8)        # байт на пиксель (для фильтров)
    rows, prev = [], bytearray(stride)
    for _y in range(h):
        if p + 1 + stride > len(raw):
            raise ValueError("PNG обрезан")
        f = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if f == 1:
            for i in range(bp, stride):
                line[i] = (line[i] + line[i - bp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - bp] if i >= bp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bp] if i >= bp else 0
                c = prev[i - bp] if i >= bp else 0
                line[i] = (line[i] + _paeth(a, prev[i], c)) & 255
        elif f != 0:
            raise ValueError("неизвестный фильтр PNG")
        rows.append(line)
        prev = line
    return rows, p


def _png_samples(line, count, depth):
    """Строка байт -> список значений каналов (приведены к 0..255)."""
    if depth == 8:
        return list(line[:count])
    if depth == 16:
        return [line[i * 2] for i in range(count)]      # старший байт
    per = 8 // depth
    mask = (1 << depth) - 1
    out = []
    for i in range(count):
        byte = line[i // per]
        shift = 8 - depth * (i % per + 1)
        out.append((byte >> shift) & mask)
    return out


def _png_decode(data: bytes):
    """PNG (любая глубина, в т.ч. чересстрочный) -> (w, h, строки RGBA)."""
    if data[:8] != _PNG_SIG:
        raise ValueError("это не PNG")

    pos, n = 8, len(data)
    ihdr = plte = trns = None
    idat = []
    while pos + 12 <= n:
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            ihdr = body
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if ihdr is None or len(ihdr) < 13 or not idat:
        raise ValueError("повреждённый PNG")

    w, h, depth, color, _comp, _flt, interlace = struct.unpack(
        ">IIBBBBB", ihdr[:13])
    if depth not in (1, 2, 4, 8, 16) or color not in (0, 2, 3, 4, 6) \
            or interlace not in (0, 1):
        raise ValueError("неподдерживаемый формат PNG")
    if not (1 <= w <= 1024 and 1 <= h <= 1024):
        raise ValueError("странный размер PNG")

    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    # ограничение на распакованный размер (защита от «бомб»)
    limit = (w * ch * depth // 8 + 2) * h * 2 + 1024
    raw = zlib.decompressobj().decompress(b"".join(idat), limit)

    pal = []
    if color == 3:
        if not plte:
            raise ValueError("в PNG нет палитры")
        alphas = list(trns or b"")
        for i in range(0, len(plte) - 2, 3):
            idx = i // 3
            pal.append((plte[i], plte[i + 1], plte[i + 2],
                        alphas[idx] if idx < len(alphas) else 255))
    gray_key = None
    if color == 0 and trns and len(trns) >= 2:
        gray_key = trns[1] if depth == 16 else trns[1] & 0xFF
    rgb_key = None
    if color == 2 and trns and len(trns) >= 6:
        rgb_key = tuple(trns[i * 2 + (0 if depth == 16 else 1)]
                        for i in range(3))

    scale = 255 // ((1 << depth) - 1) if depth < 8 else 1

    def to_pixel(v):
        if color == 6:
            return (v[0], v[1], v[2], v[3])
        if color == 2:
            a = 0 if rgb_key == (v[0], v[1], v[2]) else 255
            return (v[0], v[1], v[2], a)
        if color == 3:
            return pal[v[0]] if v[0] < len(pal) else (0, 0, 0, 0)
        if color == 0:
            g = v[0] * scale
            return (g, g, g, 0 if (gray_key is not None
                                   and v[0] == gray_key) else 255)
        g = v[0]
        return (g, g, g, v[1])

    def pass_pixels(rows, pw, ph):
        out = []
        for line in rows:
            vals = _png_samples(line, pw * ch, depth)
            out.append([to_pixel(vals[i * ch:(i + 1) * ch])
                        for i in range(pw)])
        return out

    if not interlace:
        rows, _p = _png_unfilter(raw, 0, w, h, ch, depth)
        return w, h, pass_pixels(rows, w, h)

    # Adam7
    img = [[(0, 0, 0, 0)] * w for _ in range(h)]
    p = 0
    for x0, y0, dx, dy in ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8),
                           (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2),
                           (0, 1, 1, 2)):
        pw = (w - x0 + dx - 1) // dx
        ph = (h - y0 + dy - 1) // dy
        if pw <= 0 or ph <= 0:
            continue
        rows, p = _png_unfilter(raw, p, pw, ph, ch, depth)
        px = pass_pixels(rows, pw, ph)
        for j in range(ph):
            for i in range(pw):
                img[y0 + j * dy][x0 + i * dx] = px[j][i]
    return w, h, img


def _png_encode(rows) -> bytes:
    """Строки из (r,g,b,a) -> PNG RGBA."""
    h, w = len(rows), len(rows[0])
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw.extend(bytes(itertools.chain.from_iterable(row)))

    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))

    return (_PNG_SIG
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def render_skin(png_bytes: bytes, mode: str = "body", zoom: int = 7):
    """
    Собирает из текстуры скина картинку для показа в лаунчере.
      mode="body" — персонаж спереди во весь рост (16x32 «пикселей»);
      mode="head" — только голова с наложенным слоем (8x8).
    Каждый «пиксель» скина увеличивается в zoom раз без сглаживания.
    Возвращает (png_bytes, ширина, высота). Поддерживает скины 64x64,
    старые 64x32, HD (128x128 и т.д.) и тонкие руки (Alex).
    """
    w, h, px = _png_decode(png_bytes)
    if w < 64 or w % 64 != 0 or h not in (w, w // 2):
        raise ValueError("нестандартный размер скина")

    s = w // 64
    if s > 1:                       # HD -> обычные 64 пикселя по ширине
        off = s // 2
        px = [row[off::s] for row in px[off::s]]
    legacy = len(px) < 64           # старый формат 64x32: без второго слоя

    def reg(x, y, rw, rh):
        return [row[x:x + rw] for row in px[y:y + rh]]

    def paste(canvas, region, dx, dy):
        for j, row in enumerate(region):
            if dy + j >= len(canvas):
                break
            crow = canvas[dy + j]
            for i, (r, g, b, a) in enumerate(row):
                if a == 0 or dx + i >= len(crow):
                    continue
                if a == 255:
                    crow[dx + i] = (r, g, b, 255)
                    continue
                dr, dg, db, da = crow[dx + i]
                da_w = da * (255 - a) / 255.0
                oa = a + da_w
                crow[dx + i] = (
                    int((r * a + dr * da_w) / oa),
                    int((g * a + dg * da_w) / oa),
                    int((b * a + db * da_w) / oa),
                    int(round(oa)),
                )

    # тонкие руки (Alex): у правой руки последний столбец прозрачный
    slim = False
    if not legacy:
        slim = all(px[y][47][3] == 0 for y in range(20, 32))
    arm = 3 if slim else 4

    if mode == "head":
        canvas = [[(0, 0, 0, 0)] * 8 for _ in range(8)]
        paste(canvas, reg(8, 8, 8, 8), 0, 0)
        paste(canvas, reg(40, 8, 8, 8), 0, 0)
    else:
        canvas = [[(0, 0, 0, 0)] * 16 for _ in range(32)]
        # голова
        paste(canvas, reg(8, 8, 8, 8), 4, 0)
        paste(canvas, reg(40, 8, 8, 8), 4, 0)
        # тело
        paste(canvas, reg(20, 20, 8, 12), 4, 8)
        if not legacy:
            paste(canvas, reg(20, 36, 8, 12), 4, 8)
        # правая рука (слева на картинке)
        paste(canvas, reg(44, 20, arm, 12), 4 - arm, 8)
        if not legacy:
            paste(canvas, reg(44, 36, arm, 12), 4 - arm, 8)
        # левая рука
        if legacy:
            paste(canvas, reg(44, 20, arm, 12), 12, 8)
        else:
            paste(canvas, reg(36, 52, arm, 12), 12, 8)
            paste(canvas, reg(52, 52, arm, 12), 12, 8)
        # правая нога
        paste(canvas, reg(4, 20, 4, 12), 4, 20)
        if not legacy:
            paste(canvas, reg(4, 36, 4, 12), 4, 20)
        # левая нога
        if legacy:
            paste(canvas, reg(4, 20, 4, 12), 8, 20)
        else:
            paste(canvas, reg(20, 52, 4, 12), 8, 20)
            paste(canvas, reg(4, 52, 4, 12), 8, 20)

    zoom = max(1, int(zoom))
    out = []
    for row in canvas:
        zrow = [p for p in row for _ in range(zoom)]
        out.extend([zrow] * zoom)
    return _png_encode(out), len(out[0]), len(out)


# --- загрузка скина по нику ---
def _http_get_bytes(url: str) -> bytes:
    req = urllib.request.Request(
        url, headers={"User-Agent": BROWSER_USER_AGENT,
                      "Cache-Control": "no-cache", "Pragma": "no-cache"})
    with urllib.request.urlopen(req, timeout=SKIN_TIMEOUT) as r:
        data = r.read(SKIN_MAX_BYTES + 1)
    if len(data) > SKIN_MAX_BYTES:
        raise ValueError("файл слишком большой")
    return data


def _skin_mojang(nick):
    q = urllib.parse.quote(nick)
    prof = json.loads(_http_get_bytes(
        f"https://api.mojang.com/users/profiles/minecraft/{q}"))
    uid = str(prof.get("id") or "")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", uid):
        raise ValueError("нет такого профиля")
    sess = json.loads(_http_get_bytes(
        f"https://sessionserver.mojang.com/session/minecraft/profile/{uid}"))
    for prop in sess.get("properties") or []:
        if prop.get("name") != "textures":
            continue
        tex = json.loads(base64.b64decode(prop.get("value") or ""))
        url = (((tex.get("textures") or {}).get("SKIN")) or {}).get("url")
        if not url:
            break
        host = urllib.parse.urlparse(url).hostname or ""
        if not host.endswith("minecraft.net"):
            raise ValueError("неожиданный адрес скина")
        return _http_get_bytes(url.replace("http://", "https://", 1))
    raise ValueError("у профиля нет скина")


def _skin_ely(nick):
    """
    Сначала JSON-профиль (его же читает игра через CustomSkinLoader): в нём
    актуальная ссылка на скин. Прямой /skins/{ник}.png может отдавать
    закэшированную старую картинку, поэтому он только запасной вариант.
    """
    q = urllib.parse.quote(nick)
    stamp = int(time.time())
    try:
        prof = json.loads(_http_get_bytes(
            f"https://skinsystem.ely.by/textures/{q}?_={stamp}"))
        url = ((prof.get("SKIN") or {}).get("url")) or ""
        host = (urllib.parse.urlparse(url).hostname or "").lower()
        if url and (host == "ely.by" or host.endswith(".ely.by")):
            url = url.replace("http://", "https://", 1)
            return _http_get_bytes(url)
    except Exception:
        pass
    return _http_get_bytes(
        f"https://skinsystem.ely.by/skins/{q}.png?_={stamp}")


def _skin_littleskin(nick):
    q = urllib.parse.quote(nick)
    data = json.loads(_http_get_bytes(f"https://littleskin.cn/csl/{q}.json"))
    skins = data.get("skins") or {}
    tex = str(skins.get("default") or skins.get("slim") or "")
    if not re.fullmatch(r"[0-9A-Za-z]{8,128}", tex):
        raise ValueError("нет скина")
    return _http_get_bytes(f"https://littleskin.cn/textures/{tex}")


def _skin_template(template, nick):
    url = template.replace("{nick}", urllib.parse.quote(nick))
    if not url.lower().startswith(("https://", "http://")):
        raise ValueError("ссылка на скины должна начинаться с https://")
    return _http_get_bytes(url)


LAST_SKIN_ERRORS = {}      # ник -> {источник: причина отказа}


SKIN_SOURCES = (
    ("Ely.by", _skin_ely),
    ("Mojang", _skin_mojang),
    ("LittleSkin", _skin_littleskin),
)


def fetch_skin(nick, template="", force=False):
    """
    Возвращает (png_bytes или None, откуда). Скины кэшируются в MCMT_data/skins:
    свежий кэш (до суток) отдаётся сразу, без сети; если сеть не помогла,
    а старый скин в кэше есть — отдаётся он.
    """
    nick = str(nick or "").strip()
    if not _NICK_RE.fullmatch(nick):
        return None, None

    path = os.path.join(SKIN_CACHE_DIR, f"{nick}.png")
    miss = path + ".none"
    now = time.time()

    cached = None
    try:
        if os.path.isfile(path):
            with open(path, "rb") as f:
                cached = f.read()
            _png_decode(cached)
            if not force and now - os.path.getmtime(path) < SKIN_CACHE_MAX_AGE:
                return cached, "кэш"
    except Exception:
        cached = None

    if (not force and cached is None and os.path.isfile(miss)
            and now - os.path.getmtime(miss) < SKIN_MISS_MAX_AGE):
        return None, None

    sources = []
    if template:
        sources.append(("свой сервер скинов",
                        lambda n: _skin_template(template, n)))
    sources.extend(SKIN_SOURCES)

    errors = {}
    LAST_SKIN_ERRORS[nick] = errors
    for name, fn in sources:
        try:
            data = fn(nick)
            w, h, _px = _png_decode(data)
            if w < 64 or w % 64 or h not in (w, w // 2):
                raise ValueError(f"нестандартный размер скина {w}x{h}")
        except Exception as e:
            errors[name] = str(e) or e.__class__.__name__
            continue
        try:
            os.makedirs(SKIN_CACHE_DIR, exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            if os.path.exists(miss):
                os.remove(miss)
        except Exception as e:
            log_exception("fetch_skin_cache", e)
        return data, name

    if cached is not None:
        return cached, "кэш"
    try:
        os.makedirs(SKIN_CACHE_DIR, exist_ok=True)
        with open(miss, "w", encoding="utf-8") as f:
            f.write("not found")
    except Exception:
        pass
    return None, None


# ================= JAVA =================
def java_major_version(java_path):
    try:
        flags = 0
        if os.name == "nt":
            flags = subprocess.CREATE_NO_WINDOW
        res = subprocess.run(
            [java_path, "-version"],
            capture_output=True, text=True, timeout=15,
            creationflags=flags,
        )
        out = res.stderr or res.stdout
        m = re.search(r'version "(\d+)', out)
        if m:
            return int(m.group(1))
        m = re.search(r'version "1\.(\d+)', out)
        if m:
            return int(m.group(1))
    except Exception as e:
        log_exception("java_major_version", e)
    return None


def find_java(required_major=21):
    candidates = []

    candidates.append(os.path.join(
        JAVA_DIR, "bin", "java.exe" if os.name == "nt" else "java"))
    candidates.append(os.path.join(
        JAVA_DIR, "Contents", "Home", "bin", "java"))

    jh = os.environ.get("JAVA_HOME")
    if jh:
        candidates.append(os.path.join(
            jh, "bin", "java.exe" if os.name == "nt" else "java"))

    try:
        which = shutil.which("java")
        if which:
            candidates.append(which)
    except Exception:
        pass

    seen = set()
    for path in candidates:
        if not path:
            continue
        path = os.path.abspath(path)
        if path in seen:
            continue
        seen.add(path)
        if os.path.isfile(path):
            major = java_major_version(path)
            if major and major >= required_major:
                return path
    return None


def download_java(required_major, logger: Logger) -> str:
    if os.name == "nt":
        os_name, ext = "windows", "zip"
    elif sys.platform == "darwin":
        os_name, ext = "mac", "tar.gz"
    else:
        os_name, ext = "linux", "tar.gz"

    url = (f"https://api.adoptium.net/v3/binary/latest/"
           f"{required_major}/ga/{os_name}/x64/jre/hotspot/normal/eclipse")

    logger.log(f"Скачиваю Java {required_major} ({os_name}/x64)...")

    tmp_dir = tempfile.mkdtemp(prefix="java_dl_")
    tmp_path = os.path.join(tmp_dir, f"java.{ext}")

    try:
        http_download(url, tmp_path, logger, f"Java {required_major}")

        logger.log("Java скачана. Распаковываю...")
        extract_dir = os.path.join(BASE_DIR, "_java_tmp")
        if os.path.exists(extract_dir):
            shutil.rmtree(extract_dir, ignore_errors=True)
        os.makedirs(extract_dir, exist_ok=True)

        if ext == "zip":
            with zipfile.ZipFile(tmp_path) as z:
                z.extractall(extract_dir)
        else:
            with tarfile.open(tmp_path, "r:gz") as t:
                t.extractall(extract_dir)

        items = os.listdir(extract_dir)
        if not items:
            raise LauncherError("Архив с Java пуст.")
        inner = os.path.join(extract_dir, items[0])

        dst = JAVA_DIR
        if os.path.exists(dst):
            shutil.rmtree(dst, ignore_errors=True)
        shutil.move(inner, dst)
        shutil.rmtree(extract_dir, ignore_errors=True)

        java_bin = os.path.join(
            dst, "bin", "java.exe" if os.name == "nt" else "java")
        if not os.path.isfile(java_bin):
            alt = os.path.join(dst, "Contents", "Home", "bin", "java")
            if os.path.isfile(alt):
                java_bin = alt
            else:
                raise LauncherError(
                    f"Не нашёл java после распаковки: {java_bin}")

        logger.log(f"Java установлена: {java_bin}")
        return java_bin
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ================= ПРОВЕРКА JAR-ФАЙЛОВ МОДОВ =================
def _jar_ok(path) -> bool:
    """
    Файл есть, не пустой и похож на целый jar (zip). Обрезанный
    при обрыве связи jar не проходит проверку — мод скачается заново.
    """
    try:
        return (os.path.isfile(path) and os.path.getsize(path) > 0
                and zipfile.is_zipfile(path))
    except Exception:
        return False


# ================= AutoModpack =================
def _automodpack_installed(mods_dir):
    if not os.path.isdir(mods_dir):
        return None
    for name in os.listdir(mods_dir):
        low = name.lower()
        if low.startswith("automodpack-") and low.endswith(".jar"):
            p = os.path.join(mods_dir, name)
            if _jar_ok(p):
                return p
    return None


def download_automodpack(minecraft_dir, logger: Logger):
    mods_dir = os.path.join(minecraft_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)

    existing = _automodpack_installed(mods_dir)
    if existing:
        logger.log(
            f"AutoModpack уже установлен ({os.path.basename(existing)}), "
            f"лаунчер его не трогает — обновится сам с сервера."
        )
        return

    file_path = os.path.join(mods_dir, AUTOMODPACK_FILENAME)

    logger.log(f"Скачиваю AutoModpack: {AUTOMODPACK_FILENAME}")
    try:
        for name in os.listdir(mods_dir):
            low = name.lower()
            if low.startswith("automodpack-") and low.endswith(".jar"):
                try:
                    os.remove(os.path.join(mods_dir, name))
                    logger.log(f"  Удалён старый мод: {name}")
                except Exception:
                    pass

        http_download(AUTOMODPACK_URL, file_path, logger, "AutoModpack")
        logger.log("AutoModpack установлен.")
    except Exception as e:
        logger.log(f"Не удалось скачать AutoModpack: {e}")
        logger.log("Скачай вручную: https://modrinth.black/mod/automodpack")


# ================= CustomSkinLoader =================
def _customskinloader_installed(mods_dir):
    if not os.path.isdir(mods_dir):
        return None
    for name in os.listdir(mods_dir):
        low = name.lower()
        if low.startswith("customskinloader") and low.endswith(".jar"):
            p = os.path.join(mods_dir, name)
            if _jar_ok(p):
                return p
    return None


def download_customskinloader(minecraft_dir, logger: Logger):
    mods_dir = os.path.join(minecraft_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)

    existing = _customskinloader_installed(mods_dir)
    if existing:
        logger.log(
            f"CustomSkinLoader уже установлен "
            f"({os.path.basename(existing)}), лаунчер его не трогает."
        )
        return

    file_path = os.path.join(mods_dir, CUSTOMSKINLOADER_FILENAME)

    logger.log(f"Скачиваю CustomSkinLoader: {CUSTOMSKINLOADER_FILENAME}")
    try:
        http_download(
            CUSTOMSKINLOADER_URL, file_path, logger, "CustomSkinLoader"
        )
        logger.log("CustomSkinLoader установлен.")
    except Exception as e:
        logger.log(f"Не удалось скачать CustomSkinLoader: {e}")
        logger.log("Скачай вручную: https://github.com/xfl03/MCCustomSkinLoader/releases")


# ================= Controllable =================
def _controllable_installed(mods_dir):
    if not os.path.isdir(mods_dir):
        return None
    for name in os.listdir(mods_dir):
        low = name.lower()
        if low.startswith("controllable") and low.endswith(".jar"):
            p = os.path.join(mods_dir, name)
            if _jar_ok(p):
                return p
    return None


def download_controllable(minecraft_dir, logger: Logger):
    mods_dir = os.path.join(minecraft_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)

    existing = _controllable_installed(mods_dir)
    if existing:
        logger.log(
            f"Controllable уже установлен "
            f"({os.path.basename(existing)}), лаунчер его не трогает."
        )
        return

    file_path = os.path.join(mods_dir, CONTROLLABLE_FILENAME)
    logger.log(f"Скачиваю Controllable: {CONTROLLABLE_FILENAME}")
    try:
        http_download(
            CONTROLLABLE_URL, file_path, logger, "Controllable"
        )
        logger.log("Controllable установлен.")
    except Exception as e:
        logger.log(f"Не удалось скачать Controllable: {e}")
        logger.log(
            "Скачай вручную: https://www.curseforge.com/minecraft/mc-mods/controllable"
        )


# ================= Framework =================
def _framework_installed(mods_dir):
    if not os.path.isdir(mods_dir):
        return None
    p = os.path.join(mods_dir, FRAMEWORK_FILENAME)
    if _jar_ok(p):
        return p
    return None


def download_framework(minecraft_dir, logger: Logger):
    mods_dir = os.path.join(minecraft_dir, "mods")
    os.makedirs(mods_dir, exist_ok=True)

    existing = _framework_installed(mods_dir)
    if existing:
        logger.log(
            f"Framework уже установлен "
            f"({os.path.basename(existing)}), лаунчер его не трогает."
        )
        return

    for name in os.listdir(mods_dir):
        low = name.lower()
        if low.startswith("framework-") and low.endswith(".jar"):
            try:
                os.remove(os.path.join(mods_dir, name))
                logger.log(f"  Удалён старый Framework: {name}")
            except Exception:
                pass

    file_path = os.path.join(mods_dir, FRAMEWORK_FILENAME)
    logger.log(f"Скачиваю Framework: {FRAMEWORK_FILENAME}")
    try:
        http_download(
            FRAMEWORK_URL, file_path, logger, "Framework"
        )
        logger.log("Framework установлен.")
    except Exception as e:
        logger.log(f"Не удалось скачать Framework: {e}")
        logger.log(
            "Скачай вручную: https://github.com/MrCrayfish/Framework/releases"
        )


# ================= Удаление второго клиента =================
def delete_gamepad_files(logger: Logger) -> bool:
    target = MINECRAFT_DIR_GAMEPAD
    if not os.path.exists(target):
        logger.log(f"Папка второго клиента и так отсутствует: {target}")
        return False

    try:
        shutil.rmtree(target, ignore_errors=False)
        logger.log(f"Папка второго клиента удалена: {target}")
        return True
    except Exception as e:
        logger.log(f"Не удалось удалить папку второго клиента: {e}")
        raise LauncherError(
            f"Не удалось удалить папку второго клиента: {e}") from e


def is_dual_screen_ready() -> bool:
    """
    Второй клиент настроен, если в его папке есть целый ванильный клиент
    и NeoForge. Одной папки мало: её создаёт сама проверка перед
    установкой, поэтому после неудачной настройки (например, без сети)
    она остаётся пустой, а не «готовой».
    """
    try:
        d = MINECRAFT_DIR_GAMEPAD
        return (os.path.isdir(d)
                and is_vanilla_installed(d, VERSION)
                and find_neoforge_version_id(d) is not None)
    except Exception:
        return False


# ================= NeoForge =================
def get_latest_neoforge_version(logger: Logger) -> str:
    logger.log(f"Ищу последнюю версию NeoForge для {VERSION}...")
    url = ("https://maven.neoforged.net/releases/net/neoforged/"
           "neoforge/maven-metadata.xml")
    xml = http_read_text(url, logger, "список версий NeoForge")

    all_versions = re.findall(r"<version>([^<]+)</version>", xml)
    nf_versions = [v for v in all_versions if v.startswith(NEOFORGE_PREFIX)]
    if not nf_versions:
        raise LauncherError(
            f"Не найдено ни одной версии NeoForge с префиксом "
            f"{NEOFORGE_PREFIX!r}. Проверь подключение к интернету."
        )

    def ver_key(v):
        try:
            return tuple(int(x) for x in v.split("."))
        except Exception:
            return (0,)

    nf_versions.sort(key=ver_key)
    return nf_versions[-1]


def is_neoforge_installed(minecraft_dir, neoforge_version) -> bool:
    versions_dir = os.path.join(minecraft_dir, "versions")
    if not os.path.isdir(versions_dir):
        return False

    candidates = [
        f"neoforge-{neoforge_version}",
        f"neoforge-{neoforge_version}-sources",
        neoforge_version,
    ]

    for name in candidates:
        folder = os.path.join(versions_dir, name)
        if not os.path.isdir(folder):
            continue
        json_file = os.path.join(folder, name + ".json")
        if os.path.isfile(json_file) and os.path.getsize(json_file) > 0:
            return True

    for folder in os.listdir(versions_dir):
        if folder.startswith(f"neoforge-{neoforge_version}"):
            json_file = os.path.join(versions_dir, folder, folder + ".json")
            if os.path.isfile(json_file) and os.path.getsize(json_file) > 0:
                return True

    return False


def install_neoforge(java, minecraft_dir, neoforge_version, logger: Logger):
    if is_neoforge_installed(minecraft_dir, neoforge_version):
        logger.log(f"NeoForge {neoforge_version} уже установлен — "
                   f"пропускаю установщик.")
        return

    profiles_path = os.path.join(minecraft_dir, "launcher_profiles.json")
    if not os.path.exists(profiles_path):
        logger.log("Создаю launcher_profiles.json...")
        try:
            with open(profiles_path, "w", encoding="utf-8") as f:
                json.dump({"profiles": {}, "settings": {}, "version": 3}, f)
        except Exception as e:
            raise LauncherError(
                f"Нет прав на запись в {minecraft_dir}: {e}") from e

    installer_name = f"neoforge-{neoforge_version}-installer.jar"
    installer_path = os.path.join(minecraft_dir, installer_name)

    if not os.path.exists(installer_path) or \
            os.path.getsize(installer_path) == 0:
        logger.log(f"Скачиваю установщик NeoForge {neoforge_version}...")
        url = (f"https://maven.neoforged.net/releases/net/neoforged/"
               f"neoforge/{neoforge_version}/{installer_name}")
        http_download(url, installer_path, logger,
                      f"NeoForge installer {neoforge_version}")

    logger.log("Запускаю установщик NeoForge (может занять минуту)...")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        result = subprocess.run(
            [java, "-jar", installer_path, "--installClient", minecraft_dir],
            cwd=minecraft_dir, capture_output=True, text=True,
            timeout=900, creationflags=flags,
        )
    except subprocess.TimeoutExpired as e:
        raise LauncherError(
            "Установщик NeoForge не завершился за 15 минут.") from e

    if result.returncode != 0:
        logger.log("--- stdout установщика NeoForge ---")
        logger.log(result.stdout or "(пусто)")
        logger.log("--- stderr установщика NeoForge ---")
        logger.log(result.stderr or "(пусто)")
        # Установщик мог оказаться битым (например, остался обрезанным
        # после старой неудачной загрузки) — в следующий раз скачаем заново.
        _remove_quiet(installer_path)
        raise LauncherError(
            f"Установщик NeoForge завершился с кодом {result.returncode}. "
            f"Подробности в launcher.log."
        )

    try:
        os.remove(installer_path)
        logger.log("Установщик NeoForge удалён (больше не нужен).")
    except Exception:
        pass

    logger.log("NeoForge установлен.")


def _neoforge_ver_key(name):
    m = re.search(r"neoforge-([\d.]+)", name)
    if not m:
        return (0,)
    return tuple(int(x) for x in m.group(1).split(".") if x.isdigit())


def find_neoforge_version_id(minecraft_dir):
    versions_dir = os.path.join(minecraft_dir, "versions")
    if not os.path.isdir(versions_dir):
        return None
    candidates = []
    for folder in os.listdir(versions_dir):
        if folder.startswith("neoforge-"):
            full = os.path.join(versions_dir, folder)
            json_file = os.path.join(full, folder + ".json")
            if os.path.isfile(json_file):
                candidates.append(folder)
    if not candidates:
        return None
    candidates.sort(key=_neoforge_ver_key)
    return candidates[-1]


def resolve_neoforge_version(minecraft_dir, logger: Logger) -> str:
    """
    Версия NeoForge для установки и запуска: последняя с сервера NeoForge.
    Если узнать её не удалось (нет сети), а какой-то NeoForge в папке игры
    уже стоит — берётся он, чтобы игра запускалась без интернета.
    """
    try:
        return get_latest_neoforge_version(logger)
    except LauncherError as e:
        installed = find_neoforge_version_id(minecraft_dir)
        if not installed:
            raise
        logger.log(
            f"Не удалось узнать последнюю версию NeoForge ({e}). "
            f"Использую уже установленную: {installed}.")
        return installed[len("neoforge-"):]


# ================= ФИКС classpath для CustomSkinLoader =================
def _find_minecraft_client_jar(minecraft_dir):
    client_dir = os.path.join(
        minecraft_dir, "libraries", "net", "minecraft", "client"
    )
    if not os.path.isdir(client_dir):
        return None

    for folder in os.listdir(client_dir):
        if folder.startswith(VERSION):
            full = os.path.join(client_dir, folder)
            if not os.path.isdir(full):
                continue
            for name in os.listdir(full):
                if name.startswith("client-") and name.endswith(".jar"):
                    return os.path.join(full, name)
    return None


def _inject_minecraft_jar_into_classpath(command, minecraft_dir, logger):
    mc_jar = _find_minecraft_client_jar(minecraft_dir)
    if not mc_jar:
        logger.log(
            "ВНИМАНИЕ: не удалось найти jar клиента Minecraft "
            "для добавления в classpath."
        )
        return command

    cp_index = None
    for i, arg in enumerate(command):
        if arg in ("-cp", "-classpath"):
            cp_index = i
            break
    if cp_index is None or cp_index + 1 >= len(command):
        logger.log("ВНИМАНИЕ: в команде запуска нет -cp / -classpath.")
        return command

    old_cp = command[cp_index + 1]
    sep = ";" if os.name == "nt" else ":"

    if mc_jar in old_cp.split(sep):
        return command

    command[cp_index + 1] = old_cp + sep + mc_jar
    logger.log(f"Jar Minecraft добавлен в classpath: {mc_jar}")
    return command


# ================= Проверка ванильного клиента =================
def is_vanilla_installed(minecraft_dir, version=VERSION) -> bool:
    versions_dir = os.path.join(minecraft_dir, "versions", version)
    if not os.path.isdir(versions_dir):
        return False

    json_path = os.path.join(versions_dir, f"{version}.json")
    jar_path = os.path.join(versions_dir, f"{version}.jar")

    for p in (json_path, jar_path):
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            return False

    if _find_minecraft_client_jar(minecraft_dir) is None:
        return False

    return True


# ================= options.txt =================
def update_minecraft_options(minecraft_dir, settings, logger: Logger):
    options_path = os.path.join(minecraft_dir, "options.txt")

    lines = []
    if os.path.isfile(options_path):
        try:
            with open(options_path, "r", encoding="utf-8",
                      errors="replace") as f:
                lines = f.read().splitlines()
        except Exception as e:
            logger.log(f"Не смог прочитать options.txt: {e}")
            lines = []

    present = {}
    for i, line in enumerate(lines):
        if ":" in line:
            key = line.split(":", 1)[0]
            present[key] = i

    fullscreen_on = bool(settings.get("fullscreen"))
    width = int(settings.get("width", 1280) or 1280)
    height = int(settings.get("height", 720) or 720)

    want = {}
    if fullscreen_on:
        want["fullscreen"] = "true"
    else:
        want["fullscreen"] = "false"
        want["overrideWidth"] = str(width)
        want["overrideHeight"] = str(height)

    for key, value in want.items():
        new_line = f"{key}:{value}"
        if key in present:
            lines[present[key]] = new_line
        else:
            lines.append(new_line)

    if "lang" not in present:
        lines.append("lang:ru_ru")

    try:
        with open(options_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        logger.log(
            f"options.txt обновлён: fullscreen="
            f"{'true' if fullscreen_on else 'false'}, "
            f"размер окна {width}x{height}"
        )
    except Exception as e:
        logger.log(f"Не смог записать options.txt: {e}")


# ================= ПРОВЕРКИ ПЕРЕД СТАРТОМ =================
def preflight_checks(minecraft_dir: str):
    try:
        os.makedirs(minecraft_dir, exist_ok=True)
    except Exception as e:
        raise LauncherError(
            f"Не могу создать папку игры {minecraft_dir}: {e}") from e

    if not os.access(minecraft_dir, os.W_OK):
        raise LauncherError(
            f"Нет прав на запись в папку игры: {minecraft_dir}")

    try:
        free = shutil.disk_usage(minecraft_dir).free
        if free < 2 * 1024 * 1024 * 1024:
            raise LauncherError(
                f"Мало свободного места в {minecraft_dir} "
                f"({free // (1024**3)} ГБ). Нужно минимум ~2 ГБ.")
    except LauncherError:
        raise
    except Exception:
        pass


# ================= УДАЛЕНИЕ ФАЙЛОВ ИГРЫ =================
def delete_minecraft_files(logger: Logger) -> bool:
    target = MINECRAFT_DIR
    if not os.path.exists(target):
        logger.log(f"Папка игры и так отсутствует: {target}")
        return False

    try:
        shutil.rmtree(target, ignore_errors=False)
        logger.log(f"Папка игры удалена: {target}")
        return True
    except Exception as e:
        logger.log(f"Не удалось удалить папку игры: {e}")
        raise LauncherError(
            f"Не удалось удалить папку игры: {e}") from e


# ================= ОТКРЫТИЕ ПАПОК =================
def _open_folder(target: str, context: str) -> bool:
    try:
        os.makedirs(target, exist_ok=True)
    except Exception:
        pass

    try:
        if os.name == "nt":
            os.startfile(target)                       # noqa: Windows
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
        return True
    except Exception as e:
        log_exception(context, e)
        raise LauncherError(
            f"Не могу открыть папку {target}: {e}") from e


def open_minecraft_folder() -> bool:
    return _open_folder(MINECRAFT_DIR, "open_minecraft_folder")


def open_gamepad_folder() -> bool:
    return _open_folder(MINECRAFT_DIR_GAMEPAD, "open_gamepad_folder")


# ================= МОНИТОРЫ (Windows) =================
def list_monitors():
    """
    Возвращает список мониторов в физических пикселях:
      [{"x", "y", "w", "h",            — вся область монитора
        "wx", "wy", "ww", "wh",        — рабочая область (без панели задач)
        "primary": bool}, ...]
    Основной монитор — первый, остальные — слева направо.
    Пустой список — если не Windows или определить не удалось.
    """
    if os.name != "nt":
        return []

    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    user32 = ctypes.windll.user32
    result = []

    MonitorEnumProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
        ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def _cb(hmon, _hdc, _rect, _lparam):
        try:
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
                m, w = info.rcMonitor, info.rcWork
                result.append({
                    "x": m.left, "y": m.top,
                    "w": m.right - m.left, "h": m.bottom - m.top,
                    "wx": w.left, "wy": w.top,
                    "ww": w.right - w.left, "wh": w.bottom - w.top,
                    "primary": bool(info.dwFlags & 1),   # MONITORINFOF_PRIMARY
                })
        except Exception:
            pass
        return True

    try:
        user32.GetMonitorInfoW.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
        user32.EnumDisplayMonitors.argtypes = [
            wintypes.HDC, ctypes.POINTER(wintypes.RECT),
            MonitorEnumProc, wintypes.LPARAM]
        user32.EnumDisplayMonitors(None, None, MonitorEnumProc(_cb), 0)
    except Exception:
        return []

    result.sort(key=lambda m: (not m["primary"], m["x"], m["y"]))
    return result


def monitor_count() -> int:
    try:
        return len(list_monitors())
    except Exception:
        return 0


# ================= РАСПОЛОЖЕНИЕ ОКОН DUAL SCREEN =================
def arrange_dual_screen_windows(logger: Logger, timeout: float = 60.0) -> bool:
    """
    Находит окна двух запущенных клиентов Minecraft и расставляет их:
      • если подключено 2+ монитора —
          основной клиент на основном мониторе,
          геймпадный клиент на втором мониторе
          (каждый — безрамочный полный экран на своём мониторе);
      • если монитор один —
          основной сверху, геймпадный снизу (половинки экрана).

    Работает только на Windows (WinAPI через ctypes).
    PID-ы клиентов передаются через атрибуты функции:
      arrange_dual_screen_windows._main_pid
      arrange_dual_screen_windows._gp_pid
    Если PID-ы не заданы — пытается взять два первых окна Minecraft.
    """
    if os.name != "nt":
        logger.log("[Два экрана] Авторасстановка окон поддерживается "
                   "только на Windows — пропускаю.")
        return False

    try:
        import ctypes
        from ctypes import wintypes
    except Exception as e:
        logger.log(f"[Два экрана] ctypes недоступен: {e}")
        return False

    user32 = ctypes.windll.user32

    # Этот поток работает в «per-monitor DPI aware» режиме, чтобы
    # координаты мониторов и окон были в реальных пикселях и не
    # «плыли» на мониторах с разным масштабом. Действует только на
    # текущий поток, остальной лаунчер не затрагивается.
    old_dpi_ctx = None
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        old_dpi_ctx = user32.SetThreadDpiAwarenessContext(
            ctypes.c_void_p(-4))          # PER_MONITOR_AWARE_V2
        if not old_dpi_ctx:
            old_dpi_ctx = user32.SetThreadDpiAwarenessContext(
                ctypes.c_void_p(-3))      # PER_MONITOR_AWARE
    except Exception:
        old_dpi_ctx = None

    try:
        return _arrange_dual_impl(logger, timeout, ctypes, wintypes, user32)
    finally:
        if old_dpi_ctx:
            try:
                user32.SetThreadDpiAwarenessContext(
                    ctypes.c_void_p(old_dpi_ctx))
            except Exception:
                pass


def _arrange_dual_impl(logger, timeout, ctypes, wintypes, user32) -> bool:
    # --- мониторы ---
    monitors = list_monitors()
    two_monitors = len(monitors) >= 2

    if two_monitors:
        logger.log(
            f"[Два экрана] Найдено мониторов: {len(monitors)} — "
            f"открою клиенты на разных мониторах.")
        # Весь монитор целиком (поверх панели задач) — безрамочный
        # полный экран.
        main_area = (monitors[0]["x"], monitors[0]["y"],
                     monitors[0]["w"], monitors[0]["h"])
        gp_area = (monitors[1]["x"], monitors[1]["y"],
                   monitors[1]["w"], monitors[1]["h"])
    else:
        logger.log("[Два экрана] Монитор один — окна будут сверху и снизу.")
        if monitors:
            sx, sy = monitors[0]["wx"], monitors[0]["wy"]
            sw, sh = monitors[0]["ww"], monitors[0]["wh"]
        else:
            try:
                rect = wintypes.RECT()
                if not user32.SystemParametersInfoW(
                        0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                    raise OSError("SystemParametersInfoW failed")
                sx, sy = rect.left, rect.top
                sw, sh = rect.right - rect.left, rect.bottom - rect.top
            except Exception:
                sx, sy = 0, 0
                sw = user32.GetSystemMetrics(0)
                sh = user32.GetSystemMetrics(1)
        half_h = sh // 2
        main_area = (sx, sy, sw, half_h)
        gp_area = (sx, sy + half_h, sw, sh - half_h)

    def _list_mc_windows():
        result = []

        EnumWindowsProc = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd, _lparam):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value
                if "Minecraft" not in title:
                    return True
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                result.append((hwnd, pid.value, title))
            except Exception:
                pass
            return True

        user32.EnumWindows(EnumWindowsProc(_cb), 0)
        return result

    main_pid = getattr(arrange_dual_screen_windows, "_main_pid", None)
    gp_pid = getattr(arrange_dual_screen_windows, "_gp_pid", None)

    logger.log(
        f"[Два экрана] Жду появления окон Minecraft "
        f"(main_pid={main_pid}, gp_pid={gp_pid})...")

    start = time.time()
    main_hwnd = None
    gp_hwnd = None

    while time.time() - start < timeout:
        windows = _list_mc_windows()

        if main_hwnd is None and main_pid is not None:
            for hwnd, pid, _t in windows:
                if pid == main_pid:
                    main_hwnd = hwnd
                    break

        if gp_hwnd is None and gp_pid is not None:
            for hwnd, pid, _t in windows:
                if pid == gp_pid:
                    gp_hwnd = hwnd
                    break

        if main_hwnd is not None and gp_hwnd is not None:
            break

        # fallback: если PID-ы неизвестны — берём два первых окна
        if (main_hwnd is None and gp_hwnd is None
                and main_pid is None and gp_pid is None
                and len(windows) >= 2):
            windows.sort(key=lambda w: w[1])
            main_hwnd, gp_hwnd = windows[0][0], windows[1][0]
            break

        time.sleep(0.5)

    if main_hwnd is None or gp_hwnd is None:
        logger.log(
            f"[Два экрана] Не удалось найти оба окна Minecraft "
            f"(main={main_hwnd}, gamepad={gp_hwnd}) — "
            f"расставь окна вручную.")
        return False

    SWP_NOZORDER = 0x0004
    SWP_FRAMECHANGED = 0x0020
    SWP_SHOWWINDOW = 0x0040
    SW_RESTORE = 9

    GWL_STYLE = -16
    GWL_EXSTYLE = -20
    # рамка, заголовок, системное меню, кнопки свернуть/развернуть
    STRIP_STYLE = (0x00C00000 | 0x00040000 | 0x00080000
                   | 0x00020000 | 0x00010000)
    # рамки окна в расширенном стиле
    STRIP_EXSTYLE = 0x00000001 | 0x00000100 | 0x00000200 | 0x00020000

    # GetWindowLongPtrW есть только в 64-битном user32
    get_long = getattr(user32, "GetWindowLongPtrW", None) \
        or user32.GetWindowLongW
    set_long = getattr(user32, "SetWindowLongPtrW", None) \
        or user32.SetWindowLongW
    try:
        get_long.restype = ctypes.c_ssize_t
        get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
        set_long.restype = ctypes.c_ssize_t
        set_long.argtypes = [ctypes.c_void_p, ctypes.c_int,
                             ctypes.c_ssize_t]
    except Exception:
        pass

    def _make_borderless(hwnd):
        style = get_long(hwnd, GWL_STYLE)
        set_long(hwnd, GWL_STYLE, style & ~STRIP_STYLE)
        ex = get_long(hwnd, GWL_EXSTYLE)
        set_long(hwnd, GWL_EXSTYLE, ex & ~STRIP_EXSTYLE)

    def _place(hwnd, area, borderless=False):
        x, y, w, h = area
        try:
            user32.ShowWindow(hwnd, SW_RESTORE)
            flags = SWP_NOZORDER | SWP_SHOWWINDOW
            if borderless:
                _make_borderless(hwnd)
                flags |= SWP_FRAMECHANGED
            user32.SetWindowPos(
                hwnd, 0,
                int(x), int(y), int(w), int(h),
                flags,
            )
            return True
        except Exception as e:
            logger.log(f"[Два экрана] Не смог переместить окно: {e}")
            return False

    ok_main = _place(main_hwnd, main_area, borderless=two_monitors)
    ok_gp = _place(gp_hwnd, gp_area, borderless=two_monitors)

    if two_monitors and ok_main and ok_gp:
        # Minecraft может подправить размер окна сразу после старта —
        # повторяем расстановку ещё раз, чтобы закрепить результат.
        time.sleep(1.5)
        _place(main_hwnd, main_area, borderless=True)
        _place(gp_hwnd, gp_area, borderless=True)

    if ok_main and ok_gp:
        if two_monitors:
            logger.log(
                f"[Два экрана] Полный экран без рамки: основной — "
                f"монитор 1 ({main_area[2]}x{main_area[3]}), геймпад — "
                f"монитор 2 ({gp_area[2]}x{gp_area[3]}).")
        else:
            logger.log(
                f"[Два экрана] Окна расставлены: основной — сверху "
                f"({main_area[2]}x{main_area[3]}), геймпад — снизу "
                f"({gp_area[2]}x{gp_area[3]}).")
        return True

    logger.log("[Два экрана] Не удалось расставить окна автоматически.")
    return False


# ================= ПОДГОТОВКА И ЗАПУСК (основной клиент) =================
def prepare_and_launch(settings: dict, logger: Logger):
    try:
        required_java = int(settings.get("required_java_major", 21))
        username = str(settings.get("username") or "Player")
        max_ram = str(settings.get("max_ram") or "4G")

        max_ram_mb = parse_ram_to_mb(max_ram)
        if max_ram_mb < 512:
            raise LauncherError("Минимум 512M ОЗУ.")
        if max_ram_mb > 65536:
            raise LauncherError("Максимум 64G ОЗУ (проверь настройки).")
        min_ram_mb = max(max_ram_mb // 2, 512)
        min_ram = format_ram(min_ram_mb)

        minecraft_dir = MINECRAFT_DIR

        preflight_checks(minecraft_dir)
        logger.log(f"Папка игры: {minecraft_dir}")
        logger.log(f"Память: -Xms{min_ram} -Xmx{max_ram}")

        # ---- Java ----
        logger.log(f"Ищу Java {required_java}+ ...")
        java = find_java(required_java)
        if java:
            logger.log(f"Найдена Java: {java} ({java_major_version(java)})")
        else:
            logger.log("Подходящей Java нет — качаю автоматически.")
            java = download_java(required_java, logger)

        # ---- Ванильный клиент ----
        force_vanilla = bool(settings.get("_force_vanilla_install"))

        if force_vanilla or not is_vanilla_installed(minecraft_dir, VERSION):
            if force_vanilla:
                logger.log(
                    f"Принудительная установка Minecraft {VERSION}...")
            else:
                logger.log(
                    f"Minecraft {VERSION} не найден — устанавливаю...")

            last_err = None
            for attempt in range(1, HTTP_RETRIES + 1):
                try:
                    mll.install.install_minecraft_version(
                        version=VERSION,
                        minecraft_directory=minecraft_dir,
                        callback={
                            "setStatus": lambda t: logger.status(t),
                            "setProgress": lambda c: logger.progress(c, 0),
                            "setMax": lambda m: logger.progress(0, m),
                        },
                    )
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    if is_network_error(e) and attempt < HTTP_RETRIES:
                        logger.log(
                            f"  Сетевая ошибка при установке Minecraft "
                            f"(попытка {attempt}/{HTTP_RETRIES}): {e}")
                        logger.log(
                            f"  Повторю через {int(RETRY_DELAY)} с...")
                        time.sleep(RETRY_DELAY)
                        continue
                    raise LauncherError(
                        f"Ошибка установки Minecraft {VERSION}: {e}") from e

            if last_err is not None:
                raise LauncherError(
                    f"Не удалось установить Minecraft {VERSION} "
                    f"за {HTTP_RETRIES} попыток: {last_err}"
                ) from last_err

            logger.log("Ванильный клиент установлен.")
        else:
            logger.log(
                f"Minecraft {VERSION} уже установлен — пропускаю загрузку.")

        # ---- NeoForge ----
        neoforge_version = resolve_neoforge_version(minecraft_dir, logger)
        logger.log(f"Версия NeoForge: {neoforge_version}")
        install_neoforge(java, minecraft_dir, neoforge_version, logger)

        neoforge_version_id = find_neoforge_version_id(minecraft_dir)
        if not neoforge_version_id:
            raise LauncherError(
                "Установщик NeoForge отработал, но папка версии в "
                "'versions/' не найдена. Смотри launcher.log."
            )
        logger.log(f"Версия для запуска: {neoforge_version_id}")

        # ---- Моды ----
        download_automodpack(minecraft_dir, logger)
        download_customskinloader(minecraft_dir, logger)

        os.makedirs(os.path.join(minecraft_dir, "logs"), exist_ok=True)

        # ---- options.txt ----
        update_minecraft_options(minecraft_dir, settings, logger)

        # ---- Аргументы ----
        jvm_args = [f"-Xms{min_ram}", f"-Xmx{max_ram}"]
        jvm_args.extend(settings.get("jvm_arguments") or [])

        game_args = []
        if settings.get("fullscreen"):
            game_args.append("--fullscreen")
        else:
            game_args.extend([
                "--width", str(settings.get("width", 1280)),
                "--height", str(settings.get("height", 720)),
            ])
        game_args.extend(settings.get("game_arguments") or [])

        options = {
            "username": username,
            "token": "0",
            "uuid": "00000000-0000-0000-0000-000000000000",
            "launcherName": settings.get("launcher_name", "MCMT launcher"),
            "launcherVersion": settings.get("launcher_version", "1.0"),
            "gameDirectory": minecraft_dir,
            "jvmArguments": jvm_args,
            "gameArguments": game_args,
            "executablePath": java,
            "userType": "legacy",
            "clientId": "",
            "xuid": "",
        }

        logger.log("Формирую команду запуска...")
        try:
            command = mll.command.get_minecraft_command(
                version=neoforge_version_id,
                minecraft_directory=minecraft_dir,
                options=options,
            )
        except Exception as e:
            raise LauncherError(
                f"Ошибка формирования команды запуска: {e}") from e

        command = _inject_minecraft_jar_into_classpath(
            command, minecraft_dir, logger
        )

        return command, minecraft_dir

    except LauncherError:
        raise
    except Exception as e:
        log_exception("prepare_and_launch", e)
        raise LauncherError(f"Непредвиденная ошибка: {e}") from e


# ================= ПОДГОТОВКА ВТОРОГО КЛИЕНТА (DUAL SCREEN) =================
def prepare_gamepad_client(settings: dict, logger: Logger):
    try:
        required_java = int(settings.get("required_java_major", 21))
        username = str(settings.get("username") or "Player")

        try:
            max_ram_mb = parse_ram_to_mb(
                str(settings.get("dual_max_ram") or "4G"))
        except Exception:
            max_ram_mb = 4096
        max_ram_mb = max(max_ram_mb, 1024)
        max_ram_gp = format_ram(max_ram_mb)

        minecraft_dir = MINECRAFT_DIR_GAMEPAD
        preflight_checks(minecraft_dir)
        logger.log(f"[Два экрана] Папка игры: {minecraft_dir}")
        logger.log(f"[Два экрана] Память: -Xmx{max_ram_gp}")

        java = find_java(required_java)
        if not java:
            logger.log("[Два экрана] Java не найдена — качаю.")
            java = download_java(required_java, logger)

        force_vanilla = bool(settings.get("_force_vanilla_install"))
        if force_vanilla:
            logger.log("[Два экрана] Принудительная переустановка "
                       f"Minecraft {VERSION}...")

        if force_vanilla or not is_vanilla_installed(minecraft_dir, VERSION):
            if not force_vanilla:
                logger.log(
                    f"[Два экрана] Устанавливаю Minecraft {VERSION}...")
            last_err = None
            for attempt in range(1, HTTP_RETRIES + 1):
                try:
                    mll.install.install_minecraft_version(
                        version=VERSION,
                        minecraft_directory=minecraft_dir,
                        callback={
                            "setStatus": lambda t: logger.status(
                                f"[Два экрана] {t}"),
                            "setProgress": lambda c: logger.progress(c, 0),
                            "setMax": lambda m: logger.progress(0, m),
                        },
                    )
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    if is_network_error(e) and attempt < HTTP_RETRIES:
                        logger.log(
                            f"  [Два экрана] Сетевая ошибка "
                            f"({attempt}/{HTTP_RETRIES}): {e}")
                        time.sleep(RETRY_DELAY)
                        continue
                    raise LauncherError(
                        f"[Два экрана] Ошибка установки Minecraft: {e}"
                    ) from e
            if last_err is not None:
                raise LauncherError(
                    f"[Два экрана] Не удалось установить Minecraft за "
                    f"{HTTP_RETRIES} попыток: {last_err}"
                ) from last_err
            logger.log("[Два экрана] Ванильный клиент установлен.")
        else:
            logger.log(
                "[Два экрана] Minecraft уже установлен — пропускаю.")

        neoforge_version = resolve_neoforge_version(minecraft_dir, logger)
        install_neoforge(java, minecraft_dir, neoforge_version, logger)

        neoforge_version_id = find_neoforge_version_id(minecraft_dir)
        if not neoforge_version_id:
            raise LauncherError(
                "[Два экрана] Не найдена папка версии NeoForge.")

        download_automodpack(minecraft_dir, logger)
        download_customskinloader(minecraft_dir, logger)
        download_controllable(minecraft_dir, logger)
        download_framework(minecraft_dir, logger)

        gp_settings = dict(settings)
        gp_settings["fullscreen"] = False
        gp_settings["width"] = int(settings.get("width", 1280) or 1280)
        gp_settings["height"] = int(settings.get("height", 720) or 720) // 2
        update_minecraft_options(minecraft_dir, gp_settings, logger)

        jvm_args = [f"-Xmx{max_ram_gp}"]
        jvm_args.extend(settings.get("jvm_arguments") or [])

        game_args = [
            "--width", str(gp_settings["width"]),
            "--height", str(gp_settings["height"]),
        ]
        game_args.extend(settings.get("game_arguments") or [])

        options = {
            "username": username,
            "token": "0",
            "uuid": "00000000-0000-0000-0000-000000000000",
            "launcherName": settings.get("launcher_name", "MCMT launcher"),
            "launcherVersion": settings.get("launcher_version", "1.0"),
            "gameDirectory": minecraft_dir,
            "jvmArguments": jvm_args,
            "gameArguments": game_args,
            "executablePath": java,
            "userType": "legacy",
            "clientId": "",
            "xuid": "",
        }

        logger.log("[Два экрана] Формирую команду запуска...")
        command = mll.command.get_minecraft_command(
            version=neoforge_version_id,
            minecraft_directory=minecraft_dir,
            options=options,
        )

        command = _inject_minecraft_jar_into_classpath(
            command, minecraft_dir, logger
        )

        return command, minecraft_dir

    except LauncherError:
        raise
    except Exception as e:
        log_exception("prepare_gamepad_client", e)
        raise LauncherError(
            f"[Два экрана] Непредвиденная ошибка: {e}") from e