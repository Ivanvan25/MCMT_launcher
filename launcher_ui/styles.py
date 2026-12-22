"""Стили ttk (тёмная тема)."""
from .base import *
from .theme import *
from .widgets import *

# ================= ТЕМА =================
def apply_dark_theme(root: tk.Tk):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    root.configure(bg=DARK["bg"])

    style.configure(".",
                    background=DARK["bg"],
                    foreground=DARK["fg"],
                    fieldbackground=DARK["bg_input"],
                    bordercolor=DARK["border"],
                    lightcolor=DARK["bg_alt"],
                    darkcolor=DARK["bg_alt"],
                    focuscolor=DARK["accent"],
                    font=(FONT, 10))

    style.configure("TFrame", background=DARK["bg"])
    style.configure("TLabel", background=DARK["bg"], foreground=DARK["fg"])
    style.configure("Dim.TLabel",
                    background=DARK["bg"], foreground=DARK["fg_dim"])
    style.configure("Header.TLabel",
                    background=DARK["bg"], foreground=DARK["fg"],
                    font=(FONT, 15, "bold"))
    style.configure("Big.TLabel",
                    background=DARK["bg"], foreground=DARK["accent"],
                    font=(FONT, 13, "bold"))

    # --- «карточные» варианты (на фоне bg_card) ---
    style.configure("Card.TFrame", background=DARK["bg_card"])
    style.configure("Card.TLabel",
                    background=DARK["bg_card"], foreground=DARK["fg"])
    style.configure("CardDim.TLabel",
                    background=DARK["bg_card"], foreground=DARK["fg_dim"])

    style.configure("TLabelframe",
                    background=DARK["bg"], foreground=DARK["accent"],
                    bordercolor=DARK["border"], lightcolor=DARK["border"],
                    darkcolor=DARK["border"], relief="solid",
                    borderwidth=1)
    style.configure("TLabelframe.Label",
                    background=DARK["bg"], foreground=DARK["accent"],
                    font=(FONT, 10, "bold"))

    # Поля ввода: отступ подобран так, чтобы по высоте они совпадали
    # с выпадающими списками (DarkCombo) на тех же страницах.
    style.configure("TEntry",
                    fieldbackground=DARK["bg_input"],
                    foreground=DARK["fg"],
                    insertcolor=DARK["fg"],
                    bordercolor=DARK["border"],
                    lightcolor=DARK["bg_input"],
                    darkcolor=DARK["bg_input"],
                    padding=(10, 7))
    style.map("TEntry",
              fieldbackground=[("disabled", DARK["bg_alt"])],
              foreground=[("disabled", DARK["fg_dim"])],
              bordercolor=[("focus", DARK["accent"])],
              lightcolor=[("focus", DARK["accent"])],
              darkcolor=[("focus", DARK["accent"])])

    style.configure("Card.TCheckbutton",
                    background=DARK["bg_card"], foreground=DARK["fg"],
                    focuscolor=DARK["bg_card"],
                    indicatorbackground=DARK["bg_input"],
                    indicatorforeground=DARK["accent"])
    style.map("Card.TCheckbutton",
              background=[("active", DARK["bg_card"])])
    style.configure("CardBig.TLabel",
                    background=DARK["bg_card"], foreground=DARK["accent"],
                    font=(FONT, 13, "bold"))
    style.configure("TCheckbutton",
                    background=DARK["bg"], foreground=DARK["fg"],
                    focuscolor=DARK["bg"],
                    indicatorbackground=DARK["bg_input"],
                    indicatorforeground=DARK["accent"])
    style.map("TCheckbutton",
              background=[("active", DARK["bg"])],
              foreground=[("active", DARK["fg"])],
              indicatorbackground=[("selected", DARK["accent"]),
                                   ("active", DARK["select"])])

    style.configure("TButton",
                    background=DARK["bg_input"], foreground=DARK["fg"],
                    bordercolor=DARK["bg_input"],
                    lightcolor=DARK["bg_input"],
                    darkcolor=DARK["bg_input"],
                    focuscolor=DARK["bg_input"],
                    font=(FONT, 10),
                    padding=(14, 8), relief="flat")
    style.map("TButton",
              background=[("active", DARK["select"]),
                          ("disabled", DARK["bg_alt"])],
              bordercolor=[("active", DARK["select"])],
              lightcolor=[("active", DARK["select"])],
              darkcolor=[("active", DARK["select"])],
              foreground=[("disabled", DARK["fg_dim"])])

    style.configure("Accent.TButton",
                    background=DARK["accent"], foreground="#ffffff",
                    bordercolor=DARK["accent"],
                    lightcolor=DARK["accent"], darkcolor=DARK["accent"],
                    font=(FONT, 14, "bold"),
                    padding=(24, 11), relief="flat", borderwidth=0)
    style.map("Accent.TButton",
              background=[("active", DARK["accent_hi"]),
                          ("disabled", DARK["bg_input"])],
              bordercolor=[("active", DARK["accent_hi"])],
              lightcolor=[("active", DARK["accent_hi"])],
              darkcolor=[("active", DARK["accent_hi"])],
              foreground=[("disabled", DARK["fg_dim"])])

    style.configure("Danger.TButton",
                    background=DARK["bg_input"], foreground=DARK["danger"],
                    bordercolor=DARK["bg_input"],
                    lightcolor=DARK["bg_input"], darkcolor=DARK["bg_input"],
                    font=(FONT, 10, "bold"),
                    padding=(14, 9), relief="flat", borderwidth=0)
    style.map("Danger.TButton",
              background=[("active", DARK["danger"]),
                          ("disabled", DARK["bg_alt"])],
              foreground=[("active", "#ffffff"),
                          ("disabled", DARK["fg_dim"])],
              bordercolor=[("active", DARK["danger"])],
              lightcolor=[("active", DARK["danger"])],
              darkcolor=[("active", DARK["danger"])])

    # тонкая полоска прогресса
    for name in ("Horizontal.TProgressbar",
                 "Indeterminate.Horizontal.TProgressbar"):
        style.configure(name,
                        background=DARK["accent"],
                        troughcolor=DARK["bg_input"],
                        bordercolor=DARK["bg_input"],
                        lightcolor=DARK["accent"],
                        darkcolor=DARK["accent"],
                        thickness=6)

    # тонкий скроллбар без стрелок
    try:
        style.layout("Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb",
                 {"expand": "1", "sticky": "nswe"})]})])
    except Exception:
        pass
    style.configure("Vertical.TScrollbar",
                    background=DARK["select"],
                    troughcolor=DARK["bg_card"],
                    bordercolor=DARK["bg_card"],
                    lightcolor=DARK["select"],
                    darkcolor=DARK["select"],
                    arrowcolor=DARK["fg_dim"],
                    width=8, arrowsize=8, gripcount=0, relief="flat",
                    borderwidth=0)
    style.map("Vertical.TScrollbar",
              background=[("active", DARK["fg_dim"]),
                          ("pressed", DARK["accent"])])
    style.layout("Page.Vertical.TScrollbar",
                 style.layout("Vertical.TScrollbar"))
    style.configure("Page.Vertical.TScrollbar",
                    troughcolor=DARK["bg"], bordercolor=DARK["bg"])
    style.map("Page.Vertical.TScrollbar",
              background=[("active", DARK["fg_dim"]),
                          ("pressed", DARK["accent"])])

    style.configure("RAM.Horizontal.TScale",
                    background=DARK["accent"],
                    troughcolor=DARK["bg_input"],
                    bordercolor=DARK["bg"],
                    lightcolor=DARK["accent"],
                    darkcolor=DARK["accent"],
                    sliderthickness=18)
    style.map("RAM.Horizontal.TScale",
              background=[("active", DARK["accent_hi"])])


__all__ = [n for n in dir() if not n.startswith("__")]
