"""Всё, что нужно страницам и главному окну: импорты в одном месте."""
from .base import *
from .theme import *
from .widgets import *
from .styles import *
from .sysinfo import *
from .combo import *
from .nav import *
from .dialogs import *
from .window import *

__all__ = [n for n in dir() if not n.startswith("__")]
