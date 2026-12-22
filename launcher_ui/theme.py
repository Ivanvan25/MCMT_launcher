"""Палитра, цветовые темы и мелкие помощники."""
from .base import *


# ================= ТЁМНАЯ ТЕМА (оранжевый акцент) =================
DARK = {
    "bg":            "#14151a",
    "bg_alt":        "#1c1e26",
    "bg_input":      "#252833",
    "bg_card":       "#1c1e26",
    "side_bg":       "#101116",
    "bg_card_hi":    "#232632",
    "fg":            "#eceef3",
    "fg_dim":        "#8b8f9c",
    "accent":        "#ff8a3d",
    "accent_hi":     "#f0721c",
    "accent_soft":   "#3a2a1e",
    "danger":        "#e5584c",
    "danger_hi":     "#bf3f34",
    "border":        "#2c2f3b",
    "select":        "#303444",
    "tab_bg":        "#14151a",
    "tab_idle_fg":   "#8b8f9c",
    "tab_hover_bg":  "#1c1e26",
    "tab_sel_bg":    "#14151a",
    "tab_sel_fg":    "#ffffff",
    "tab_underline": "#ff8a3d",
    "title_bg":       "#0d0e12",
    "title_fg":       "#eceef3",
    "title_hover":    "#232632",
    "title_close":    "#e5584c",
    "title_close_hi": "#bf3f34",
    "ok":    "#4cd47a",
    "warn":  "#f2c94c",
}

FONT = "Segoe UI"


def _hex2rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _rgb2hex(rgb):
    r, g, b = (max(0, min(255, int(x))) for x in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _safe(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except Exception:
        pass


# ================= ЦВЕТОВЫЕ ТЕМЫ =================
_BASE_DARK = dict(DARK)

_AMOLED_BASE = {
    "bg": "#000000", "bg_alt": "#0c0c0e", "bg_input": "#18181c",
    "bg_card": "#0c0c0e", "bg_card_hi": "#141418",
    "border": "#26262b", "select": "#26262e",
    "tab_bg": "#000000", "tab_hover_bg": "#0c0c0e", "tab_sel_bg": "#000000",
    "title_bg": "#000000", "title_hover": "#18181c",
}

# (id, название, акцент, акцент при наведении, основа)
THEMES = [
    ("orange", "Оранжевая",  "#ff8a3d", "#f0721c", "navy"),
    ("blue",   "Синяя",      "#3b7cf0", "#2c63cc", "navy"),
    ("green",  "Зелёная",    "#22a860", "#188a4b", "navy"),
    ("purple", "Фиолетовая", "#8a5cf5", "#7144da", "navy"),
    ("pink",   "Розовая",    "#e8478f", "#c93176", "navy"),
    ("red",    "Красная",    "#e5483c", "#c23227", "navy"),
    ("cyan",   "Бирюзовая",  "#12a5b8", "#0c8798", "navy"),
    ("amoled", "AMOLED",     "#ff8a3d", "#f0721c", "amoled"),
]
DEFAULT_THEME = "orange"


def _mix(c1, c2, t):
    """Смешивает цвета: t=0 → c1, t=1 → c2."""
    a, b = _hex2rgb(c1), _hex2rgb(c2)
    return _rgb2hex([x + (y - x) * t for x, y in zip(a, b)])


def theme_by_id(theme_id):
    for t in THEMES:
        if t[0] == theme_id:
            return t
    return THEMES[0]


def apply_palette(theme_id):
    """Подменяет цвета в DARK. Вызывать ДО создания окон и стилей."""
    tid, _name, accent, accent_hi, base = theme_by_id(theme_id)
    DARK.update(_BASE_DARK)
    if base == "amoled":
        DARK.update(_AMOLED_BASE)
    DARK["accent"] = accent
    DARK["accent_hi"] = accent_hi
    DARK["accent_soft"] = _mix(DARK["bg_card"], accent, 0.16)
    DARK["tab_underline"] = accent
    DARK["side_bg"] = _mix(DARK["bg"], "#000000", 0.35)
    return tid


WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000


def _set_ex_style(win, add=0, remove=0):
    """
    Windows: меняет расширенные стили окна (WS_EX_*) у «обёртки» Tk.
    На других ОС ничего не делает. Возвращает True, если стиль применён.
    """
    if os.name != "nt":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetParent.restype = ctypes.c_void_p
        user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.GetWindowLongW.restype = ctypes.c_long
        user32.SetWindowLongW.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        user32.SetWindowLongW.restype = ctypes.c_long

        wid = win.winfo_id()
        hwnd = user32.GetParent(wid) or wid
        GWL_EXSTYLE = -20
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (style & ~remove) | add)
        return True
    except Exception:
        return False


def _no_activate(win):
    """
    Окно не забирает клавиатурный фокус у главного (всплывающие
    уведомления) и не появляется на панели задач.
    """
    _set_ex_style(win, add=WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)


__all__ = [n for n in dir() if not n.startswith("__")]
