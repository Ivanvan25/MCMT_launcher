"""Пресеты графики: лаунчер правит options.txt клиента Minecraft."""
from .base import *

# ================= ПРЕСЕТЫ =================
# Ключи и значения — ровно как в options.txt Minecraft 1.21.1.
# Строковые значения облаков хранятся в кавычках, как их пишет сама игра.
#
# Лимит FPS пресеты не ограничивают: во всех стоит maxFps:260 — это
# «без ограничения» в игре. Значение записывается явно, чтобы снять лимит,
# который мог остаться от прежних версий пресетов (60/120/144).
GFX_DEFAULT = "keep"
GFX_UNLIMITED_FPS = "260"

GRAPHICS_PRESETS = [
    ("keep", "Как в игре",
     "Лаунчер не трогает графику. Настраивай её в самой игре "
     "(Настройки → Настройки видео).",
     None),

    ("low", "Минимум",
     "Для слабых ПК и ноутбуков: короткая прорисовка, простые текстуры "
     "и никаких лишних эффектов. Максимум FPS.",
     {
         "renderDistance": "6",
         "simulationDistance": "5",
         "graphicsMode": "0",
         "ao": "false",
         "particles": "2",
         "renderClouds": '"false"',
         "biomeBlendRadius": "0",
         "mipmapLevels": "0",
         "entityShadows": "false",
         "entityDistanceScaling": "0.5",
         "maxFps": GFX_UNLIMITED_FPS,
     }),

    ("light", "Низкая",
     "Не «картошка», но и без изысков: заметно легче Баланса, при этом "
     "листва нормальная, свет плавный, текстуры вдали не мылятся.",
     {
         "renderDistance": "8",
         "simulationDistance": "6",
         "graphicsMode": "1",
         "ao": "true",
         "particles": "1",
         "renderClouds": '"fast"',
         "biomeBlendRadius": "1",
         "mipmapLevels": "2",
         "entityShadows": "false",
         "entityDistanceScaling": "0.75",
         "maxFps": GFX_UNLIMITED_FPS,
     }),

    ("medium", "Баланс",
     "Золотая середина: нормальная дальность и аккуратные текстуры без "
     "заметной нагрузки на видеокарту.",
     {
         "renderDistance": "10",
         "simulationDistance": "8",
         "graphicsMode": "1",
         "ao": "true",
         "particles": "1",
         "renderClouds": '"fast"',
         "biomeBlendRadius": "2",
         "mipmapLevels": "2",
         "entityShadows": "true",
         "entityDistanceScaling": "1.0",
         "maxFps": GFX_UNLIMITED_FPS,
     }),

    ("high", "Высокая",
     "Красивая картинка для обычного игрового ПК: далёкая прорисовка, "
     "плавные переходы биомов, чёткие текстуры вдали.",
     {
         "renderDistance": "16",
         "simulationDistance": "12",
         "graphicsMode": "1",
         "ao": "true",
         "particles": "0",
         "renderClouds": '"true"',
         "biomeBlendRadius": "5",
         "mipmapLevels": "4",
         "entityShadows": "true",
         "entityDistanceScaling": "1.5",
         "maxFps": GFX_UNLIMITED_FPS,
     }),

    ("ultra", "Ультра",
     "Всё на максимум, включая «сверхкрасивую» графику. Нужна мощная "
     "видеокарта; с некоторыми модами может просаживать FPS.",
     {
         "renderDistance": "24",
         "simulationDistance": "16",
         "graphicsMode": "2",
         "ao": "true",
         "particles": "0",
         "renderClouds": '"true"',
         "biomeBlendRadius": "7",
         "mipmapLevels": "4",
         "entityShadows": "true",
         "entityDistanceScaling": "2.0",
         "maxFps": GFX_UNLIMITED_FPS,
     }),
]


def gfx_preset(preset_id):
    """Кортеж пресета по id; неизвестный id -> «Как в игре»."""
    for p in GRAPHICS_PRESETS:
        if p[0] == preset_id:
            return p
    return GRAPHICS_PRESETS[0]


def gfx_options(preset_id):
    """Словарь ключей options.txt или None (пресет «Как в игре»)."""
    return gfx_preset(preset_id)[3]


# ================= ОПИСАНИЕ ДЛЯ ИНТЕРФЕЙСА =================
_GFX_MODE = {"0": "быстрая", "1": "красивая", "2": "сверхкрасивая"}
_GFX_PARTICLES = {"0": "все", "1": "уменьшенные", "2": "минимальные"}
_GFX_CLOUDS = {'"true"': "красивые", '"fast"': "быстрые",
               '"false"': "выключены"}


def _yes_no(v):
    return "да" if v == "true" else "нет"


def _blend(v):
    n = int(v)
    return "выкл" if n <= 0 else f"{2 * n + 1}×{2 * n + 1}"


def gfx_summary(preset_id):
    """Многострочный список того, что пресет выставляет в игре."""
    opts = gfx_options(preset_id)
    if not opts:
        return ""
    rows = [
        ("Дальность прорисовки", f"{opts['renderDistance']} чанков"),
        ("Дальность симуляции", f"{opts['simulationDistance']} чанков"),
        ("Графика", _GFX_MODE.get(opts["graphicsMode"], "—")),
        ("Плавное освещение", _yes_no(opts["ao"])),
        ("Частицы", _GFX_PARTICLES.get(opts["particles"], "—")),
        ("Облака", _GFX_CLOUDS.get(opts["renderClouds"], "—")),
        ("Сглаживание биомов", _blend(opts["biomeBlendRadius"])),
        ("Детали текстур вдали (mipmap)", opts["mipmapLevels"]),
        ("Тени существ", _yes_no(opts["entityShadows"])),
        ("Дальность существ",
         f"{round(float(opts['entityDistanceScaling']) * 100)}%"),
        ("Лимит FPS", "нет"),
    ]
    return "\n".join(f"•  {k}: {v}" for k, v in rows)


# ================= ЗАПИСЬ В options.txt =================
def apply_graphics_preset(minecraft_dir, preset_id, create=False, log=None):
    """
    Вписывает значения пресета в options.txt папки игры, остальные строки
    файла не трогает. Возвращает True, если пресет записан (или уже
    стоял), False — если пресета нет или папки нет, а создавать её нельзя.
    Применять надо, пока игра ЗАКРЫТА: при выходе Minecraft сам
    перезаписывает options.txt своими значениями.
    """
    values = gfx_options(preset_id)
    if not values:
        return False

    if not os.path.isdir(minecraft_dir):
        if not create:
            return False
        os.makedirs(minecraft_dir, exist_ok=True)

    path = os.path.join(minecraft_dir, "options.txt")
    lines = []
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()

    index = {}
    for i, line in enumerate(lines):
        if ":" in line:
            index[line.split(":", 1)[0]] = i

    changed = False
    for key, value in values.items():
        new_line = f"{key}:{value}"
        if key in index:
            if lines[index[key]] != new_line:
                lines[index[key]] = new_line
                changed = True
        else:
            lines.append(new_line)
            changed = True

    if changed:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, path)

    if log:
        log(f"Графика: пресет «{gfx_preset(preset_id)[1]}» "
            f"{'записан' if changed else 'уже стоял'} в {path}")
    return True


__all__ = [n for n in dir() if not n.startswith("__")]