"""Скины и головы аккаунтов; большая 3D-модель скина на главной странице."""
import io
import math
import collections
from .common import *

# Pillow ускоряет отрисовку 3D-модели в десятки раз. Без него всё работает
# (чистый Python), но медленнее и грубее — см. S3D_FRAMES.
try:
    from PIL import Image as _PIL
    from PIL import PngImagePlugin as _PIL_PNG   # noqa: F401  (чтобы PyInstaller
    #                                              взял PNG-плагин в exe)
    _PIL_AFFINE = getattr(getattr(_PIL, "Transform", _PIL), "AFFINE")
    _PIL_NEAREST = getattr(getattr(_PIL, "Resampling", _PIL), "NEAREST")
    _PIL_BOX = getattr(getattr(_PIL, "Resampling", _PIL), "BOX")
    HAVE_PIL = True
except Exception:                      # Pillow не установлен
    _PIL = None
    HAVE_PIL = False


# ================= 3D-ВИД СКИНА =================
# Скин собирается из коробок — голова, тело, руки, ноги и внешний слой
# поверх них — и рисуется под любым углом с освещением. Камера
# ортографическая: каждая грань ложится на экран параллелограммом, то есть
# это аффинное преобразование текстуры. С Pillow его делает быстрый код на
# C; без Pillow то же самое считает запасной рендерер на чистом Python.
# Кадры вращения готовятся в фоне, а на холсте просто сменяют друг друга.
S3D_W, S3D_H = 176, 316          # размер кадра, пикселей
S3D_SCALE = 8.8                  # пикселей на единицу модели
S3D_PITCH = 12.0                 # камера чуть сверху, градусы
S3D_FRAMES = 180 if HAVE_PIL else 90   # кадров на оборот (2° / 4°)
S3D_BASE_YAW = 28.0              # стартовый ракурс (три четверти)
S3D_FEET_Y = int(S3D_H / 2 + 16 * math.cos(math.radians(S3D_PITCH))
                 * S3D_SCALE)    # строка кадра, где стоят ноги

_S3D_CLEAR = (0, 0, 0, 0)
_S3D_LIGHT = (-0.35, 0.55, 0.76)     # свет: сверху-слева-спереди
_S3D_ARM_SWING = 7.0                 # лёгкий шаг: руки и ноги в разные
_S3D_LEG_SWING = 6.0                 # стороны, чтобы поза была живой


def _s3d_mirror_box(g, src, dst, w, h, d):
    """Копирует развёртку коробки зеркально (левая нога/рука из правой)."""
    sx, sy = src
    dx, dy = dst
    faces = {
        "front": (d, d, w, h), "back": (2 * d + w, d, w, h),
        "top": (d, 0, w, d), "bottom": (d + w, 0, w, d),
        "right": (0, d, d, h), "left": (d + w, d, d, h),
    }
    swap = {"right": "left", "left": "right"}
    for name, (fx, fy, fw, fh) in faces.items():
        sx2, sy2 = faces[swap.get(name, name)][:2]
        for j in range(fh):
            srow = g[sy + sy2 + j]
            drow = g[dy + fy + j]
            for i in range(fw):
                drow[dx + fx + i] = srow[sx + sx2 + fw - 1 - i]


def _s3d_pixels(png_bytes):
    """PNG скина -> строки пикселей (r, g, b, a) шириной 64 (64x64 или 64x32)."""
    if HAVE_PIL:
        im = _PIL.open(io.BytesIO(png_bytes)).convert("RGBA")
        w, h = im.size
        if w < 64 or w % 64 != 0 or h not in (w, w // 2):
            raise ValueError("нестандартный размер скина")
        if w > 64:                   # HD -> обычные 64 пикселя по ширине
            im = im.resize((64, h * 64 // w), _PIL_NEAREST)
        raw = im.tobytes()
        flat = list(zip(raw[0::4], raw[1::4], raw[2::4], raw[3::4]))
        return [flat[y * 64:(y + 1) * 64] for y in range(im.size[1])]
    w, h, px = core._png_decode(png_bytes)
    if w < 64 or w % 64 != 0 or h not in (w, w // 2):
        raise ValueError("нестандартный размер скина")
    s = w // 64
    if s > 1:                        # HD -> обычные 64 пикселя по ширине
        off = s // 2
        px = [row[off::s] for row in px[off::s]]
    return px


def _s3d_grid(png_bytes):
    """PNG скина -> (сетка 64x64 из (r, g, b, a), тонкие_руки)."""
    px = _s3d_pixels(png_bytes)
    legacy = len(px) < 64            # старый формат 64x32
    grid = [list(row) for row in px]
    while len(grid) < 64:
        grid.append([_S3D_CLEAR] * 64)
    slim = False
    if legacy:
        # у старого формата левых руки и ноги нет — это зеркало правых
        _s3d_mirror_box(grid, (0, 16), (16, 48), 4, 12, 4)
        _s3d_mirror_box(grid, (40, 16), (32, 48), 4, 12, 4)
    else:
        slim = all(grid[y][47][3] == 0 for y in range(20, 32))
    return grid, slim


def _s3d_parts(slim):
    """
    Коробки модели. Каждая: ((u, v) в текстуре, (ширина, высота, глубина),
    центр, раздутие внешнего слоя, высота шарнира, угол качания).
    Единица модели = один пиксель текстуры; ноги стоят на y = 0.
    """
    aw = 3 if slim else 4
    ra = (-4 - aw / 2.0, 18, 0)      # правая рука (слева на экране)
    la = (4 + aw / 2.0, 18, 0)
    arm = (aw, 12, 4)
    leg = (4, 12, 4)
    A, L = _S3D_ARM_SWING, _S3D_LEG_SWING
    return [
        ((0, 0), (8, 8, 8), (0, 28, 0), 0.0, 0, 0),          # голова
        ((32, 0), (8, 8, 8), (0, 28, 0), 0.5, 0, 0),         # шапка
        ((16, 16), (8, 12, 4), (0, 18, 0), 0.0, 0, 0),       # тело
        ((16, 32), (8, 12, 4), (0, 18, 0), 0.25, 0, 0),      # куртка
        ((40, 16), arm, ra, 0.0, 22, A),                     # правая рука
        ((40, 32), arm, ra, 0.25, 22, A),
        ((32, 48), arm, la, 0.0, 22, -A),                    # левая рука
        ((48, 48), arm, la, 0.25, 22, -A),
        ((0, 16), leg, (-2, 6, 0), 0.0, 12, -L),             # правая нога
        ((0, 32), leg, (-2, 6, 0), 0.25, 12, -L),
        ((16, 48), leg, (2, 6, 0), 0.0, 12, L),              # левая нога
        ((0, 48), leg, (2, 6, 0), 0.25, 12, L),
    ]


def _s3d_swing(p, pivot, ang):
    """Точка p после поворота вокруг шарнира (как у граней в _s3d_faces)."""
    x, y, z = p
    if not ang:
        return p
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dy = y - pivot
    return (x, pivot + dy * ca - z * sa, dy * sa + z * ca)


def _s3d_faces(grid, uv, size, center, e, pivot, ang):
    """Пять видимых сверху граней коробки (низ не рисуем)."""
    w, h, d = size
    ou, ov = uv
    cx, cy, cz = center
    x0, x1 = cx - w / 2.0 - e, cx + w / 2.0 + e
    y0, y1 = cy - h / 2.0 - e, cy + h / 2.0 + e
    z0, z1 = cz - d / 2.0 - e, cz + d / 2.0 + e
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def pt(p):
        x, y, z = p
        if not ang:
            return p
        dy = y - pivot
        return (x, pivot + dy * ca - z * sa, dy * sa + z * ca)

    def vec(v):
        x, y, z = v
        if not ang:
            return v
        return (x, y * ca - z * sa, y * sa + z * ca)

    # (угол грани, вектор по u, вектор по v, нормаль, область в текстуре)
    specs = (
        ((x0, y1, z1), (x1 - x0, 0, 0), (0, y0 - y1, 0), (0, 0, 1),
         (d, d, w, h)),                                      # спереди
        ((x1, y1, z0), (x0 - x1, 0, 0), (0, y0 - y1, 0), (0, 0, -1),
         (2 * d + w, d, w, h)),                              # сзади
        ((x0, y1, z0), (0, 0, z1 - z0), (0, y0 - y1, 0), (-1, 0, 0),
         (0, d, d, h)),                                      # правый бок
        ((x1, y1, z1), (0, 0, z0 - z1), (0, y0 - y1, 0), (1, 0, 0),
         (d + w, d, d, h)),                                  # левый бок
        ((x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), (0, 1, 0),
         (d, 0, w, d)),                                      # сверху
    )
    out = []
    for P, U, V, N, (rx, ry, rw, rh) in specs:
        tex = []
        solid = False
        for j in range(rh):
            row = grid[ov + ry + j]
            for i in range(rw):
                c = row[ou + rx + i]
                if c[3] >= 128:
                    tex.append((c[0], c[1], c[2]))
                    solid = True
                else:
                    tex.append(None)
        if not solid:                # слой пустой (нет куртки, шапки...)
            continue
        Pu = (P[0] + U[0], P[1] + U[1], P[2] + U[2])
        Pv = (P[0] + V[0], P[1] + V[1], P[2] + V[2])
        out.append((tex, rw, rh, pt(P), pt(Pu), pt(Pv), vec(N)))
    return out


def _s3d_raster(out, zbuf, W, H, tex, tw, th, p0, pu, pv):
    """Рисует одну грань-параллелограмм с текстурой и z-буфером."""
    x0, y0, z0 = p0
    ax, ay = pu[0] - x0, pu[1] - y0
    bx, by = pv[0] - x0, pv[1] - y0
    det = ax * by - ay * bx
    if abs(det) < 1e-3:
        return
    dzu, dzv = pu[2] - z0, pv[2] - z0
    dudx, dvdx = by / det, -ay / det
    dudy, dvdy = -bx / det, ax / det
    dzdx = dzu * dudx + dzv * dvdx

    xs = (x0, x0 + ax, x0 + bx, x0 + ax + bx)
    ys = (y0, y0 + ay, y0 + by, y0 + ay + by)
    xmin = max(0, int(math.floor(min(xs))))
    xmax = min(W - 1, int(math.ceil(max(xs))))
    ymin = max(0, int(math.floor(min(ys))))
    ymax = min(H - 1, int(math.ceil(max(ys))))
    if xmin > xmax or ymin > ymax:
        return
    span = xmax - xmin
    up = 1.0 - 1e-6
    ceil, floor = math.ceil, math.floor

    for y in range(ymin, ymax + 1):
        Y = y + 0.5 - y0
        X = xmin + 0.5 - x0
        u = X * dudx + Y * dudy
        v = X * dvdx + Y * dvdy

        # диапазон пикселей строки, где 0 <= u < 1 и 0 <= v < 1
        lo, hi = 0.0, float(span)
        if -1e-12 < dudx < 1e-12:
            if u < 0.0 or u >= up:
                continue
        else:
            t1, t2 = -u / dudx, (up - u) / dudx
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > lo:
                lo = t1
            if t2 < hi:
                hi = t2
        if -1e-12 < dvdx < 1e-12:
            if v < 0.0 or v >= up:
                continue
        else:
            t1, t2 = -v / dvdx, (up - v) / dvdx
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > lo:
                lo = t1
            if t2 < hi:
                hi = t2
        i0, i1 = int(ceil(lo)), int(floor(hi))
        if i0 > i1:
            continue

        uu = u + dudx * i0
        vv = v + dvdx * i0
        zz = z0 + dzu * uu + dzv * vv
        idx = y * W + xmin + i0
        for _ in range(i1 - i0 + 1):
            c = tex[int(vv * th) * tw + int(uu * tw)]
            if c is not None and zz > zbuf[idx]:
                zbuf[idx] = zz
                out[idx] = c
            uu += dudx
            vv += dvdx
            zz += dzdx
            idx += 1


def _s3d_downsample(buf, W, H):
    """Плоский буфер W x H -> строки вдвое меньше (усреднение 2x2)."""
    rows = []
    clear = _S3D_CLEAR
    for y in range(0, H, 2):
        a = buf[y * W:(y + 1) * W]
        b = buf[(y + 1) * W:(y + 2) * W]
        row = []
        for x in range(0, W, 2):
            p0, p1, p2, p3 = a[x], a[x + 1], b[x], b[x + 1]
            if p0 is p1 and p0 is p2 and p0 is p3:      # внутри одной клетки
                row.append(p0)
                continue
            n = r = g = bl = 0
            for p in (p0, p1, p2, p3):
                if p[3]:
                    n += 1
                    r += p[0]
                    g += p[1]
                    bl += p[2]
            if n == 0:
                row.append(clear)
            else:
                row.append((r // n, g // n, bl // n, 255 * n // 4))
        rows.append(row)
    return rows


_S3D_LUTS = {}


def _s3d_lut(k):
    """Таблица затемнения для Image.point (яркость k, альфа не трогаем)."""
    q = int(k * 64 + 0.5)
    lut = _S3D_LUTS.get(q)
    if lut is None:
        kk = q / 64.0
        t = [min(255, int(i * kk)) for i in range(256)]
        lut = _S3D_LUTS[q] = t + t + t + list(range(256))
    return lut


def _s3d_pil_face(face):
    """Грань с текстурой-списком -> грань с картинкой Pillow (RGBA)."""
    tex, tw, th, P, Pu, Pv, N = face
    ba = bytearray()
    for c in tex:
        if c is None:
            ba += b"\0\0\0\0"
        else:
            ba += bytes((c[0], c[1], c[2], 255))
    return (_PIL.frombytes("RGBA", (tw, th), bytes(ba)), tw, th, P, Pu, Pv, N)


class Skin3D:
    """Модель игрока из текстуры скина; render() рисует кадр под углом."""

    def __init__(self, png_bytes):
        grid, self.slim = _s3d_grid(png_bytes)
        self.faces = []              # все грани подряд (запасной рендер)
        parts = []                   # (центр части, её грани) — для Pillow
        for uv, size, center, e, pivot, ang in _s3d_parts(self.slim):
            fl = _s3d_faces(grid, uv, size, center, e, pivot, ang)
            self.faces.extend(fl)
            parts.append((_s3d_swing(center, pivot, ang), fl))
        self._parts = parts
        if HAVE_PIL:
            self._pil_parts = [(c, [_s3d_pil_face(f) for f in fl])
                               for c, fl in parts]

    # ---------- общая камера ----------
    @staticmethod
    def _camera(yaw, pitch, w, h, scale):
        ry, rp = math.radians(yaw), math.radians(pitch)
        cyw, syw = math.cos(ry), math.sin(ry)
        cp, sp = math.cos(rp), math.sin(rp)
        cx0, cy0 = w / 2.0, h / 2.0
        yc = 16.0 * cp

        def rot(v):
            x, y, z = v
            x1 = x * cyw + z * syw
            z1 = -x * syw + z * cyw
            return x1, y * cp - z1 * sp, y * sp + z1 * cp

        def scr(v):
            x, y, z = rot(v)
            return cx0 + x * scale, cy0 - (y - yc) * scale, z

        return rot, scr

    @staticmethod
    def _bright(n):
        """Яркость грани по её нормали (в системе камеры)."""
        lx, ly, lz = _S3D_LIGHT
        k = 0.58 + 0.55 * max(0.0, n[0] * lx + n[1] * ly + n[2] * lz)
        return 1.06 if k > 1.06 else k

    # ---------- быстрый рендер на Pillow ----------
    def _render_pil(self, yaw, pitch):
        ss = 2                       # рисуем вдвое крупнее, потом уменьшаем
        W, H = S3D_W * ss, S3D_H * ss
        rot, scr = self._camera(yaw, pitch, W, H, S3D_SCALE * ss)
        canvas = _PIL.new("RGBA", (W, H), (0, 0, 0, 0))

        # Z-буфера нет, поэтому части рисуются от дальней к ближней. Для
        # коробок игрока (выпуклые и не пересекаются) этого достаточно;
        # внешний слой стоит в списке после внутреннего и ложится сверху.
        order = sorted(range(len(self._pil_parts)),
                       key=lambda i: (rot(self._pil_parts[i][0])[2], i))
        for i in order:
            for img, tw, th, P, Pu, Pv, N in self._pil_parts[i][1]:
                n = rot(N)
                if n[2] <= 0.02:     # грань смотрит от камеры
                    continue
                x0, y0, _z = scr(P)
                ux, uy, _z = scr(Pu)
                vx, vy, _z = scr(Pv)
                ax, ay, bx, by = ux - x0, uy - y0, vx - x0, vy - y0
                det = ax * by - ay * bx
                if abs(det) < 1e-3:
                    continue
                dudx, dvdx = by / det, -ay / det
                dudy, dvdy = -bx / det, ax / det
                xs = (x0, x0 + ax, x0 + bx, x0 + ax + bx)
                ys = (y0, y0 + ay, y0 + by, y0 + ay + by)
                xmin = max(0, int(math.floor(min(xs))))
                xmax = min(W - 1, int(math.ceil(max(xs))))
                ymin = max(0, int(math.floor(min(ys))))
                ymax = min(H - 1, int(math.ceil(max(ys))))
                if xmin > xmax or ymin > ymax:
                    continue
                ox, oy = xmin - x0, ymin - y0
                patch = img.point(_s3d_lut(self._bright(n))).transform(
                    (xmax - xmin + 1, ymax - ymin + 1), _PIL_AFFINE,
                    (tw * dudx, tw * dudy, tw * (dudx * ox + dudy * oy),
                     th * dvdx, th * dvdy, th * (dvdx * ox + dvdy * oy)),
                    _PIL_NEAREST)
                canvas.paste(patch, (xmin, ymin), patch)

        # уменьшение с учётом прозрачности (без тёмной каймы по краям)
        out = canvas.convert("RGBa").resize(
            (S3D_W, S3D_H), _PIL_BOX).convert("RGBA")
        buf = io.BytesIO()
        out.save(buf, "PNG", compress_level=1)
        return buf.getvalue()

    # ---------- запасной рендер на чистом Python ----------
    def render_rows(self, yaw=S3D_BASE_YAW, pitch=S3D_PITCH):
        """
        Кадр как строки из (r, g, b, a); фон прозрачный. Рисуется в двойном
        размере и уменьшается: края силуэта получаются гладкими, а сами
        «пиксели» скина остаются чёткими.
        """
        W, H = S3D_W * 2, S3D_H * 2
        rot, scr = self._camera(yaw, pitch, W, H, S3D_SCALE * 2)
        out = [_S3D_CLEAR] * (W * H)
        zbuf = [-1e9] * (W * H)
        for tex, tw, th, P, Pu, Pv, N in self.faces:
            n = rot(N)
            if n[2] <= 0.02:         # грань смотрит от камеры
                continue
            k = self._bright(n)
            shaded = [None if c is None else
                      (min(255, int(c[0] * k)), min(255, int(c[1] * k)),
                       min(255, int(c[2] * k)), 255) for c in tex]
            _s3d_raster(out, zbuf, W, H, shaded, tw, th,
                        scr(P), scr(Pu), scr(Pv))
        return _s3d_downsample(out, W, H)

    def render(self, yaw=S3D_BASE_YAW, pitch=S3D_PITCH):
        """Кадр в виде PNG-байт (RGBA)."""
        if HAVE_PIL:
            return self._render_pil(yaw, pitch)
        return core._png_encode(self.render_rows(yaw, pitch))


# размер холста с 3D-моделью на главной (кадр модели лежит внутри него)
S3D_CW, S3D_CH = 190, 340
S3D_TOP = 6                      # отступ кадра от верха холста
S3D_CACHE_MAX = 2                # сколько наборов кадров держим в памяти
S3D_FLAT_ZOOM = 9                # масштаб плоской картинки (режим без 3D)
S3D_STEP = 360.0 / S3D_FRAMES    # градусов поворота между соседними кадрами

# Автоповорот неравномерный: когда модель смотрит на нас спереди, она
# поворачивается медленно, а когда оказывается спиной — быстро пролетает.
# Скорость плавно зависит от угла: V_FRONT — спереди, V_BACK — строго сзади,
# BACK_POWER — насколько «узким» получается быстрый участок (больше —
# дольше тянется медленный перед и резче проскакивает спина).
S3D_V_FRONT = 12.0               # градусов в секунду, лицом к нам
S3D_V_BACK = 320.0               # градусов в секунду, спиной к нам
S3D_BACK_POWER = 2.0

S3D_BUILD_FPS = 30.0             # кадров в секунду, которые рисует фон
S3D_DRAG_TURN_PX = 450.0         # пикселей мыши на полный оборот
S3D_SETTLE = 2.0                 # как быстро гаснет бросок после отпускания
S3D_MAX_FLING = 540.0 / S3D_STEP # предел скорости броска, кадров в секунду
S3D_DRAG_STALE = 2.5             # секунд без движения мыши — перетаскивание
#                                  считается законченным (потерянное отпускание)


class _S3DSet:
    """
    Кадры одного вращения. png — список из S3D_FRAMES ячеек: фоновый поток
    заполняет их по порядку (кадры лежат в виде PNG-байт), а картинки Tk
    создаются по мере показа — поэтому вращение стартует сразу, не дожидаясь
    всех кадров. Ячейка None — кадр ещё не нарисован: его дорисует фон или
    (с Pillow) интерфейс прямо при показе. done — все кадры готовы.
    """
    __slots__ = ("png", "img", "done", "model", "failed")

    def __init__(self, model=None):
        self.png = [None] * S3D_FRAMES
        self.img = {}
        self.done = False
        self.model = model
        self.failed = False


class SkinsMixin:
    # ---------- скины ----------
    def _build_skin_panel(self, parent):
        stage = tk.Frame(parent, bg=DARK["bg_card"], width=150, height=170)
        stage.pack_propagate(False)
        stage.pack(pady=(0, 6))
        self.skin_img_label = tk.Label(
            stage, bg=DARK["bg_card"], fg=DARK["fg_dim"], bd=0,
            font=(FONT, 10), justify="center", wraplength=140)
        self.skin_img_label.pack(fill="both", expand=True)

        self.skin_nick_label = tk.Label(
            parent, text="", bg=DARK["bg_card"], fg=DARK["fg"],
            font=(FONT, 12, "bold"))
        self.skin_nick_label.pack()

        self.skin_time_label = tk.Label(
            parent, text="", bg=DARK["bg_card"], fg=DARK["fg_dim"],
            font=(FONT, 9))
        self.skin_time_label.pack(pady=(2, 10))

        HoverButton(parent, "⟳  Обновить скин", self._on_refresh_skin,
                    kind="ghost", font=(FONT, 9), padx=12, pady=6
                    ).pack(fill="x")
        HoverButton(parent, "🌐  Как получить скин", self._on_skin_help,
                    kind="ghost", font=(FONT, 9), padx=12, pady=6
                    ).pack(fill="x", pady=(6, 0))

    def _on_skin_help(self):
        try:
            ElySkinDialog(
                self.root, lambda: self._open_url(ELY_SKINS_URL)).show()
        except Exception as e:
            core.log_exception("_on_skin_help", e)

    def _skin_panel_nick(self):
        try:
            sel = self.accounts_listbox.curselection()
            accounts = list(self.settings.get("accounts") or [])
            if sel and sel[0] < len(accounts):
                return accounts[sel[0]]
        except Exception:
            pass
        return self.settings.get("active_account") or ""

    def _update_skin_panel(self):
        # 3D-модель на главной обновляется вместе с панелью скина:
        # сюда приходят и смена аккаунта, и загрузка скина, и время игры
        self._update_skin3d()
        if not hasattr(self, "skin_img_label"):
            return
        try:
            nick = self._skin_panel_nick()
            if not nick:
                self.skin_img_label.configure(
                    image="", text="Добавь аккаунт,\nчтобы увидеть скин")
                self.skin_nick_label.configure(text="")
                self.skin_time_label.configure(text="")
                return

            self._request_skin(nick)

            self.skin_nick_label.configure(text=nick)
            self.skin_time_label.configure(
                text=f"В игре: {core.format_playtime(self._playtime_of(nick))}")

            img = self._skin_image(nick, "body", 5)
            if nick in self._skin_pending and img is None:
                self.skin_img_label.configure(image="", text="Загружаю скин…")
            elif img is not None:
                self.skin_img_label.configure(image=img, text="")
            else:
                self.skin_img_label.configure(
                    image="", text="Скин не найден")
        except Exception as e:
            core.log_exception("_update_skin_panel", e)

    def _on_refresh_skin(self):
        nick = self._skin_panel_nick()
        if not nick:
            return
        self.set_status(f"Обновляю скин {nick}...")
        self._request_skin(nick, force=True)
        self._update_skin_panel()

    def _make_head_label(self, parent, getter, size=32, bg=None):
        """Квадратик с головой скина; getter() вернёт нужный ник."""
        bg = bg or DARK["bg_card"]
        frame = tk.Frame(parent, bg=bg, width=size, height=size)
        frame.pack_propagate(False)
        label = tk.Label(frame, text="?", bg=bg,
                         fg=DARK["fg_dim"], bd=0, font=(FONT, 12, "bold"))
        label.pack(fill="both", expand=True)
        self._head_labels.append((label, getter, size))
        return frame

    def _refresh_heads(self):
        for label, getter, size in list(self._head_labels):
            try:
                nick = getter() or ""
                img = None
                if nick:
                    self._request_skin(nick)
                    img = self._skin_image(nick, "head", max(1, size // 8))
                if img is not None:
                    label.configure(image=img, text="")
                else:
                    label.configure(image="", text="?")
            except Exception as e:
                core.log_exception("_refresh_heads", e)

    def _skin_image(self, nick, mode, zoom):
        key = (nick, mode, zoom)
        img = self._skin_images.get(key)
        if img is not None:
            return img
        raw = self._skin_raw.get(nick)
        if not raw:
            return None
        try:
            png, _w, _h = core.render_skin(raw, mode, zoom)
            img = tk.PhotoImage(
                master=self.root,
                data=base64.b64encode(png).decode("ascii"))
        except Exception as e:
            core.log_exception("_skin_image", e)
            self._skin_raw[nick] = None
            return None
        self._skin_images[key] = img
        return img

    def _request_skin(self, nick, force=False):
        nick = str(nick or "").strip()
        if not nick or nick in self._skin_pending:
            return
        if not force and nick in self._skin_raw:
            return
        self._skin_pending.add(nick)
        template = self.settings.get("skin_url_template") or ""

        def worker():
            try:
                data, src = core.fetch_skin(nick, template, force=force)
            except Exception as e:
                core.log_exception("fetch_skin", e)
                data, src = None, None

            def done():
                self._skin_pending.discard(nick)
                if data is None and self._skin_raw.get(nick):
                    pass      # обновление не удалось — оставляем старый скин
                else:
                    self._skin_raw[nick] = data
                    self._skin_src[nick] = src or ""
                    for k in [k for k in self._skin_images if k[0] == nick]:
                        self._skin_images.pop(k, None)
                if force:
                    errs = core.LAST_SKIN_ERRORS.get(nick) or {}
                    msg = (f"Скин {nick} обновлён ({src})." if data
                           else f"Скин {nick} не найден.")
                    if errs:
                        why = "; ".join(f"{k}: {v}" for k, v in errs.items())
                        msg += f"  Не вышло: {why}"
                        self.log(f"Скин {nick}: {why}")
                    self.set_status(msg)
                self._refresh_heads()
                self._update_skin_panel()

            # Результат отдаём основному потоку через очередь: из потока
            # нельзя надёжно вызывать root.after, пока не запущен mainloop
            # (например, пока висит заставка).
            self._skin_queue.put(done)

        threading.Thread(target=worker, daemon=True).start()

    def _poll_skin_queue(self):
        try:
            while True:
                fn = self._skin_queue.get_nowait()
                try:
                    fn()
                except Exception as e:
                    core.log_exception("skin_queue_callback", e)
        except queue.Empty:
            pass
        try:
            self.root.after(200, self._poll_skin_queue)
        except Exception:
            pass

    # ---------- 3D-модель скина на главной ----------
    def _skin3d_enabled(self):
        """Настройка «3D-модель скина» (по умолчанию выключена)."""
        return bool(self.settings.get("skin_3d", False))

    def _s3d_paused(self):
        """
        Пока идёт подготовка к игре или игра запущена, модель не рисуется и
        не крутится: ресурсы нужны игре. Вместо неё — плоская картинка.
        """
        try:
            if getattr(self, "_busy", False):
                return True
            for p in (getattr(self, "game_process", None),
                      getattr(self, "gamepad_process", None)):
                if p is not None and p.poll() is None:
                    return True
        except Exception:
            pass
        return False

    def _build_skin3d(self, parent):
        """Холст со скином активного аккаунта: плоским или 3D-моделью."""
        bg = DARK["bg_card"]
        accent = DARK["accent"]
        cw, ch = S3D_CW, S3D_CH
        cx = cw // 2

        cv = tk.Canvas(parent, width=cw, height=ch, bg=bg,
                       highlightthickness=0, bd=0)
        cv.pack()

        # мягкое свечение за персонажем: вложенные овалы от края к центру
        gy = S3D_TOP + S3D_H * 0.5
        for k in range(14):
            r = 92 - k * 5.6
            col = _mix(bg, accent, 0.012 + k * 0.0105)
            cv.create_oval(cx - r, gy - r * 1.2, cx + r, gy + r * 1.2,
                           fill=col, outline="")

        # подставка под ногами
        fy = S3D_TOP + S3D_FEET_Y
        cv.create_oval(cx - 66, fy - 4, cx + 66, fy + 22,
                       fill=_mix(bg, "#000000", 0.5), outline="")
        cv.create_oval(cx - 60, fy - 13, cx + 60, fy + 13,
                       fill=_mix(bg, "#ffffff", 0.06),
                       outline=_mix(bg, accent, 0.6), width=2)

        self._s3d_canvas = cv
        self._s3d_cx = cx
        # картинка крепится нижним краем: кадр 3D-модели и плоский скин
        # встают ногами на подставку (см. _s3d_place)
        self._s3d_item = cv.create_image(cx, S3D_TOP + S3D_H, anchor="s")
        self._s3d_text = cv.create_text(
            cx, S3D_TOP + S3D_H * 0.45, text="", fill=DARK["fg_dim"],
            font=(FONT, 10), justify="center", width=150)

        self._s3d_set = None         # показываемый набор кадров (_S3DSet)
        self._s3d_pos = 0.0          # текущий кадр (дробный)
        self._s3d_fling = 0.0        # добавка к автоповороту от руки, кадров/с
        self._s3d_shown = -1         # какой кадр сейчас на холсте
        self._s3d_dragging = False
        self._s3d_lastx = 0
        self._s3d_lastt = 0.0
        self._s3d_t = time.monotonic()
        self._s3d_paused_prev = False
        self._s3d_key = None         # (ник, отпечаток скина, 3D?) на экране
        self._s3d_cache = collections.OrderedDict()
        self._s3d_building = {}      # ключ -> набор, который сейчас рисуется

        cv.bind("<ButtonPress-1>", self._s3d_press)
        cv.bind("<B1-Motion>", self._s3d_motion)
        cv.bind("<ButtonRelease-1>", self._s3d_release)
        self._s3d_tick()

    def _s3d_place(self, model):
        """model=True — кадр 3D-модели, False — плоская картинка скина."""
        y = S3D_TOP + (S3D_H if model else S3D_FEET_Y)
        try:
            self._s3d_canvas.coords(self._s3d_item, self._s3d_cx, y)
            self._s3d_canvas.configure(cursor="fleur" if model else "")
        except Exception:
            pass

    def _s3d_message(self, text):
        """Убирает картинку и пишет подпись («Загружаю скин…» и т.п.)."""
        self._s3d_key = None
        self._s3d_set = None
        self._s3d_shown = -1
        self._s3d_dragging = False
        try:
            self._s3d_canvas.itemconfigure(self._s3d_item, image="")
            self._s3d_canvas.itemconfigure(self._s3d_text, text=text)
            self._s3d_canvas.configure(cursor="")
        except Exception:
            pass

    def _s3d_show(self, fs):
        """Показывает набор кадров с первого и запускает вращение."""
        self._s3d_set = fs
        self._s3d_pos = 0.0
        self._s3d_fling = 0.0
        self._s3d_shown = -1
        self._s3d_dragging = False
        self._s3d_place(True)
        try:
            self._s3d_canvas.itemconfigure(self._s3d_text, text="")
            self._s3d_draw()
        except Exception:
            pass

    def _s3d_wanted(self, key):
        """Нужен ли ещё результат (ключ меняется при смене скина, при
        выключении 3D и когда запускается игра)."""
        return key == self._s3d_key

    def _update_skin3d(self):
        """Подгоняет картинку скина и подписи под активный аккаунт."""
        if not hasattr(self, "_s3d_canvas"):
            return
        try:
            nick = self.settings.get("active_account") or ""
            if hasattr(self, "play_skin_nick"):
                self.play_skin_nick.configure(text=nick or "нет аккаунта")
                self.play_skin_time.configure(
                    text=(f"В игре: "
                          f"{core.format_playtime(self._playtime_of(nick))}"
                          if nick else ""))

            if not nick:
                self._s3d_message("Добавь аккаунт,\nчтобы увидеть скин")
                return

            self._request_skin(nick)
            if nick not in self._skin_raw:
                self._s3d_message("Загружаю скин…")
                return
            raw = self._skin_raw.get(nick)
            if not raw:
                self._s3d_message("Скин не найден")
                return

            use3d = self._skin3d_enabled() and not self._s3d_paused()
            key = (nick, hash(raw), use3d)
            if key == self._s3d_key:
                return

            if not use3d:
                # плоская картинка спереди; кадры 3D больше не нужны и
                # освобождаются (так же — на время игры)
                self._s3d_cache.clear()
                img = self._skin_image(nick, "body", S3D_FLAT_ZOOM)
                if img is None:
                    self._s3d_message("Скин не найден")
                    return
                self._s3d_set = None
                self._s3d_shown = -1
                self._s3d_dragging = False
                self._s3d_key = key
                self._s3d_place(False)
                self._s3d_canvas.itemconfigure(self._s3d_item, image=img)
                self._s3d_canvas.itemconfigure(self._s3d_text, text="")
                return

            if self._s3d_key is not None and self._s3d_key[0] != nick:
                # другой аккаунт: старую картинку не оставляем на экране
                self._s3d_message("Рисую модель…")
            self._s3d_key = key

            cached = self._s3d_cache.get(key)
            if cached is not None:
                self._s3d_cache.move_to_end(key)
                self._s3d_show(cached)
            else:
                self._s3d_build(key, raw)
        except Exception as e:
            core.log_exception("_update_skin3d", e)

    def _s3d_build(self, key, raw):
        """
        Первый кадр рисуется сразу и сразу показывается — модель начинает
        вращаться без ожидания. Остальные кадры дорисовывает фоновый поток
        с паузами между кадрами, чтобы не занимать процессор. Если нужного
        кадра ещё нет (например, его запросила рука), он берётся «на
        лету» — см. _s3d_pick.
        """
        fs = self._s3d_building.get(key)
        if fs is not None:
            # этот набор уже рисуется (переключились туда-обратно):
            # просто снова показываем его, не начиная заново
            self._s3d_show(fs)
            return
        try:
            model = Skin3D(raw)
            fs = _S3DSet(model)
            fs.png[0] = model.render(S3D_BASE_YAW)
        except Exception as e:
            core.log_exception("skin3d_first_frame", e)
            self._s3d_message("Не удалось\nнарисовать скин")
            return
        self._s3d_building[key] = fs
        self._s3d_show(fs)

        def worker():
            cancelled = False
            try:
                period = 1.0 / S3D_BUILD_FPS
                for i in range(1, S3D_FRAMES):
                    if not self._s3d_wanted(key):
                        cancelled = True     # сменили скин, выключили 3D
                        break                # или запустили игру
                    if fs.png[i] is not None:    # уже нарисован «на лету»
                        continue
                    t0 = time.perf_counter()
                    fs.png[i] = model.render(S3D_BASE_YAW + i * S3D_STEP)
                    time.sleep(max(0.004, period - (time.perf_counter() - t0)))
            except Exception as e:
                core.log_exception("skin3d_render", e)
            if not cancelled:
                fs.done = True       # даже при ошибке крутим что успели
            self._skin_queue.put(lambda: self._s3d_built(key, fs, cancelled))

        threading.Thread(target=worker, daemon=True).start()

    def _s3d_built(self, key, fs, cancelled=False):
        """Фоновая отрисовка закончилась (или её прервали)."""
        self._s3d_building.pop(key, None)
        if cancelled:
            # Если этот скин снова нужен (например, переключились
            # туда-обратно), пусть он нарисуется заново.
            if self._s3d_key == key:
                self._s3d_key = None
            self._update_skin3d()
            return
        if not (self._skin3d_enabled() and not self._s3d_paused()):
            return
        self._s3d_cache[key] = fs
        while len(self._s3d_cache) > S3D_CACHE_MAX:
            self._s3d_cache.popitem(last=False)

    # --- вращение: по времени, медленно спереди и быстро сзади ---
    @staticmethod
    def _s3d_auto_speed(pos):
        """
        Скорость автоповорота (кадров в секунду) в положении pos.
        Угол 0° — модель лицом к нам (медленно), 180° — спиной (быстро).
        """
        yaw = math.radians(S3D_BASE_YAW + pos * S3D_STEP)
        w = ((1.0 - math.cos(yaw)) / 2.0) ** S3D_BACK_POWER
        return (S3D_V_FRONT + (S3D_V_BACK - S3D_V_FRONT) * w) / S3D_STEP

    @staticmethod
    def _s3d_pick(fs, i):
        """
        Номер кадра, который можно показать вместо i. Нарисованный кадр
        берётся как есть; ненарисованный с Pillow дорисовывается сразу
        (это быстро), а без Pillow показывается ближайший готовый. Поэтому
        модель можно крутить рукой, не дожидаясь, пока фон дорисует все
        кадры.
        """
        png = fs.png
        if png[i] is not None:
            return i
        if HAVE_PIL and fs.model is not None and not fs.failed:
            try:
                png[i] = fs.model.render(S3D_BASE_YAW + i * S3D_STEP)
                return i
            except Exception as e:
                fs.failed = True
                core.log_exception("skin3d_on_demand", e)
        n = len(png)
        for d in range(1, n // 2 + 1):
            for j in ((i - d) % n, (i + d) % n):
                if png[j] is not None:
                    return j
        return 0

    def _s3d_draw(self):
        fs = self._s3d_set
        if fs is None:
            return
        n = len(fs.png)
        j = self._s3d_pick(fs, int(self._s3d_pos) % n)
        if j == self._s3d_shown:
            return
        img = fs.img.get(j)
        if img is None:
            # картинка Tk создаётся при первом показе кадра
            img = tk.PhotoImage(
                master=self.root,
                data=base64.b64encode(fs.png[j]).decode("ascii"))
            fs.img[j] = img
        self._s3d_shown = j
        self._s3d_canvas.itemconfigure(self._s3d_item, image=img)

    def _s3d_press(self, e):
        if self._s3d_set is None:
            return
        self._s3d_dragging = True
        self._s3d_lastx = e.x
        self._s3d_lastt = time.monotonic()
        self._s3d_fling = 0.0

    def _s3d_motion(self, e):
        fs = self._s3d_set
        if fs is None:
            return
        now = time.monotonic()
        if not self._s3d_dragging:
            # кнопка зажата, а нажатие мы не увидели (например, оно было,
            # пока модель ещё рисовалась) — подхватываем перетаскивание
            self._s3d_dragging = True
            self._s3d_lastx = e.x
            self._s3d_lastt = now
            self._s3d_fling = 0.0
            return
        ln = len(fs.png)
        dt = max(1e-3, now - self._s3d_lastt)
        d = (e.x - self._s3d_lastx) / (S3D_DRAG_TURN_PX / ln)   # в кадрах
        self._s3d_pos = (self._s3d_pos + d) % ln
        # скорость руки (со сглаживанием): по ней модель «докрутится»
        v = 0.6 * self._s3d_fling + 0.4 * (d / dt)
        self._s3d_fling = max(-S3D_MAX_FLING, min(S3D_MAX_FLING, v))
        self._s3d_lastx = e.x
        self._s3d_lastt = now
        try:
            self._s3d_draw()
        except Exception:
            pass

    def _s3d_release(self, _e=None):
        if not self._s3d_dragging:
            return
        self._s3d_dragging = False
        if time.monotonic() - self._s3d_lastt > 0.12:
            self._s3d_fling = 0.0            # руку держали неподвижно

    @staticmethod
    def _s3d_next_delay(pos, v):
        """Через сколько мс проверять кадр снова. Скорость меняется в
        течение оборота, поэтому спим недолго: не дольше 40 мс и не чаще
        60 раз в секунду."""
        sp = abs(v)
        if sp < 0.5:
            return 100
        frac = pos - math.floor(pos)
        need = (1.0 - frac) if v > 0 else (frac if frac > 1e-6 else 1.0)
        return max(16, min(40, int(need / sp * 1000) + 3))

    def _s3d_tick(self):
        """
        Вращение считается по часам, а не «кадр за тик», поэтому ход ровный,
        даже если Tk иногда запаздывает. Автоповорот: спереди медленно,
        сзади быстро. После броска мышью добавка от руки плавно гаснет.
        Скрытая вкладка и свёрнутое окно стоят; на время игры модель
        отключается совсем.
        """
        now = time.monotonic()
        dt = min(0.25, max(0.0, now - self._s3d_t))
        self._s3d_t = now
        delay = 250
        try:
            paused = self._s3d_paused()
            if paused != self._s3d_paused_prev:
                self._s3d_paused_prev = paused
                self._update_skin3d()    # включает/выключает модель
            fs = self._s3d_set
            if fs is not None:
                delay = 100
                if self._s3d_dragging \
                        and now - self._s3d_lastt > S3D_DRAG_STALE:
                    # отпускание кнопки потерялось — не даём модели
                    # застыть навсегда
                    self._s3d_dragging = False
                    self._s3d_fling = 0.0
                if not self._s3d_dragging \
                        and self._s3d_canvas.winfo_viewable():
                    n = len(fs.png)
                    pos = self._s3d_pos
                    fling = self._s3d_fling
                    # скорость меняется по ходу оборота — считаем мелкими
                    # шагами, чтобы быстрая «спина» не проскакивала
                    steps = int(dt / 0.02) + 1
                    h = dt / steps
                    for _ in range(steps):
                        pos += (self._s3d_auto_speed(pos) + fling) * h
                        fling -= fling * min(1.0, S3D_SETTLE * h)
                    pos %= n
                    self._s3d_pos = pos
                    self._s3d_fling = fling
                    self._s3d_draw()
                    delay = self._s3d_next_delay(
                        pos, self._s3d_auto_speed(pos) + fling)
        except Exception:
            pass
        try:
            self.root.after(delay, self._s3d_tick)
        except Exception:
            pass