"""
Оформление скина по нику: свой фон и цвета для игроков сервера.
У остальных ников — спокойный серый стиль.

Как добавить или поменять стиль: строка в NICK_STYLES (ник строчными
буквами: акцент, цвет верха фона, рисунок). Рисунок — функция
_bg_* ниже; она рисует на холсте позади скина.
"""
import math
from .common import *
from .skins import S3D_CH, S3D_CW, S3D_FEET_Y, S3D_TOP

# ник -> (акцент, цвет верха фона, имя рисунка)
NICK_STYLES = {
    "ivanvan25":        ("#e0a84a", "#4a3718", "gears"),
    "$teve":            ("#45c4ff", "#0f3f66", "blueprint"),
    "ula":              ("#ff8fc7", "#5a2a55", "flowers"),
    "sta11n":           ("#ff5a45", "#57201a", "bricks"),
    "romanigroman0512": ("#b0303a", "#3b404e", "street"),
    "mikhanloman4":     ("#c9b68a", "#3d3a2c", "ruins"),
    "conx_west":        ("#ffab40", "#6b2a12", "crooked"),
    "dimondemon7817":   ("#5ff0e0", "#4a1420", "diamonds"),
    "artemka1l":        ("#7ddc6a", "#1d4a3a", "hills"),
    "_creature_dvd":    ("#b58cff", "#1c1c48", "disc"),
}

# всё, чего нет в списке
DEFAULT_STYLE = ("#9aa0ad", "#2e3038", None)

RING = 2             # толщина цветной рамки вокруг головы, пикселей


def nick_style(nick):
    """Стиль ника (регистр не важен, как и в самом Minecraft)."""
    return NICK_STYLES.get(str(nick or "").strip().lower(), DEFAULT_STYLE)


# ================= РИСУНКИ ФОНА =================
# Все принимают (cv, w, h, fy, c): холст, его размер, строку «пола» и
# функцию c(цвет, сила) — цвет, приглушённый к фону холста в этой точке.
# Середину занимает персонаж, поэтому детали держатся ближе к краям.
TAG = "nickbg"


def _rect(cv, x0, y0, x1, y1, fill="", outline="", width=1):
    cv.create_rectangle(x0, y0, x1, y1, fill=fill, outline=outline,
                        width=width, tags=TAG)


def _oval(cv, x0, y0, x1, y1, fill="", outline="", width=1):
    cv.create_oval(x0, y0, x1, y1, fill=fill, outline=outline,
                   width=width, tags=TAG)


def _line(cv, *xy, fill, width=1):
    cv.create_line(*xy, fill=fill, width=width, tags=TAG)


def _poly(cv, *xy, fill="", outline=""):
    cv.create_polygon(*xy, fill=fill, outline=outline, tags=TAG)


def _text(cv, x, y, text, fill, size, font=None):
    cv.create_text(x, y, text=text, fill=fill, tags=TAG,
                   font=(font or FONT, size, "bold"))


def _gear(cv, x, y, r, color, hole):
    pts = []
    teeth = 8
    for i in range(teeth * 4):
        a = 2 * math.pi * i / (teeth * 4)
        rr = r if i % 4 in (0, 1) else r * 0.76
        pts += [x + rr * math.cos(a), y + rr * math.sin(a)]
    _poly(cv, *pts, fill=color)
    _oval(cv, x - r * 0.34, y - r * 0.34, x + r * 0.34, y + r * 0.34,
          fill=hole)


def _bg_gears(cv, w, h, fy, c):
    """Латунные шестерни из Create и приглашение терминала."""
    brass = "#e0a84a"
    for x, y, r in ((12, h * .16, 34), (w - 8, h * .44, 40),
                    (w - 30, h * .10, 17), (8, h * .66, 22)):
        _gear(cv, x, y, r, c(brass, .34), c(brass, .06))
    _text(cv, 30, h * .82, ">_", c("#6dff8a", .60), 12, "Consolas")


def _bg_blueprint(cv, w, h, fy, c):
    """Чертёж: сетка и каркас постройки."""
    blue = "#45c4ff"
    for x in range(11, w, 24):
        _line(cv, x, 0, x, fy, fill=c(blue, .16))
    for y in range(12, int(fy), 24):
        _line(cv, 0, y, w, y, fill=c(blue, .16))
    ink = c("#bfe9ff", .45)
    for x0, y0 in ((12, h * .14), (w - 46, h * .52)):
        _rect(cv, x0, y0, x0 + 26, y0 + 26, outline=ink)
        _rect(cv, x0 + 9, y0 - 9, x0 + 35, y0 + 17, outline=ink)
        for dx, dy in ((0, 0), (26, 0), (0, 26), (26, 26)):
            _line(cv, x0 + dx, y0 + dy, x0 + dx + 9, y0 + dy - 9, fill=ink)


def _bg_flowers(cv, w, h, fy, c):
    """Цветы и искорки."""
    def flower(x, y, r, color):
        for i in range(5):
            a = 2 * math.pi * i / 5 - math.pi / 2
            px, py = x + r * math.cos(a), y + r * math.sin(a)
            _oval(cv, px - r * .7, py - r * .7, px + r * .7, py + r * .7,
                  fill=c(color, .70))
        _oval(cv, x - r * .5, y - r * .5, x + r * .5, y + r * .5,
              fill=c("#ffe27a", .85))

    for x, y, r, col in ((24, h * .14, 9, "#ff8fc7"),
                         (w - 22, h * .26, 7, "#c9a2ff"),
                         (18, h * .55, 6, "#c9a2ff"),
                         (w - 20, h * .66, 10, "#ff8fc7"),
                         (26, fy - 6, 6, "#ffffff")):
        flower(x, y, r, col)
    for x, y in ((w - 40, h * .08), (38, h * .33), (w - 16, h * .46),
                 (14, h * .76)):
        _poly(cv, x, y - 7, x + 2, y - 2, x + 7, y, x + 2, y + 2,
              x, y + 7, x - 2, y + 2, x - 7, y, x - 2, y - 2,
              fill=c("#ffffff", .55))


def _bg_bricks(cv, w, h, fy, c):
    """Кирпичная стена, заводские трубы и красная звезда."""
    bh, bw = 14, 32
    top = int(h * .46)
    for row, y in enumerate(range(top, int(fy), bh)):
        for x in range(-(row % 2) * bw // 2, w, bw):
            shade = .30 if (x // bw + row) % 3 else .40
            _rect(cv, x + 1, y + 1, x + bw - 1, min(y + bh - 1, fy),
                  fill=c("#c8553a", shade))
    for x, ht in ((14, .20), (36, .29), (w - 30, .25)):
        y = h * ht
        _rect(cv, x, y, x + 14, top, fill=c("#a8432e", .45))
        _rect(cv, x - 2, y, x + 16, y + 5, fill=c("#d8d0c8", .35))
        for k, r in ((1, 6), (2, 8)):
            _oval(cv, x + 4 + k * 7 - r, y - k * 11 - r,
                  x + 4 + k * 7 + r, y - k * 11 + r,
                  fill=c("#b9b2b0", .22))
    sx, sy, r = w - 28, h * .11, 15
    pts = []
    for i in range(10):
        a = math.pi * i / 5 - math.pi / 2
        rr = r if i % 2 == 0 else r * .42
        pts += [sx + rr * math.cos(a), sy + rr * math.sin(a)]
    _poly(cv, *pts, fill=c("#ff3b2f", .95), outline=c("#ffd54a", .9))


def _bg_street(cv, w, h, fy, c):
    """Серьёзный человек: ночной город, чёрное купе, пистолет и сигара."""
    k = 1.0 if h > 250 else 0.7          # на маленьком холсте всё мельче
    black = "#000000"
    steel = "#b9bec8"

    # --- силуэт ночного города ---
    base_y = fy - 26 * k
    for x, bw, ht in ((0, 13, .56), (11, 14, .38), (25, 13, .47), (38, 26, .26),
                      (62, 30, .20), (90, 22, .30), (110, 28, .23),
                      (136, 20, .38), (154, 14, .50), (166, 12, .41),
                      (176, 14, .60)):
        _rect(cv, x, base_y - h * ht, x + bw, base_y, fill=c(black, .48))
    for x, up in ((7, .38), (14, .24), (29, .27), (168, .42), (178, .30),
                  (161, .18), (142, .31)):
        y = base_y - h * up
        _rect(cv, x, y, x + 2, y + 3, fill=c("#d9b77a", .45))

    # --- чёрное купе (вид сбоку, нос справа) ---
    wb = fy - 6 * k                      # низ колёс
    left, width = 3, w - 6

    def body(points):
        out = []
        for u, up in points:
            out += [left + u * width, wb - up * k]
        return out

    top = ((0, 30), (.02, 40), (.13, 43), (.21, 45), (.34, 61), (.43, 65),
           (.55, 63), (.69, 46), (.84, 42), (.96, 36), (1.0, 27))
    _poly(cv, *body(top + ((.99, 13), (.94, 10), (.06, 10), (0, 16))),
          fill=c("#07080b", .96))
    _line(cv, *body(top), fill=c(steel, .60))          # блик по контуру
    _poly(cv, *body(((.25, 46), (.35, 58), (.43, 61), (.54, 60),
                     (.65, 46))), fill=c("#39424f", .80))
    _line(cv, *body(((.47, 61), (.46, 45))), fill=c("#07080b", 1.0), width=3)
    _line(cv, *body(((.06, 29), (.50, 31), (.95, 27))), fill=c(steel, .25))
    _line(cv, *body(((.005, 33), (.07, 34))), fill=c("#d0202c", .95), width=3)
    _line(cv, *body(((.91, 31), (.985, 28))), fill=c("#eef2ff", .95), width=2)

    r = 15 * k
    for u in (.19, .81):
        x = left + u * width
        _oval(cv, x - r - 3, wb - 2 * r - 3, x + r + 3, wb + 3,
              fill=c(black, .90))
        _oval(cv, x - r, wb - 2 * r, x + r, wb, fill=c("#111217", .98))
        hub = r * .62
        _oval(cv, x - hub, wb - r - hub, x + hub, wb - r + hub,
              outline=c(steel, .60))
        for i in range(5):
            a = 2 * math.pi * i / 5 - math.pi / 2
            _line(cv, x, wb - r, x + hub * math.cos(a),
                  wb - r + hub * math.sin(a), fill=c(steel, .45))
        _oval(cv, x - 2, wb - r - 2, x + 2, wb - r + 2, fill=c(steel, .70))

    # линия асфальта, на которой стоит машина
    _line(cv, 0, wb + 1, w, wb + 1, fill=c(steel, .18))


def _fg_street(cv, w, h, fy, c):
    """Пистолет и сигара лежат на земле перед подставкой."""
    k = 1.0 if h > 250 else 0.7
    black = "#000000"

    # --- пистолет плашмя (слева), сплюснут по высоте — вид чуть сверху ---
    gx, gy = 7, fy + 14 * k

    def gun(*xy):
        return [gx + v * k if i % 2 == 0 else gy + v * k * 0.6
                for i, v in enumerate(xy)]

    _oval(cv, gx - 3, gy + 6 * k, gx + 46 * k, gy + 23 * k,
          fill=c(black, .45))
    metal = c("#868c98", .80)
    _poly(cv, *gun(3, 4, 5, 2, 47, 2, 48, 3, 48, 11, 38, 11, 38, 15,
                   31, 16, 29, 22, 21, 22, 18, 20, 13, 34, 1, 32, 6, 17,
                   5, 13, 1, 12, 3, 10), fill=metal)
    _poly(cv, *gun(20, 14, 28, 14, 27, 19, 21, 19), fill=c(black, .55))
    _line(cv, *gun(23, 14, 22, 18), fill=metal)                  # спуск
    _line(cv, *gun(4, 10, 47, 10), fill=c(black, .60))           # затвор
    for x in (7, 10, 13):
        _line(cv, *gun(x, 3, x, 9), fill=c(black, .50))
    _line(cv, *gun(5, 3, 46, 3), fill=c("#e6e9f0", .55))

    # --- сигара с тонким дымом (справа) ---
    x0, y0 = w - 48 * k, fy + 27 * k
    x1, y1 = w - 12, y0 - 5 * k
    t = 3 * k                            # половина толщины
    _oval(cv, x0 - 3, y0 - 2 * k, x1 + 4, y0 + 5 * k, fill=c(black, .45))
    _poly(cv, x0, y0 - t, x1, y1 - t, x1, y1 + t, x0, y0 + t,
          fill=c("#7a4d2c", .95))
    bx, by = x0 + (x1 - x0) * .28, y0 + (y1 - y0) * .28
    _line(cv, bx, by - t, bx, by + t, fill=c("#b59a5c", .85), width=3)
    _rect(cv, x1 - 3, y1 - t, x1, y1 + t, fill=c("#9b9b9b", .80))
    _rect(cv, x1, y1 - t + 1, x1 + 2, y1 + t - 1, fill=c("#ff5a26", .95))
    for shift, strength, height in ((0, .35, 34), (-5, .20, 24)):
        sx, sy = x1 + shift * k, y1 - 5 * k
        cv.create_line(
            sx, sy, sx - 6 * k, sy - height * .3 * k,
            sx + 3 * k, sy - height * .6 * k, sx - 5 * k, sy - height * k,
            smooth=True, fill=c("#dfe2ea", strength), tags=TAG)


def _bg_ruins(cv, w, h, fy, c):
    """Старые колонны, мох и песочные часы."""
    stone = "#c9b68a"

    def column(x, top, broken):
        _rect(cv, x, top, x + 20, fy, fill=c(stone, .28))
        for dx in (5, 10, 15):
            _line(cv, x + dx, top + 4, x + dx, fy, fill=c(stone, .12))
        if broken:
            _poly(cv, x, top, x + 6, top - 9, x + 11, top - 2,
                  x + 20, top - 12, x + 20, top, fill=c(stone, .28))
        else:
            _rect(cv, x - 4, top - 8, x + 24, top, fill=c(stone, .40))
        _rect(cv, x - 4, fy - 8, x + 24, fy, fill=c(stone, .40))
        for dx, dy, r in ((2, .30, 5), (15, .62, 6), (4, .80, 4)):
            y = top + (fy - top) * dy
            _oval(cv, x + dx - r, y - r, x + dx + r, y + r,
                  fill=c("#6f9a4a", .45))

    column(8, h * .24, False)
    column(w - 28, h * .46, True)
    x, y = w - 24, h * .13
    ink = c(stone, .85)
    _poly(cv, x - 9, y - 13, x + 9, y - 13, x, y, fill=c(stone, .35),
          outline=ink)
    _poly(cv, x - 9, y + 13, x + 9, y + 13, x, y, fill=c(stone, .65),
          outline=ink)


def _bg_crooked(cv, w, h, fy, c):
    """Кривой дом, как в «Привет, сосед»."""
    wall = ("#d9482f", "#e8892b", "#d6b03a")

    def block(pts, color):
        _poly(cv, *pts, fill=c(color, .42), outline=c("#000000", .5))

    block((2, fy, 6, h * .50, 46, h * .53, 40, fy), wall[0])
    block((0, h * .50, 4, h * .34, 52, h * .30, 50, h * .53), wall[1])
    block((-4, h * .34, 24, h * .17, 60, h * .31), wall[2])
    block((w - 42, fy, w - 48, h * .42, w - 8, h * .39, w - 3, fy), wall[1])
    block((w - 56, h * .42, w - 30, h * .22, w - 2, h * .40), wall[0])
    block((w - 22, h * .29, w - 25, h * .10, w - 10, h * .08,
           w - 12, h * .33), wall[2])
    lit = c("#ffeaa6", .90)
    for x, y in ((14, h * .39), (18, h * .62), (w - 32, h * .52),
                 (w - 26, h * .70)):
        _poly(cv, x, y, x + 12, y - 3, x + 14, y + 11, x + 1, y + 12,
              fill=lit)
    _text(cv, 30, h * .09, "?!", c("#ffd06a", .95), 14)


def _bg_diamonds(cv, w, h, fy, c):
    """Алмазы и угольки."""
    def gem(x, y, r):
        _poly(cv, x - r, y, x - r * .5, y - r * .6, x + r * .5, y - r * .6,
              x + r, y, x, y + r, fill=c("#5ff0e0", .70),
              outline=c("#e0fffb", .8))
        _line(cv, x - r, y, x + r, y, fill=c("#e0fffb", .6))

    for x, y, r in ((24, h * .16, 13), (w - 22, h * .30, 10),
                    (18, h * .52, 8), (w - 24, h * .62, 14)):
        gem(x, y, r)
    for x, y in ((14, h * .70), (30, h * .78), (w - 14, h * .76),
                 (w - 40, h * .12), (40, h * .34), (w - 16, h * .48)):
        _rect(cv, x, y, x + 4, y + 4, fill=c("#ff4a3d", .85))


def _bg_hills(cv, w, h, fy, c):
    """Холмы из блоков и квадратное солнце."""
    _rect(cv, w - 36, h * .08, w - 16, h * .08 + 20, fill=c("#ffe27a", .80))
    step = 19
    heights = (6, 5, 4, 2, 1, 1, 2, 3, 5, 6)
    for i, n in enumerate(heights):
        x = i * step
        top = fy - n * step
        _rect(cv, x, top, x + step, fy, fill=c("#8a6238", .35))
        _rect(cv, x, top, x + step, top + 6, fill=c("#7ddc6a", .65))
    for x, y in ((14, h * .18), (w - 62, h * .26)):
        _rect(cv, x, y, x + 30, y + 8, fill=c("#ffffff", .22))
        _rect(cv, x + 8, y - 6, x + 22, y, fill=c("#ffffff", .22))


def _bg_disc(cv, w, h, fy, c):
    """Дорожки диска и радужные блики."""
    cx, cy = w / 2, h * .42
    for r in range(34, 150, 14):
        _oval(cv, cx - r, cy - r, cx + r, cy + r,
              outline=c("#b58cff", .22))
    for i, col in enumerate(("#ff6b6b", "#ffd93d", "#6dff8a", "#45c4ff",
                             "#b58cff")):
        for start in (32, 212):
            r = 62 + i * 6
            cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=start,
                          extent=38, style="arc", outline=c(col, .60),
                          width=4, tags=TAG)
    _oval(cv, 8, h * .07, 48, h * .07 + 18, outline=c("#ffffff", .5))
    _text(cv, 28, h * .07 + 9, "DVD", c("#ffffff", .70), 8)


_PATTERNS = {
    "gears": _bg_gears, "blueprint": _bg_blueprint, "flowers": _bg_flowers,
    "bricks": _bg_bricks, "street": _bg_street, "ruins": _bg_ruins,
    "crooked": _bg_crooked, "diamonds": _bg_diamonds, "hills": _bg_hills,
    "disc": _bg_disc,
}

# то, что лежит перед подставкой (рисуется поверх ровного низа)
_FRONT = {"street": _fg_street}


def draw_backdrop(cv, w, h, floor_y, nick):
    """
    Рисует фон и подставку для ника (всё с тегом TAG).
    Без ника — серый фон.
    """
    accent, top, pattern = nick_style(nick)
    card = DARK["bg_card"]
    cv.delete(TAG)

    def base(y):
        """Цвет фона на высоте y: сверху цвет стиля, снизу цвет карточки."""
        t = max(0.0, min(1.0, y / float(floor_y)))
        return _mix(top, card, t * 0.85)

    step = 4
    for y in range(0, h, step):
        _rect(cv, 0, y, w, y + step,
              fill=base(y) if y < floor_y + 14 else card)

    def c(color, strength):
        return _mix(base(h * 0.45), color, strength)

    draw = _PATTERNS.get(pattern)
    if draw:
        try:
            draw(cv, w, h, floor_y, c)
        except Exception as e:
            core.log_exception(f"nick_backdrop_{pattern}", e)

    # низ под подставкой — ровный
    _rect(cv, 0, floor_y + 8, w, h, fill=card)

    cx = w // 2
    rx = 60 if h > 250 else 44
    ry = 13 if h > 250 else 8
    _oval(cv, cx - rx - 6, floor_y - ry + 8, cx + rx + 6, floor_y + ry + 9,
          fill=_mix(card, "#000000", 0.5))
    _oval(cv, cx - rx, floor_y - ry, cx + rx, floor_y + ry,
          fill=_mix(card, accent, 0.14), outline=_mix(card, accent, 0.75),
          width=2)

    front = _FRONT.get(pattern)
    if front:
        try:
            front(cv, w, h, floor_y,
                  lambda color, strength: _mix(card, color, strength))
        except Exception as e:
            core.log_exception(f"nick_front_{pattern}", e)

    # скруглённые углы: закрашиваем всё, что выступает за дугу
    r = 14
    for x0, y0, sx, sy in ((0, 0, 1, 1), (w, 0, -1, 1),
                           (0, h, 1, -1), (w, h, -1, -1)):
        pts = [x0, y0]
        for i in range(7):
            a = math.pi / 2 * i / 6
            pts += [x0 + sx * r * (1 - math.sin(a)),
                    y0 + sy * r * (1 - math.cos(a))]
        _poly(cv, *pts, fill=card)


# ================= ПОДКЛЮЧЕНИЕ К СТРАНИЦАМ =================
class _CanvasPicture:
    """
    Замена tk.Label в панели скина: понимает configure(image=, text=),
    но показывает всё на холсте — поверх фона.
    """

    def __init__(self, canvas, image_item, text_item):
        self.canvas = canvas
        self._image_item = image_item
        self._text_item = text_item

    def configure(self, image=None, text=None):
        if image is not None:
            self.canvas.itemconfigure(self._image_item, image=image)
        if text is not None:
            self.canvas.itemconfigure(self._text_item, text=text)


class NickStyleMixin:
    """
    Надстройка над SkinsMixin: в списке базовых классов LauncherGUI стоит
    перед ним.
    """
    ACC_W, ACC_H = 190, 186          # холст на странице «Аккаунты»

    # ---------- страница «Аккаунты» ----------
    def _build_skin_panel(self, parent):
        super()._build_skin_panel(parent)
        old = self.skin_img_label
        stage = old.master
        old.destroy()
        w, h = self.ACC_W, self.ACC_H
        stage.configure(width=w, height=h)
        cv = tk.Canvas(stage, width=w, height=h, bg=DARK["bg_card"],
                       highlightthickness=0, bd=0)
        cv.pack()
        image_item = cv.create_image(w // 2, 86)
        text_item = cv.create_text(
            w // 2, 86, text="", fill=DARK["fg"], font=(FONT, 10),
            justify="center", width=140)
        self.skin_img_label = _CanvasPicture(cv, image_item, text_item)
        self._acc_decor = None
        self._decorate_account("")

    def _decorate_account(self, nick):
        pic = getattr(self, "skin_img_label", None)
        if not isinstance(pic, _CanvasPicture) or nick == self._acc_decor:
            return
        self._acc_decor = nick
        cv = pic.canvas
        draw_backdrop(cv, self.ACC_W, self.ACC_H, 166, nick)
        cv.tag_lower(TAG)

    def _update_skin_panel(self):
        try:
            if hasattr(self, "skin_img_label"):
                nick = self._skin_panel_nick()
                self._decorate_account(nick)
                self.skin_nick_label.configure(fg=self._nick_color(nick))
        except Exception as e:
            core.log_exception("nick_style_account", e)
        super()._update_skin_panel()

    # ---------- страница «Игра» ----------
    def _build_skin3d(self, parent):
        super()._build_skin3d(parent)
        self._play_decor = None
        self._decorate_play("")

    def _decorate_play(self, nick):
        cv = getattr(self, "_s3d_canvas", None)
        if cv is None or nick == getattr(self, "_play_decor", None):
            return
        self._play_decor = nick
        floor_y = S3D_TOP + S3D_FEET_Y
        draw_backdrop(cv, S3D_CW, S3D_CH, floor_y, nick)
        # фон встаёт поверх прежнего свечения, скин и сообщения — над ним
        cv.tag_raise(self._s3d_item)
        cv.tag_raise(self._s3d_text)

    def _update_skin3d(self):
        try:
            nick = self.settings.get("active_account") or ""
            self._decorate_play(nick)
            if hasattr(self, "play_skin_nick"):
                self.play_skin_nick.configure(fg=self._nick_color(nick))
        except Exception as e:
            core.log_exception("nick_style_play", e)
        super()._update_skin3d()

    # ---------- головы (меню, «Два экрана») ----------
    def _make_head_label(self, parent, getter, size=32, bg=None):
        frame = super()._make_head_label(parent, getter, size=size, bg=bg)
        gray = DEFAULT_STYLE[0]
        frame.configure(width=size + 2 * RING, height=size + 2 * RING,
                        highlightthickness=RING, highlightbackground=gray,
                        highlightcolor=gray)
        return frame

    def _refresh_heads(self):
        super()._refresh_heads()
        for label, getter, _size in list(self._head_labels):
            try:
                color = nick_style(getter())[0]
                label.master.configure(highlightbackground=color,
                                       highlightcolor=color)
            except Exception as e:
                core.log_exception("nick_style_head", e)

    @staticmethod
    def _nick_color(nick):
        style = nick_style(nick)
        if style is DEFAULT_STYLE:
            return DARK["fg"]
        return _mix(style[0], "#ffffff", 0.25)
