"""Заголовок окна и заставка."""
from .base import *
from .theme import *
from .widgets import *
from .styles import *
from .sysinfo import *
from .combo import *
from .nav import *
from .dialogs import *

# ================= КАСТОМНЫЙ TITLE BAR =================
class TitleBar(tk.Frame):
    HEIGHT = 36
    RESIZE_MARGIN = 5

    def __init__(self, master, app):
        super().__init__(master, bg=DARK["title_bg"], height=self.HEIGHT)
        self.app = app
        self.pack_propagate(False)

        self._drag_x = 0
        self._drag_y = 0
        self._maxed = False
        self._prev_geom = ""
        self._pulse_state = "idle"
        self._pulse_id = None

        self._logo = tk.Label(
            self, text="●", bg=DARK["title_bg"], fg=DARK["accent"],
            font=("Segoe UI", 12), padx=10,
        )

        self._title = tk.Label(
            self, text=master.title(),
            bg=DARK["title_bg"], fg=DARK["title_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        self._title.pack(side="left", padx=(14, 0))

        self.status_dot = tk.Label(
            self, text="●", bg=DARK["title_bg"], fg=DARK["fg_dim"],
            font=("Segoe UI", 9), padx=8,
        )

        self._btn_close = self._make_btn(
            "✕", DARK["title_close"], DARK["title_close_hi"],
            app._on_close,
        )
        self._btn_close.pack(side="right")

        self._btn_max = self._make_btn(
            "□", DARK["title_hover"], DARK["title_hover"],
            self._toggle_max,
        )
        self._btn_max.pack(side="right")

        self._btn_min = self._make_btn(
            "−", DARK["title_hover"], DARK["title_hover"],
            self._minimize,
        )
        self._btn_min.pack(side="right")

        for w in (self, self._logo, self._title):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<Double-Button-1>", lambda e: self._toggle_max())

        self._bind_resize(master)
        master.bind("<Map>", self._on_map, add="+")

    def _make_btn(self, text, hover_bg, hover_active_bg, cmd):
        b = tk.Label(
            self, text=text,
            bg=DARK["title_bg"], fg=DARK["title_fg"],
            font=("Segoe UI", 11),
            width=4, cursor="hand2",
        )

        def fade(target, steps=6):
            start = _hex2rgb(b.cget("bg"))
            end = _hex2rgb(target)
            for i in range(1, steps + 1):
                t = i / steps
                col = _rgb2hex([s + (e - s) * t
                                for s, e in zip(start, end)])
                b.after(int(i * 12),
                        lambda c=col: _safe(b.configure, bg=c))

        b.bind("<Enter>", lambda e: fade(hover_bg))
        b.bind("<Leave>", lambda e: fade(DARK["title_bg"]))
        b.bind("<ButtonPress-1>",
               lambda e: b.configure(bg=hover_active_bg))
        b.bind("<ButtonRelease-1>",
               lambda e: (b.configure(bg=hover_bg), cmd()))
        return b

    def set_game_state(self, state: str):
        self._pulse_state = state
        colors = {
            "idle":    DARK["fg_dim"],
            "loading": DARK["accent"],
            "running": DARK["ok"],
            "error":   DARK["danger"],
        }
        try:
            self.status_dot.configure(fg=colors.get(state, DARK["fg_dim"]))
        except Exception:
            pass
        try:
            pill = getattr(self.app, "hero_pill", None)
            if pill is not None:
                texts = {
                    "idle":    ("Готов к запуску", DARK["accent"],
                                DARK["accent_soft"]),
                    "loading": ("Подготовка...", DARK["warn"], "#3a3320"),
                    "running": ("Игра запущена", DARK["ok"], "#1d3328"),
                    "error":   ("Ошибка", DARK["danger"], "#3a2222"),
                }
                t, fg, bg = texts.get(state, texts["idle"])
                pill.configure(text=t, fg=fg, bg=bg)
        except Exception:
            pass
        if state == "loading":
            self._pulse(0)

    def _pulse(self, i=0):
        if self._pulse_state != "loading":
            return
        try:
            color = DARK["accent"] if i % 2 == 0 else DARK["accent_hi"]
            self.status_dot.configure(fg=color)
            self._pulse_id = self.after(400, lambda: self._pulse(i + 1))
        except Exception:
            pass

    def _start_drag(self, e):
        if self._maxed:
            self._unmaximize(keep_under_cursor=(e.x_root, e.y_root))
        self._drag_x = e.x_root - self.app.root.winfo_x()
        self._drag_y = e.y_root - self.app.root.winfo_y()

    def _on_drag(self, e):
        x = e.x_root - self._drag_x
        y = e.y_root - self._drag_y
        self.app.root.geometry(f"+{x}+{y}")

    def _minimize(self):
        r = self.app.root
        r.overrideredirect(False)
        r.iconify()

    def _on_map(self, _e=None):
        r = self.app.root
        try:
            # уже без рамки — ничего не делаем (иначе зациклимся на <Map>)
            if r.state() != "normal" or r.overrideredirect():
                return
        except Exception:
            return

        def _restore():
            # окно вернули вручную (кнопкой на панели задач) — оно снова
            # обычное: геометрию можно сохранять
            self.app._hidden_for_game = False
            try:
                r.overrideredirect(True)
            except Exception:
                pass
            # Tk пересоздал окно: кнопка на панели задач пропала — вернуть
            self.app._refresh_taskbar()

        r.after(10, _restore)

    def _toggle_max(self):
        if self._maxed:
            self._unmaximize()
        else:
            self._maximize()

    def _maximize(self):
        r = self.app.root
        self._prev_geom = r.geometry()
        sw = r.winfo_screenwidth()
        sh = r.winfo_screenheight()
        r.geometry(f"{sw}x{sh}+0+0")
        self._maxed = True
        self._btn_max.configure(text="❐")

    def _unmaximize(self, keep_under_cursor=None):
        r = self.app.root
        if self._prev_geom:
            r.geometry(self._prev_geom)
        self._maxed = False
        self._btn_max.configure(text="□")

        if keep_under_cursor:
            cx, cy = keep_under_cursor
            w = r.winfo_width()
            x = max(0, cx - w // 2)
            y = max(0, cy - self.HEIGHT // 2)
            r.geometry(f"+{x}+{y}")
            self._drag_x = cx - x
            self._drag_y = cy - y

    def _bind_resize(self, root):
        m = self.RESIZE_MARGIN
        state = {"edge": None, "sx": 0, "sy": 0,
                 "x": 0, "y": 0, "w": 0, "h": 0}

        def cursor_for(x, y, w, h):
            left = x <= m
            right = x >= w - m
            top = y <= m
            bottom = y >= h - m
            if top and left:
                return "top_left"
            if top and right:
                return "top_right"
            if bottom and left:
                return "bottom_left"
            if bottom and right:
                return "bottom_right"
            if left:
                return "left"
            if right:
                return "right"
            if top:
                return "top"
            if bottom:
                return "bottom"
            return None

        cursors = {
            "left": "sb_h_double_arrow",
            "right": "sb_h_double_arrow",
            "top": "sb_v_double_arrow",
            "bottom": "sb_v_double_arrow",
            "top_left": "size_nw_se",
            "top_right": "size_ne_sw",
            "bottom_left": "size_ne_sw",
            "bottom_right": "size_nw_se",
        }

        def on_motion(e):
            if state["edge"]:
                return
            edge = cursor_for(e.x_root - root.winfo_rootx(),
                              e.y_root - root.winfo_rooty(),
                              root.winfo_width(),
                              root.winfo_height())
            try:
                root.configure(cursor=cursors.get(edge, ""))
            except Exception:
                pass

        def on_press(e):
            edge = cursor_for(e.x_root - root.winfo_rootx(),
                              e.y_root - root.winfo_rooty(),
                              root.winfo_width(),
                              root.winfo_height())
            if not edge:
                return
            state.update(
                edge=edge, sx=e.x_root, sy=e.y_root,
                x=root.winfo_x(), y=root.winfo_y(),
                w=root.winfo_width(), h=root.winfo_height(),
            )

        def on_drag(e):
            edge = state["edge"]
            if not edge:
                return
            dx = e.x_root - state["sx"]
            dy = e.y_root - state["sy"]
            x, y, w, h = state["x"], state["y"], state["w"], state["h"]
            min_w, min_h = 780, 580

            if "left" in edge:
                new_w = max(min_w, w - dx)
                x = x + (w - new_w)
                w = new_w
            if "right" in edge:
                w = max(min_w, w + dx)
            if "top" in edge:
                new_h = max(min_h, h - dy)
                y = y + (h - new_h)
                h = new_h
            if "bottom" in edge:
                h = max(min_h, h + dy)

            root.geometry(f"{w}x{h}+{x}+{y}")

        def on_release(_e):
            state["edge"] = None
            try:
                root.configure(cursor="")
            except Exception:
                pass

        root.bind("<Motion>", on_motion, add="+")
        root.bind("<ButtonPress-1>", on_press, add="+")
        root.bind("<B1-Motion>", on_drag, add="+")
        root.bind("<ButtonRelease-1>", on_release, add="+")


# ================= SPLASH =================
class Splash:
    def __init__(self, root, on_done):
        self.on_done = on_done
        self.root = root
        self._closed = False

        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=DARK["title_bg"])

        w, h = 420, 180
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(self.win, text="MCMT launcher",
                 bg=DARK["title_bg"], fg=DARK["fg"],
                 font=("Segoe UI", 16, "bold")).pack(pady=(30, 6))
        tk.Label(self.win, text="Загрузка...",
                 bg=DARK["title_bg"], fg=DARK["fg_dim"],
                 font=("Segoe UI", 9)).pack()

        self.pb = ttk.Progressbar(self.win, mode="indeterminate",
                                  length=340)
        self.pb.pack(pady=20)
        self.pb.start(12)

        tk.Frame(self.win, bg=DARK["accent"], height=2).pack(
            side="bottom", fill="x")

        try:
            self.win.deiconify()
            self.win.update_idletasks()
            self.win.lift()
            self.win.attributes("-topmost", True)
            self.win.update()
        except Exception:
            pass

        self._min_show_ms = 1200
        self._shown_at = time.time()
        self.win.after(self._min_show_ms, self._try_close)

    def _try_close(self):
        if self._closed:
            return
        elapsed_ms = (time.time() - self._shown_at) * 1000
        if elapsed_ms < self._min_show_ms:
            self.win.after(
                int(self._min_show_ms - elapsed_ms) + 50, self._try_close)
            return
        self._closed = True
        try:
            self.pb.stop()
        except Exception:
            pass
        try:
            self.win.attributes("-topmost", False)
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass
        try:
            self.on_done()
        except Exception:
            pass

    def close_now(self):
        if not self._closed:
            self._closed = True
            try:
                self.pb.stop()
            except Exception:
                pass
            try:
                self.win.destroy()
            except Exception:
                pass


__all__ = [n for n in dir() if not n.startswith("__")]
