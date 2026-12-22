"""
Состояние сервера (пинг, игроки) и новости. Только сеть, без tkinter.

Как определяется состояние:
  1. Пингуется основной адрес (через ZeroTier). Ответил — сервер онлайн.
  2. Не ответил, но отвечает резервный адрес (туннель) — значит сервер
     работает, а у игрока не установлен ZeroTier.
  3. Не отвечает ни один адрес — сервер оффлайн.
Оба адреса проверяются одновременно, поэтому проверка занимает не дольше
одного таймаута.
"""
import json
import os
import re
import socket
import struct
import threading
import time
import urllib.error
import urllib.request

import core

# ================= АДРЕСА =================
# Основной адрес — внутри сети ZeroTier. Резервный — через туннель, он
# доступен и без ZeroTier. Если у туннеля порт не 25565 — поменяй его здесь.
SERVER_MAIN = ("10.227.150.54", 25565)
SERVER_BACKUP = ("libdevel-qt.tun.ply.gg", 25565)

PING_TIMEOUT = 4.0          # секунд на подключение и на каждый ответ
CHECK_DEADLINE = 12.0       # общий предел проверки (DNS не знает про таймаут)
PROTOCOL_VERSION = 767      # Minecraft 1.21.1

# ================= НОВОСТИ =================
# Файл news.json в репозитории лаунчера. Формат — см. fetch_news().
NEWS_URL = ("https://raw.githubusercontent.com/Ivanvan25/MCMT_launcher/"
            "main/news.json")
NEWS_TIMEOUT = 8
NEWS_MAX_BYTES = 512 * 1024
NEWS_MAX_ITEMS = 30
NEWS_CACHE_PATH = os.path.join(core.BASE_DIR, "news_cache.json")


def fmt_addr(addr):
    return f"{addr[0]}:{addr[1]}"


# ================= SERVER LIST PING =================
def _varint(n):
    n &= 0xFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def _varint_from(data, pos):
    """VarInt из буфера: возвращает (значение, позиция после него)."""
    result = 0
    for i in range(5):
        if pos >= len(data):
            raise ValueError("пакет обрезан")
        b = data[pos]
        pos += 1
        result |= (b & 0x7F) << (7 * i)
        if not b & 0x80:
            return result, pos
    raise ValueError("слишком длинный VarInt")


def _recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("сервер закрыл соединение")
        buf += chunk
    return bytes(buf)


def _read_varint(sock):
    result = 0
    for i in range(5):
        b = _recv_exact(sock, 1)[0]
        result |= (b & 0x7F) << (7 * i)
        if not b & 0x80:
            return result
    raise ValueError("слишком длинный VarInt")


def _packet(pid, payload=b""):
    body = _varint(pid) + payload
    return _varint(len(body)) + body


def _read_packet(sock):
    length = _read_varint(sock)
    if length <= 0 or length > 4 * 1024 * 1024:
        raise ValueError("странная длина пакета")
    return _recv_exact(sock, length)


def _chat_text(node):
    """Описание сервера (строка или JSON-текст) -> простая строка."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(_chat_text(x) for x in node)
    if isinstance(node, dict):
        return (str(node.get("text") or "")
                + "".join(_chat_text(x) for x in node.get("extra") or []))
    return str(node)


def _clean(text):
    """Убирает цветовые коды §x и переносы строк."""
    text = re.sub("\u00a7.", "", str(text or ""))
    return " ".join(text.split())


def ping_server(host, port, timeout=PING_TIMEOUT):
    """
    Server List Ping (Minecraft 1.7+). Возвращает словарь:
      ping_ms, online, max, players (список ников), version, motd.
    При любой ошибке бросает исключение.
    """
    with socket.create_connection((host, int(port)), timeout=timeout) as sock:
        sock.settimeout(timeout)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass

        hb = host.encode("utf-8")
        handshake = (_varint(PROTOCOL_VERSION) + _varint(len(hb)) + hb
                     + struct.pack(">H", int(port)) + _varint(1))
        t0 = time.perf_counter()
        sock.sendall(_packet(0x00, handshake) + _packet(0x00))

        data = _read_packet(sock)
        status_ms = (time.perf_counter() - t0) * 1000.0
        pid, pos = _varint_from(data, 0)
        if pid != 0:
            raise ValueError("неожиданный ответ сервера")
        slen, pos = _varint_from(data, pos)
        info = json.loads(data[pos:pos + slen].decode("utf-8", "replace"))
        if not isinstance(info, dict):
            raise ValueError("неверный формат ответа")

        # Настоящий пинг: запрос-ответ с меткой. Не все прокси его
        # поддерживают — тогда берём время ответа на статус.
        ping_ms = status_ms
        try:
            t1 = time.perf_counter()
            sock.sendall(_packet(0x01, struct.pack(
                ">q", int(time.time() * 1000) & 0x7FFFFFFFFFFFFFFF)))
            reply = _read_packet(sock)
            if _varint_from(reply, 0)[0] == 1:
                ping_ms = (time.perf_counter() - t1) * 1000.0
        except Exception:
            pass

    players = info.get("players") or {}
    names = []
    for p in players.get("sample") or []:
        if isinstance(p, dict) and p.get("name"):
            name = _clean(p["name"])
            if name:
                names.append(name)
    try:
        online = int(players.get("online") or 0)
    except Exception:
        online = 0
    try:
        maxp = int(players.get("max") or 0)
    except Exception:
        maxp = 0
    version = _clean((info.get("version") or {}).get("name"))

    return {
        "ping_ms": max(1, int(round(ping_ms))),
        "online": online,
        "max": maxp,
        "players": names,
        "version": version,
        "motd": _clean(_chat_text(info.get("description"))),
    }


def check_status():
    """
    Проверяет оба адреса одновременно. Возвращает словарь:
      state:  "online" | "no_zerotier" | "offline"
      info:   результат ping_server (для online — с основного адреса,
              для no_zerotier — с резервного) или None
      errors: {"main": причина, "backup": причина} для неответивших
      checked_at: время проверки
    """
    results = {}

    def run(key, addr):
        try:
            results[key] = ("ok", ping_server(addr[0], addr[1]))
        except Exception as e:
            results[key] = ("err", str(e) or e.__class__.__name__)

    threads = [
        threading.Thread(target=run, args=("main", SERVER_MAIN), daemon=True),
        threading.Thread(target=run, args=("backup", SERVER_BACKUP),
                         daemon=True),
    ]
    for t in threads:
        t.start()
    deadline = time.monotonic() + CHECK_DEADLINE
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))

    def got(key):
        kind, val = results.get(key) or ("err", "нет ответа")
        return (val if kind == "ok" else None), (None if kind == "ok" else val)

    main, main_err = got("main")
    backup, backup_err = got("backup")
    errors = {}
    if main_err:
        errors["main"] = main_err
    if backup_err:
        errors["backup"] = backup_err

    if main is not None:
        state, info = "online", main
    elif backup is not None:
        state, info = "no_zerotier", backup
    else:
        state, info = "offline", None
    return {"state": state, "info": info, "errors": errors,
            "checked_at": time.time()}


# ================= НОВОСТИ =================
def _norm_news(data):
    if isinstance(data, dict):
        data = data.get("news") or data.get("items") or []
    if not isinstance(data, list):
        raise ValueError("неверный формат файла новостей")
    out = []
    for it in data[:NEWS_MAX_ITEMS]:
        if not isinstance(it, dict):
            continue
        title = str(it.get("title") or "").strip()[:200]
        text = str(it.get("text") or it.get("body") or "").strip()[:4000]
        date = str(it.get("date") or "").strip()[:32]
        if title or text:
            out.append({"title": title, "date": date, "text": text})
    return out


def _read_news_cache():
    try:
        with open(NEWS_CACHE_PATH, "r", encoding="utf-8") as f:
            return _norm_news(json.load(f))
    except Exception:
        return []


def _write_news_cache(items):
    try:
        tmp = NEWS_CACHE_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        os.replace(tmp, NEWS_CACHE_PATH)
    except Exception as e:
        core.log_exception("write_news_cache", e)


def fetch_news():
    """
    Загружает новости. Возвращает (список, из_кэша, ошибка).

    Файл news.json — список записей (самые свежие первыми), например:
      [
        {"date": "10.11.2026", "title": "Обновление сервера",
         "text": "Добавили новый мод..."}
      ]
    Допустима и обёртка {"news": [...]}.
    Нет файла (404) — это просто «новостей нет», а не ошибка. Нет связи —
    показываются последние сохранённые новости.
    """
    try:
        req = urllib.request.Request(
            NEWS_URL, headers={"User-Agent": core.BROWSER_USER_AGENT,
                               "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=NEWS_TIMEOUT) as r:
            raw = r.read(NEWS_MAX_BYTES + 1)
        if len(raw) > NEWS_MAX_BYTES:
            raise ValueError("файл новостей слишком большой")
        items = _norm_news(json.loads(raw.decode("utf-8-sig")))
        _write_news_cache(items)
        return items, False, None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return [], False, None
        err = f"HTTP {e.code}"
    except Exception as e:
        err = str(e) or e.__class__.__name__

    cached = _read_news_cache()
    return cached, bool(cached), err