"""Боковое меню."""
from .base import *
from .theme import *
from .widgets import *

# ================= БОКОВОЕ МЕНЮ =================
class NavItem(tk.Canvas):
    """Пункт бокового меню: значок + название, подсветка и выбор."""
    HEIGHT = 42

    def __init__(self, parent, text, icon, on_click):
        self._text, self._icon, self._on_click = text, icon, on_click
        self._sel = False
        self._hover = False
        self._outer = DARK["side_bg"]
        super().__init__(parent, height=self.HEIGHT, bg=self._outer,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self._on_click(self))

    def _set_hover(self, v):
        self._hover = v
        self._draw()

    def set_selected(self, v):
        self._sel = bool(v)
        self._draw()

    def _draw(self):
        try:
            w, h = self.winfo_width(), self.winfo_height()
            if w < 4:
                return
            self.delete("all")
            if self._sel:
                fill, fg, ic = DARK["accent_soft"], DARK["fg"], DARK["accent"]
            elif self._hover:
                fill = _mix(DARK["side_bg"], "#ffffff", 0.07)
                fg, ic = DARK["fg"], DARK["fg"]
            else:
                fill, fg, ic = None, DARK["fg_dim"], DARK["fg_dim"]
            if fill:
                _draw_round_rect(self, w, h, 10, fill, self._outer)
            if self._sel:
                self.create_rectangle(0, 11, 3, h - 11, fill=DARK["accent"],
                                      outline="")
            draw_icon(self, self._icon, 26, h / 2, ic)
            self.create_text(
                50, h / 2, text=self._text, anchor="w", fill=fg,
                font=(FONT, 10, "bold" if self._sel else "normal"))
        except Exception:
            pass


class SideNav(tk.Frame):
    """
    Боковая панель навигации + область страниц (self.content).
    Интерфейс как у прежнего TabBar: add(name, text, frame), select(name).
    """
    WIDTH = 192
    # отступы области страниц: одинаковые для всех вкладок
    PAGE_PADX = 24
    PAGE_PADY = (22, 16)

    def __init__(self, parent):
        super().__init__(parent, bg=DARK["bg"])
        self.tabs = {}
        self.frames = {}
        self._current = None

        self.side = tk.Frame(self, bg=DARK["side_bg"], width=self.WIDTH)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)

        # --- бренд ---
        brand = tk.Frame(self.side, bg=DARK["side_bg"])
        brand.pack(fill="x", padx=18, pady=(14, 20))
        logo = tk.Canvas(brand, width=40, height=40, bg=DARK["side_bg"],
                         highlightthickness=0, bd=0)
        logo.pack(side="left")
        _draw_round_rect(logo, 40, 40, 11, DARK["accent"], DARK["side_bg"])
        logo.create_text(20, 20, text="M", fill="#ffffff",
                         font=(FONT, 16, "bold"))
        names = tk.Frame(brand, bg=DARK["side_bg"])
        names.pack(side="left", padx=(12, 0))
        tk.Label(names, text="MCMT", bg=DARK["side_bg"], fg=DARK["fg"],
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(names, text=f"лаунчер  ·  v{updater.APP_VERSION}",
                 bg=DARK["side_bg"], fg=DARK["fg_dim"],
                 font=(FONT, 9)).pack(anchor="w")

        self.nav = tk.Frame(self.side, bg=DARK["side_bg"])
        self.nav.pack(fill="x", padx=12)

        self.footer = tk.Frame(self.side, bg=DARK["side_bg"])
        self.footer.pack(side="bottom", fill="x", padx=14, pady=(0, 16))

        tk.Frame(self, bg=DARK["border"], width=1).pack(side="left",
                                                        fill="y")

        self.content = tk.Frame(self, bg=DARK["bg"])
        self.content.pack(side="left", fill="both", expand=True)

    def add(self, name, text, frame, icon="play"):
        item = NavItem(self.nav, text, icon, self._on_click)
        item.pack(fill="x", pady=2)
        self.tabs[name] = item
        self.frames[name] = frame
        frame.pack_forget()
        if self._current is None:
            self.select(name)

    def _on_click(self, tab):
        for name, t in self.tabs.items():
            if t is tab:
                self.select(name)
                return

    def select(self, name: str):
        if name not in self.frames:
            return
        for f in self.frames.values():
            f.pack_forget()
        for t in self.tabs.values():
            t.set_selected(False)
        self.frames[name].pack(fill="both", expand=True,
                               padx=self.PAGE_PADX, pady=self.PAGE_PADY)
        self.tabs[name].set_selected(True)
        self._current = name


TabBar = SideNav


__all__ = [n for n in dir() if not n.startswith("__")]
