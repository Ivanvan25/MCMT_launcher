"""Скруглённые карточки, кнопки, ползунок, список аккаунтов."""
from .base import *
from .theme import *

# ================= ЕДИНАЯ СЕТКА =================
# Все страницы берут размеры отсюда, поэтому карточки везде стоят на одних
# и тех же расстояниях и одинаково скруглены.
GAP = 14             # расстояние между карточками
CARD_PAD = 18        # внутренний отступ карточки
CARD_RADIUS = 16     # скругление карточки
SKIN_COL_W = 224     # ширина колонки со скином (страницы «Игра» и «Аккаунты»)
LABEL_W = 190        # ширина колонки подписей в формах

# ================= СКРУГЛЁННЫЕ ЭЛЕМЕНТЫ =================
# Tk не умеет скруглять углы, поэтому углы рисуются маленькими
# картинками-«плитками» с антиалиасингом (генерируются кодом, без файлов).
_TILE_CACHE = {}


def _bg_of(widget, default=None):
    try:
        return widget.cget("bg")
    except Exception:
        return default or DARK["bg"]


def soft(key, base="bg_card", t=0.18):
    """Приглушённая версия цвета (ok / warn / danger / accent) для фона таблеток."""
    return _mix(DARK[base], DARK[key], t)


def _render_corner(r, fill, border, outer, bw):
    """Левый верхний угол r×r: строки из (r, g, b, a)."""
    ss = 4
    f, b, o = _hex2rgb(fill), _hex2rgb(border), _hex2rgb(outer)
    rr, ri = r * r, (r - bw) * (r - bw)
    rows = []
    for j in range(r):
        row = []
        for i in range(r):
            co = ci = 0
            for sy in range(ss):
                y = j + (sy + 0.5) / ss - r
                for sx in range(ss):
                    x = i + (sx + 0.5) / ss - r
                    d = x * x + y * y
                    if d <= rr:
                        co += 1
                        if d <= ri:
                            ci += 1
            n = float(ss * ss)
            co, ci = co / n, ci / n
            row.append(tuple(
                int(round(o[k] * (1 - co) + b[k] * (co - ci) + f[k] * ci))
                for k in range(3)) + (255,))
        rows.append(row)
    return rows


def _corner_images(master, r, fill, border, outer, bw=1):
    """Четыре угла (tl, tr, bl, br) в виде PhotoImage."""
    key = (r, fill, border, outer, bw)
    cached = _TILE_CACHE.get(key)
    if cached:
        return cached
    tl = _render_corner(r, fill, border, outer, bw)
    variants = (
        tl,
        [list(reversed(row)) for row in tl],
        list(reversed(tl)),
        [list(reversed(row)) for row in reversed(tl)],
    )
    imgs = []
    for rows in variants:
        png = core._png_encode(rows)
        imgs.append(tk.PhotoImage(
            master=master, data=base64.b64encode(png).decode("ascii")))
    _TILE_CACHE[key] = tuple(imgs)
    return _TILE_CACHE[key]


def _draw_round_rect(cv, w, h, r, fill, outer, border=None, bw=1,
                     ox=0, oy=0):
    """Рисует на canvas скруглённый прямоугольник w×h (со смещением ox, oy)."""
    r = max(1, min(r, h // 2, w // 2))
    imgs = _corner_images(cv, r, fill, border or fill, outer, bw)
    R = cv.create_rectangle
    R(ox + r, oy, ox + w - r, oy + h, fill=fill, outline="")
    R(ox, oy + r, ox + w, oy + h - r, fill=fill, outline="")
    if border:
        R(ox + r, oy, ox + w - r, oy + 1, fill=border, outline="")
        R(ox + r, oy + h - 1, ox + w - r, oy + h, fill=border, outline="")
        R(ox, oy + r, ox + 1, oy + h - r, fill=border, outline="")
        R(ox + w - 1, oy + r, ox + w, oy + h - r, fill=border, outline="")
    cv.create_image(ox, oy, image=imgs[0], anchor="nw")
    cv.create_image(ox + w - r, oy, image=imgs[1], anchor="nw")
    cv.create_image(ox, oy + h - r, image=imgs[2], anchor="nw")
    cv.create_image(ox + w - r, oy + h - r, image=imgs[3], anchor="nw")


class RoundCard(tk.Frame):
    """
    Карточка со скруглёнными углами. Содержимое кладётся в self.inner.
    Это обычный Frame (pack/grid/expand работают как всегда), поверх
    его углов лежат плитки со скруглением.
    """

    def __init__(self, parent, fill=None, border=None, radius=12,
                 outer_bg=None, **kw):
        fill = fill or DARK["bg_card"]
        border = border or DARK["border"]
        outer_bg = outer_bg or _bg_of(parent)
        super().__init__(parent, bg=border, bd=0, highlightthickness=0, **kw)
        self.inner = tk.Frame(self, bg=fill)
        self.inner.pack(fill="both", expand=True, padx=1, pady=1)
        self._r = radius
        imgs = _corner_images(self, radius, fill, border, outer_bg)
        self._corners = []
        for img in imgs:
            lb = tk.Label(self, image=img, bd=0, highlightthickness=0,
                          bg=outer_bg)
            lb.image = img
            self._corners.append(lb)
        self.bind("<Configure>", self._place_corners)

    def _place_corners(self, _e=None):
        r = self._r
        tl, tr, bl, br = self._corners
        tl.place(x=0, y=0)
        tr.place(relx=1.0, x=-r, y=0)
        bl.place(x=0, rely=1.0, y=-r)
        br.place(relx=1.0, x=-r, rely=1.0, y=-r)
        for lb in self._corners:
            lb.lift()


def make_card(parent, title=None, hint=None, pad=None, radius=None,
              fill=None, title_fg=None):
    """
    Карточка: скруглённая «плитка» с необязательным заголовком.
    Возвращает внутренний фрейм (fill), в который кладут содержимое;
    сама карточка — в его атрибуте card_outer (её и пакуют).
    Строка заголовка — в card_head (None, если заголовка нет): справа
    в неё можно положить кнопку или таблетку.
    По умолчанию отступ и скругление берутся из единой сетки (CARD_PAD,
    CARD_RADIUS) — не задавай их вручную без причины.
    """
    fill = fill or DARK["bg_card"]
    pad = CARD_PAD if pad is None else pad
    radius = CARD_RADIUS if radius is None else radius
    outer = RoundCard(parent, fill=fill, radius=radius)
    inner = tk.Frame(outer.inner, bg=fill)
    inner.pack(fill="both", expand=True, padx=pad, pady=pad)

    inner.card_head = None
    if title:
        head = tk.Frame(inner, bg=fill)
        head.pack(fill="x", pady=(0, 12))
        tk.Label(head, text=title, bg=fill, fg=title_fg or DARK["fg"],
                 font=(FONT, 11, "bold")).pack(side="left")
        inner.card_head = head
    if hint:
        lb = tk.Label(inner, text=hint, bg=fill, fg=DARK["fg_dim"],
                      font=(FONT, 9), justify="left", anchor="w",
                      wraplength=400)
        lb.bind("<Configure>",
                lambda e, l=lb: l.configure(wraplength=max(120, e.width - 4)))
        lb.pack(fill="x", pady=(0, 10))

    inner.card_outer = outer
    return inner


def page_header(parent, title, subtitle=None):
    """Заголовок страницы: крупное название и серый подзаголовок."""
    box = tk.Frame(parent, bg=DARK["bg"])
    tk.Label(box, text=title, bg=DARK["bg"], fg=DARK["fg"],
             font=(FONT, 20, "bold"), anchor="w").pack(anchor="w")
    if subtitle:
        tk.Label(box, text=subtitle, bg=DARK["bg"], fg=DARK["fg_dim"],
                 font=(FONT, 10), anchor="w", justify="left").pack(
                     anchor="w", pady=(2, 0))
    return box


def section_label(parent, text, bg=None):
    """Маленькая подпись-раздел внутри карточки (прописными буквами)."""
    return tk.Label(parent, text=str(text).upper(), bg=bg or DARK["bg_card"],
                    fg=DARK["fg_dim"], font=(FONT, 8, "bold"), anchor="w")


def divider(parent, bg=None, pady=(14, 14)):
    """Тонкая линия-разделитель внутри карточки."""
    line = tk.Frame(parent, bg=DARK["border"], height=1)
    line.pack(fill="x", pady=pady)
    return line


def form_row(parent, label, hint=None, bg=None, pady=6, top=False,
             label_w=None):
    """
    Строка формы: слева подпись (и серая подсказка под ней), справа поле.
    Подписи всех строк стоят в одной колонке одной ширины, поэтому поля
    выстраиваются в ровный столбец. Возвращает фрейм для поля.
    top=True — выровнять по верху (для высоких полей, например ползунка).
    """
    bg = bg or DARK["bg_card"]
    lw = label_w or LABEL_W
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x", pady=pady)
    row.columnconfigure(0, minsize=lw)
    row.columnconfigure(1, weight=1)

    left = tk.Frame(row, bg=bg)
    left.grid(row=0, column=0, sticky="nw" if top else "w", padx=(0, 14))
    tk.Label(left, text=label, bg=bg, fg=DARK["fg"], font=(FONT, 10),
             anchor="w", justify="left", wraplength=lw - 14
             ).pack(anchor="w")
    if hint:
        tk.Label(left, text=hint, bg=bg, fg=DARK["fg_dim"],
                 font=(FONT, 9), anchor="w", justify="left",
                 wraplength=lw - 14).pack(anchor="w", pady=(2, 0))

    field = tk.Frame(row, bg=bg)
    field.grid(row=0, column=1, sticky="nwe" if top else "we")
    return field


class ToggleSwitch(tk.Canvas):
    """
    Переключатель-«таблетка»: включён — акцентного цвета с бегунком справа,
    выключен — серый с бегунком слева. Работает через tk.BooleanVar,
    клик по нему переключает значение.
    """
    W, H = 50, 28

    def __init__(self, parent, variable, outer_bg=None):
        self._var = variable
        self._outer = outer_bg or _bg_of(parent)
        super().__init__(parent, width=self.W, height=self.H,
                         bg=self._outer, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.bind("<Button-1>", lambda e: self.toggle())
        self._var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def toggle(self):
        self._var.set(not bool(self._var.get()))

    def _draw(self):
        try:
            on = bool(self._var.get())
            self.delete("all")
            fill = DARK["accent"] if on else DARK["select"]
            _draw_round_rect(self, self.W, self.H, self.H // 2,
                             fill, self._outer)
            r = self.H // 2 - 4
            cx = self.W - self.H // 2 if on else self.H // 2
            cy = self.H / 2
            self.create_oval(cx - r, cy - r, cx + r, cy + r,
                             fill="#ffffff", outline="")
        except Exception:
            pass


def switch_row(parent, title, hint, variable, bg=None, pady=6):
    """
    Строка с переключателем: слева название и пояснение, справа сам
    переключатель. Кликабельна вся строка. Возвращает (строка, переключатель).
    """
    bg = bg or DARK["bg_card"]
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x", pady=pady)
    sw = ToggleSwitch(row, variable, outer_bg=bg)
    sw.pack(side="right", padx=(16, 0))
    text = tk.Frame(row, bg=bg)
    text.pack(side="left", fill="x", expand=True)
    t = tk.Label(text, text=title, bg=bg, fg=DARK["fg"], font=(FONT, 10),
                 anchor="w")
    t.pack(fill="x")
    clickable = [row, text, t]
    if hint:
        h = tk.Label(text, text=hint, bg=bg, fg=DARK["fg_dim"],
                     font=(FONT, 9), justify="left", anchor="w",
                     wraplength=360)
        h.bind("<Configure>",
               lambda e, l=h: l.configure(wraplength=max(160, e.width - 4)))
        h.pack(fill="x", pady=(2, 0))
        clickable.append(h)
    for w in clickable:
        w.configure(cursor="hand2")
        w.bind("<Button-1>", lambda e: sw.toggle())
    return row, sw


class HoverButton(tk.Canvas):
    """Скруглённая кнопка. kind: accent | danger | ghost | soft."""

    def __init__(self, parent, text, command, *, kind="accent",
                 font=None, padx=16, pady=8, radius=10, outer_bg=None,
                 **kw):
        self._kind = kind
        self._text = str(text)
        self._command = command
        self._font = tkfont.Font(parent, font=font or (FONT, 10, "bold"))
        self._padx, self._pady, self._r = padx, pady, radius
        self._outer = outer_bg or _bg_of(parent)
        self._hover = False
        self._pressed = False
        self._disabled = False
        w, h = self._measure()
        super().__init__(parent, width=w, height=h, bg=self._outer,
                         highlightthickness=0, bd=0, cursor="hand2", **kw)
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False,
                                                  pressed=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)
        self._draw()

    def _measure(self):
        w = self._font.measure(self._text) + 2 * self._padx
        h = self._font.metrics("linespace") + 2 * self._pady
        return w, h

    def _colors(self):
        k = self._kind
        if self._disabled:
            return DARK["bg_input"], DARK["fg_dim"]
        base, hi, fg = {
            "accent": (DARK["accent"], DARK["accent_hi"], "#ffffff"),
            "danger": (DARK["danger"], DARK["danger_hi"], "#ffffff"),
            "ghost":  (DARK["bg_input"], DARK["select"], DARK["fg"]),
            "soft":   (DARK["accent_soft"], _mix(DARK["accent_soft"],
                       DARK["accent"], 0.25), DARK["accent"]),
        }.get(k, ("#888888", "#999999", "#ffffff"))
        return (hi if (self._hover or self._pressed) else base), fg

    def _set(self, hover=None, pressed=None):
        if hover is not None:
            self._hover = hover
        if pressed is not None:
            self._pressed = pressed
        self._draw()

    def _draw(self):
        try:
            w, h = self.winfo_width(), self.winfo_height()
            if w < 4 or h < 4:
                w, h = self._measure()
            self.delete("all")
            fill, fg = self._colors()
            _draw_round_rect(self, w, h, self._r, fill, self._outer)
            self.create_text(w / 2, h / 2, text=self._text, fill=fg,
                             font=self._font)
        except Exception:
            pass

    def _release(self, e):
        self._pressed = False
        self._draw()
        if self._disabled:
            return
        if 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height():
            if self._command:
                self._command()

    def invoke(self):
        if not self._disabled and self._command:
            self._command()

    def state_disabled(self, disabled: bool):
        self._disabled = bool(disabled)
        super().configure(cursor="arrow" if disabled else "hand2")
        self._draw()

    # совместимость с ttk/tk-кнопками, которыми пользуется остальной код
    def configure(self, cnf=None, **kw):
        if cnf:
            kw = {**cnf, **kw}
        if not kw:
            return super().configure()
        if "state" in kw:
            self.state_disabled(kw.pop("state") == "disabled")
        if "command" in kw:
            self._command = kw.pop("command")
        kw.pop("fg", None)
        kw.pop("foreground", None)
        if "text" in kw:
            self._text = str(kw.pop("text"))
            w, h = self._measure()
            super().configure(width=w, height=h)
            self._draw()
        if kw:
            super().configure(**kw)
        return None

    config = configure


def thin_progress(parent, height=6):
    """Тонкая полоска прогресса: ttk-полоса обрезается рамкой нужной высоты."""
    box = tk.Frame(parent, bg=DARK["bg_input"], height=height)
    box.pack_propagate(False)
    pb = ttk.Progressbar(box, mode="determinate", maximum=100, value=0)
    pb.pack(fill="x", anchor="n")
    return box, pb


class Pill(tk.Canvas):
    """Маленькая скруглённая «таблетка» со статусом."""

    def __init__(self, parent, text, fg, bg, font=None, padx=14, pady=5,
                 outer_bg=None):
        self._text, self._fg, self._fill = str(text), fg, bg
        self._font = tkfont.Font(parent, font=font or (FONT, 9, "bold"))
        self._padx, self._pady = padx, pady
        self._outer = outer_bg or _bg_of(parent)
        super().__init__(parent, bg=self._outer, highlightthickness=0, bd=0)
        self._fit()
        self.bind("<Configure>", lambda e: self._draw())

    def _fit(self):
        w = self._font.measure(self._text) + 2 * self._padx
        h = self._font.metrics("linespace") + 2 * self._pady
        super().configure(width=w, height=h)
        self._draw()

    def _draw(self):
        try:
            w, h = self.winfo_width(), self.winfo_height()
            if w < 4 or h < 4:
                w = int(self.cget("width"))
                h = int(self.cget("height"))
            self.delete("all")
            _draw_round_rect(self, w, h, h // 2, self._fill, self._outer)
            self.create_text(w / 2, h / 2, text=self._text, fill=self._fg,
                             font=self._font)
        except Exception:
            pass

    def configure(self, cnf=None, **kw):
        if cnf:
            kw = {**cnf, **kw}
        if not kw:
            return super().configure()
        if "text" in kw:
            self._text = str(kw.pop("text"))
        if "fg" in kw:
            self._fg = kw.pop("fg")
        if "bg" in kw:
            self._fill = kw.pop("bg")
        self._fit()
        if kw:
            super().configure(**kw)
        return None

    config = configure


class SliderBar(tk.Canvas):
    """Скруглённый ползунок (замена ttk.Scale)."""

    def __init__(self, parent, from_=0, to=100, command=None, **_kw):
        self._from, self._to = float(from_), float(to)
        self._value = self._from
        self._command = command
        self._release_cb = None
        self._outer = _bg_of(parent)
        super().__init__(parent, height=26, bg=self._outer,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Configure>", lambda e: self._draw())
        super().bind("<ButtonPress-1>", self._drag)
        super().bind("<B1-Motion>", self._drag)
        super().bind("<ButtonRelease-1>", self._release)

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<ButtonRelease-1>":
            self._release_cb = func
            return None
        return super().bind(sequence, func, add)

    def get(self):
        return self._value

    def set(self, value):
        try:
            v = float(value)
        except Exception:
            return
        self._value = max(self._from, min(self._to, v))
        self._draw()

    def _geom(self):
        w = max(self.winfo_width(), 40)
        return 10, w - 10, w

    def _draw(self):
        try:
            x0, x1, w = self._geom()
            h = 26
            self.delete("all")
            span = (self._to - self._from) or 1.0
            frac = (self._value - self._from) / span
            x = x0 + (x1 - x0) * frac
            _draw_round_rect(self, w, 6, 3, DARK["bg_input"], self._outer,
                             oy=10)
            if x > x0 + 4:
                _draw_round_rect(self, int(x), 6, 3, DARK["accent"],
                                 DARK["bg_input"], oy=10)
            self.create_oval(x - 9, h / 2 - 9, x + 9, h / 2 + 9,
                             fill=DARK["fg"], outline=self._outer, width=3)
            self.create_oval(x - 4, h / 2 - 4, x + 4, h / 2 + 4,
                             fill=DARK["accent"], outline="")
        except Exception:
            pass

    def _drag(self, e):
        x0, x1, _w = self._geom()
        frac = max(0.0, min(1.0, (e.x - x0) / float(x1 - x0)))
        self._value = self._from + (self._to - self._from) * frac
        self._draw()
        if self._command:
            self._command(self._value)

    def _release(self, e):
        if self._release_cb:
            self._release_cb(e)


class AccountList(tk.Canvas):
    """Список аккаунтов с карточками-строками (замена tk.Listbox)."""
    ROW_H = 46
    GAP = 6

    def __init__(self, parent, **kw):
        self._outer = _bg_of(parent)
        super().__init__(parent, bg=self._outer, highlightthickness=0,
                         bd=0, **kw)
        self._rows = []          # (nick, active, sub)
        self._sel = None
        self._dbl = None
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._click)
        # Настоящая привязка Tk: переопределённый bind() только запоминает
        # обработчик страницы в _dbl и сам событие не привязывает.
        tk.Canvas.bind(self, "<Double-Button-1>", self._double)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda e: self.yview_scroll(-1, "units"))
        self.bind("<Button-5>", lambda e: self.yview_scroll(1, "units"))

    # --- API, совместимый с Listbox ---
    def curselection(self):
        return (self._sel,) if self._sel is not None else ()

    def selection_set(self, i):
        if 0 <= i < len(self._rows):
            self._sel = i
            self._draw()

    def delete(self, first, last=None):
        self._rows = []
        self._sel = None
        self._draw()

    def insert(self, index, nick, active=False, sub=""):
        self._rows.append((nick, bool(active), sub))
        self._draw()

    def size(self):
        return len(self._rows)

    def get(self, i, j=None):
        return self._rows[i][0]

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<Double-Button-1>" and func is not None \
                and sequence not in ("<<x>>",):
            self._dbl = func
            return None
        return super().bind(sequence, func, add)

    # --- рисование ---
    def _draw(self):
        try:
            w = max(self.winfo_width(), 60)
            self.delete_all = None
            tk.Canvas.delete(self, "all")
            step = self.ROW_H + self.GAP
            for i, (nick, active, sub) in enumerate(self._rows):
                y = i * step
                sel = (i == self._sel)
                fill = DARK["accent_soft"] if sel else DARK["bg_input"]
                _draw_round_rect(self, w - 2, self.ROW_H, 10, fill,
                                 self._outer, oy=y)
                if sel:
                    self.create_rectangle(0, y + 12, 3, y + self.ROW_H - 12,
                                          fill=DARK["accent"], outline="")
                cy = y + self.ROW_H / 2
                if active:
                    self.create_text(20, cy, text="★",
                                     fill=DARK["accent"], font=(FONT, 12))
                else:
                    self.create_oval(16, cy - 3, 22, cy + 3,
                                     fill=DARK["select"], outline="")
                self.create_text(38, cy, text=nick, anchor="w",
                                 fill=DARK["fg"], font=(FONT, 12, "bold"))
                if sub:
                    self.create_text(w - 16, cy, text=sub, anchor="e",
                                     fill=DARK["fg_dim"], font=(FONT, 10))
            total = max(len(self._rows) * step, 1)
            self.configure(scrollregion=(0, 0, w, total))
        except Exception:
            pass

    def _row_at(self, e):
        y = self.canvasy(e.y)
        i = int(y // (self.ROW_H + self.GAP))
        return i if 0 <= i < len(self._rows) else None

    def _click(self, e):
        i = self._row_at(e)
        if i is None:
            return
        self._sel = i
        self._draw()
        self.event_generate("<<ListboxSelect>>")

    def _double(self, e):
        self._click(e)
        if self._dbl and self._sel is not None:
            self._dbl(e)

    def _wheel(self, e):
        if e.delta:
            self.yview_scroll(-1 if e.delta > 0 else 1, "units")


def _cl(parent, **kw):
    """ttk.Label на фоне карточки."""
    kw.setdefault("style", "Card.TLabel")
    return ttk.Label(parent, **kw)


def draw_icon(cv, kind, cx, cy, color, size=18):
    """Простые значки из линий и фигур — не зависят от шрифтов."""
    s = size / 2.0
    lw = 2
    if kind == "play":
        cv.create_polygon(cx - s * 0.55, cy - s * 0.75, cx - s * 0.55,
                          cy + s * 0.75, cx + s * 0.8, cy, fill=color,
                          outline=color)
    elif kind == "dual":
        for dx in (-1, 1):
            x0 = cx + dx * s * 0.52
            cv.create_rectangle(x0 - s * 0.5, cy - s * 0.55, x0 + s * 0.5,
                                cy + s * 0.35, outline=color, width=lw)
            cv.create_line(x0 - s * 0.25, cy + s * 0.7, x0 + s * 0.25,
                           cy + s * 0.7, fill=color, width=lw)
    elif kind == "server":
        for k in (-1, 0, 1):
            y = cy + k * s * 0.62
            cv.create_rectangle(cx - s * 0.85, y - s * 0.22, cx + s * 0.85,
                                y + s * 0.22, outline=color, width=lw)
            cv.create_oval(cx + s * 0.45, y - 1.5, cx + s * 0.45 + 3, y + 1.5,
                           fill=color, outline=color)
    elif kind == "news":
        # газетный лист: рамка и строки текста (заголовок + две колонки)
        cv.create_rectangle(cx - s * 0.85, cy - s * 0.8, cx + s * 0.85,
                            cy + s * 0.8, outline=color, width=lw)
        cv.create_line(cx - s * 0.5, cy - s * 0.42, cx + s * 0.5,
                       cy - s * 0.42, fill=color, width=lw)
        cv.create_line(cx - s * 0.5, cy + s * 0.02, cx - s * 0.05,
                       cy + s * 0.02, fill=color, width=lw)
        cv.create_line(cx + s * 0.12, cy + s * 0.02, cx + s * 0.5,
                       cy + s * 0.02, fill=color, width=lw)
        cv.create_line(cx - s * 0.5, cy + s * 0.44, cx - s * 0.05,
                       cy + s * 0.44, fill=color, width=lw)
        cv.create_line(cx + s * 0.12, cy + s * 0.44, cx + s * 0.5,
                       cy + s * 0.44, fill=color, width=lw)
    elif kind == "user":
        cv.create_oval(cx - s * 0.38, cy - s * 0.85, cx + s * 0.38,
                       cy - s * 0.1, outline=color, width=lw)
        cv.create_arc(cx - s * 0.85, cy + s * 0.15, cx + s * 0.85,
                      cy + s * 1.5, start=0, extent=180, style="arc",
                      outline=color, width=lw)
    elif kind == "gear":
        for k, kx in ((-1, -0.35), (0, 0.4), (1, -0.1)):
            y = cy + k * s * 0.62
            cv.create_line(cx - s * 0.85, y, cx + s * 0.85, y, fill=color,
                           width=lw)
            cv.create_oval(cx + kx * s - 3, y - 3, cx + kx * s + 3, y + 3,
                           fill=DARK["side_bg"], outline=color, width=lw)


# прежнее имя класса — на случай внешних обращений
_ToggleSwitch = ToggleSwitch

__all__ = [n for n in dir() if not n.startswith("__")]