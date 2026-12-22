# netssl.py
"""
Общий SSL-контекст для всех HTTPS-запросов лаунчера: обновления, скины,
новости, скачивание Java, NeoForge и модов.

Зачем это нужно. Python в собранном exe проверяет сертификаты сайтов только
по хранилищу Windows. Браузер устроен иначе: у Chrome и Edge свой список
корневых центров сертификации, поэтому сайт в браузере открывается, а из
лаунчера падает с ошибкой

    CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate

Контекст из этого модуля доверяет сразу двум источникам:
  • хранилищу Windows — туда попадают корневые сертификаты антивируса и
    корпоративных прокси, которые перехватывают HTTPS;
  • пакету certifi — актуальный список корневых центров Mozilla, который
    PyInstaller кладёт внутрь exe.
Проверка сертификатов остаётся ВКЛЮЧЁННОЙ: подмена сайта по-прежнему
не пройдёт.

Как подключается. При импорте модуль сам вызывает install(): urllib по
умолчанию берёт контекст из ssl._create_default_https_context() — это
штатный способ его заменить (описан в PEP 476). Поэтому весь код с
urllib.request.urlopen начинает использовать этот контекст, и менять его
не нужно. Достаточно один раз импортировать модуль до первого запроса.

Модуль самостоятельный (только стандартная библиотека и необязательный
certifi): его можно положить рядом с любой другой программой на Python
и добавить в её начало «import netssl».
"""
import ssl
import threading

__all__ = ["context", "describe", "install"]

_lock = threading.Lock()
_ctx = None
_info = ""
_orig = None


def _build():
    ctx = ssl.create_default_context()
    sources = ["системное хранилище"]
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
        sources.append("certifi")
    except Exception:
        sources.append("certifi не найден")
    return ctx, ", ".join(sources)


def context():
    """Общий контекст: системное хранилище + certifi (создаётся один раз)."""
    global _ctx, _info
    if _ctx is None:
        with _lock:
            if _ctx is None:
                _ctx, _info = _build()
    return _ctx


def describe():
    """Какие источники сертификатов загружены (для журнала и отладки)."""
    context()
    return _info


def install():
    """
    Делает общий контекст контекстом по умолчанию для urllib и http.client.
    Вызывать несколько раз безопасно. Если у вызова есть свои аргументы
    (cafile и т.п.), они обрабатываются как раньше, стандартным способом.
    """
    global _orig
    if _orig is not None:
        return
    orig = getattr(ssl, "_create_default_https_context", None)
    if orig is None:
        return
    _orig = orig

    def _hook(*args, **kwargs):
        if args or kwargs:
            return _orig(*args, **kwargs)
        return context()

    ssl._create_default_https_context = _hook


try:
    install()
except Exception:
    pass