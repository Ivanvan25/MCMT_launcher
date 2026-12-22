"""Общие импорты для всех модулей интерфейса."""
import os
import re
import sys
import time
import base64
import queue
import webbrowser
import threading
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
import tkinter.messagebox as _native_mb

# Общий SSL-контекст (системное хранилище + certifi) для всех HTTPS-запросов.
# Импортировать ДО core и updater: подмена действует на первый же запрос.
from . import netssl

import core
import updater

__all__ = [n for n in dir() if not n.startswith("__")]