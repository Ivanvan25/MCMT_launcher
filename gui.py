# gui.py
"""Главное окно лаунчера. Остальной интерфейс лежит в пакете launcher_ui."""
from launcher_ui.common import *
from launcher_ui.page_play import PlayPage
from launcher_ui.page_accounts import AccountsPage
from launcher_ui.skins import SkinsMixin
from launcher_ui.nick_styles import NickStyleMixin
from launcher_ui.page_dual import DualPage
from launcher_ui.page_server import ServerPage
from launcher_ui.page_settings import SettingsPage
from launcher_ui.updates import UpdatesMixin
from launcher_ui.progress import ProgressMixin
from launcher_ui.game import GameMixin


class LauncherGUI(PlayPage, AccountsPage, NickStyleMixin, SkinsMixin, DualPage, ServerPage, SettingsPage, UpdatesMixin, ProgressMixin, GameMixin):
    def __init__(self, root):
        self.root = root
        self.root.title(core.DEFAULT_SETTINGS.get(
            "launcher_name", "MCMT launcher"))
        self.root.minsize(780, 580)

        apply_dark_theme(self.root)
        self._icon_img = None
        self._taskbar_busy = False
        try:
            self._icon_img = self._make_app_icon()
            if self._icon_img is not None:
                self.root.iconphoto(True, self._icon_img)
        except Exception as e:
            core.log_exception("app_icon", e)

        self.settings = core.load_settings()

        # На время splash главное окно полностью прозрачно.
        self._startup_splash = True
        try:
            self.root.attributes("-alpha", 0.0)
        except Exception:
            pass

        # Геометрию применяем, но НЕ центруем — при splash окно невидимо,
        # позицию выставим в _reapply_geometry() после закрытия splash.
        geo = self.settings.get("window_geometry", "")
        if geo:
            try:
                self.root.geometry(geo)
                self.root.update_idletasks()
            except Exception:
                pass

        self.root.overrideredirect(True)

        self.game_process = None
        self.gamepad_process = None
        self._busy = False

        self._hidden_for_game = False
        self._finish_anim_id = None
        self._dual_finish_anim_id = None
        self._force_vanilla_install = False
        self._force_dual_install = False
        self._dual_mode = False

        self._dual_main_account = self.settings.get("dual_main_account") or ""
        self._dual_gamepad_account = self.settings.get("dual_gamepad_account") or ""

        # скины: сырые PNG по нику (None — скин не найден), готовые
        # картинки Tk и ники, которые сейчас скачиваются
        self._skin_raw = {}
        self._skin_src = {}
        self._skin_images = {}
        self._skin_pending = set()
        self._head_labels = []
        self._skin_queue = queue.Queue()
        self._playtime_lock = threading.Lock()
        # время игры лежит в отдельном файле playtime.json (по нику)
        self.playtime = core.load_playtime()

        self.ram_min_mb = 2048
        self.ram_max_mb = max(
            self.ram_min_mb,
            (total_ram_mb() // 512) * 512,
        )
        self._ram_current_mb = self.ram_min_mb
        self._dual_ram_current_mb = self.ram_min_mb

        self._ui_ready = False

        self._build_ui()
        self._load_settings_to_ui()
        self._poll_skin_queue()
        self._refresh_accounts_ui()
        self._refresh_dual_screen_ui()

        self._bind_hotkeys()
        self._ui_ready = True
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _make_app_icon(self):
        """Иконка лаунчера для панели задач (рисуется кодом, без файлов)."""
        size = 32
        img = tk.PhotoImage(master=self.root, width=size, height=size)
        accent = DARK["accent"]
        # плитка с чуть срезанными углами
        cut = 3
        for y in range(size):
            inset = max(0, cut - y, cut - (size - 1 - y))
            if inset < cut:
                img.put(accent, to=(inset, y, size - inset, y + 1))
        # буква «M» из квадратов 4×4
        glyph = ("X...X",
                 "XX.XX",
                 "X.X.X",
                 "X...X",
                 "X...X")
        cell, x0, y0 = 4, 6, 6
        for r, row in enumerate(glyph):
            for c, ch in enumerate(row):
                if ch == "X":
                    px, py = x0 + c * cell, y0 + r * cell
                    img.put("#ffffff", to=(px, py, px + cell, py + cell))
        return img

    def enable_taskbar_button(self, on_ready=None):
        """
        Окно без системной рамки по умолчанию не показывается на панели
        задач Windows. Включаем ему кнопку и вызываем on_ready, когда
        окно снова на экране.
        """
        self._refresh_taskbar(on_ready)

    def _refresh_taskbar(self, on_done=None):
        if os.name != "nt" or self._taskbar_busy:
            if on_done:
                on_done()
            return
        try:
            self._taskbar_busy = True
            self.root.update_idletasks()
            _set_ex_style(self.root, add=WS_EX_APPWINDOW,
                          remove=WS_EX_TOOLWINDOW)
            # без hide/show панель задач стиль не подхватывает
            self.root.withdraw()
        except Exception as e:
            self._taskbar_busy = False
            core.log_exception("_refresh_taskbar", e)
            if on_done:
                on_done()
            return

        def _back():
            try:
                self.root.deiconify()
            except Exception:
                pass

            def _fin():
                self._taskbar_busy = False
                if on_done:
                    on_done()

            self.root.after(40, _fin)

        self.root.after(20, _back)

    def _center_window(self, width: int, height: int):
        try:
            self.root.update_idletasks()
            self.root.update()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            x = max(0, (sw - width) // 2)
            y = max(0, (sh - height) // 2)
            self.root.geometry(f"{width}x{height}+{x}+{y}")
            self.root.update_idletasks()
        except Exception:
            self.root.geometry(f"{width}x{height}")

    def _geometry_on_screen(self, geo):
        """
        Проверяет сохранённую геометрию окна. Возвращает (на_экране, ширина,
        высота). У окна нет системной рамки, поэтому если оно целиком
        осталось на отключённом мониторе, перетащить его мышью нельзя —
        такое окно нужно вернуть в центр.
        """
        try:
            size, _, rest = geo.partition("+")
            w, h = (int(v) for v in size.split("x"))
            x, y = (int(v) for v in rest.split("+"))
        except Exception:
            return True, 0, 0

        areas = []
        try:
            for m in core.list_monitors():
                areas.append((m["x"], m["y"], m["w"], m["h"]))
        except Exception:
            pass
        try:
            areas.append((self.root.winfo_vrootx(),
                          self.root.winfo_vrooty(),
                          self.root.winfo_vrootwidth(),
                          self.root.winfo_vrootheight()))
        except Exception:
            pass
        if not areas:
            return True, w, h

        # Достаточно, чтобы полоска заголовка (верх окна) была видна
        # хотя бы на одном экране: за неё окно можно ухватить.
        need_w = min(100, w)
        for ax, ay, aw, ah in areas:
            ox = min(x + w, ax + aw) - max(x, ax)
            oy = min(y + 30, ay + ah) - max(y, ay)
            if ox >= need_w and oy >= 20:
                return True, w, h
        return False, w, h

    def _reapply_geometry(self):
        geo = self.settings.get("window_geometry", "")
        try:
            if geo:
                visible, w, h = self._geometry_on_screen(geo)
                if visible:
                    self.root.geometry(geo)
                else:
                    core.log_exception(
                        "_reapply_geometry",
                        RuntimeError(f"окно {geo} вне экрана — "
                                     f"возвращаю в центр"))
                    self._center_window(w or 900, h or 640)
            else:
                self._center_window(900, 640)
        except Exception:
            self._center_window(900, 640)

    def _bind_hotkeys(self):
        self.root.bind("<Control-Return>", lambda e: self.on_play())
        self.root.bind("<Escape>", lambda e: self.on_kill())
        self.root.bind("<Control-q>", lambda e: self._on_close())
        self.root.bind("<Control-l>", lambda e: self.clear_log())

    def _build_ui(self):
        self.titlebar = TitleBar(self.root, self)
        self.titlebar.pack(fill="x", side="top")

        sep = tk.Frame(self.root, bg=DARK["accent"], height=1)
        sep.pack(fill="x", side="top")

        # Строка состояния создаётся ДО основной области: так при
        # минимальной высоте окна она не вытесняется содержимым.
        self.status_var = tk.StringVar(value="Готово.")
        status_wrap = tk.Frame(self.root, bg=DARK["bg_alt"])
        status_wrap.pack(fill="x", side="bottom")
        tk.Frame(status_wrap, bg=DARK["border"], height=1).pack(fill="x")
        tk.Label(
            status_wrap, textvariable=self.status_var,
            anchor="w", bg=DARK["bg_alt"], fg=DARK["fg_dim"],
            padx=16, pady=5, font=(FONT, 9),
        ).pack(fill="x")

        self.tabbar = TabBar(self.root)
        self.tabbar.pack(fill="both", expand=True)

        self.tab_play = tk.Frame(self.tabbar.content, bg=DARK["bg"])
        self.tab_accounts = tk.Frame(self.tabbar.content, bg=DARK["bg"])
        self.tab_dual = tk.Frame(self.tabbar.content, bg=DARK["bg"])
        self.tab_server = tk.Frame(self.tabbar.content, bg=DARK["bg"])
        self.tab_news = tk.Frame(self.tabbar.content, bg=DARK["bg"])
        self.tab_settings = tk.Frame(self.tabbar.content, bg=DARK["bg"])

        self._build_play_tab()
        self._build_accounts_tab()
        self._build_dual_tab()
        self._build_server_tab()
        self._build_news_tab()
        self._build_settings_tab()

        self.tabbar.add("play", "Игра", self.tab_play, icon="play")
        self.tabbar.add("dual", "Два экрана", self.tab_dual, icon="dual")
        self.tabbar.add("server", "Сервер", self.tab_server, icon="server")
        self.tabbar.add("news", "Новости", self.tab_news, icon="news")
        self.tabbar.add("accounts", "Аккаунты", self.tab_accounts, icon="user")
        self.tabbar.add("settings", "Настройки", self.tab_settings, icon="gear")

        self._build_nav_chip()

    def _build_nav_chip(self):
        """Плашка с активным аккаунтом внизу бокового меню."""
        side_bg = DARK["side_bg"]
        footer = self.tabbar.footer
        tk.Frame(footer, bg=DARK["border"], height=1).pack(
            fill="x", pady=(0, 10))
        chip = tk.Frame(footer, bg=side_bg)
        chip.pack(fill="x")
        head = self._make_head_label(
            chip, lambda: self.settings.get("active_account") or "",
            size=32, bg=side_bg)
        head.pack(side="left")
        col = tk.Frame(chip, bg=side_bg)
        col.pack(side="left", padx=(10, 0), fill="x", expand=True)
        self._chip_nick = tk.Label(col, text="", bg=side_bg, fg=DARK["fg"],
                                   font=(FONT, 10, "bold"), anchor="w")
        self._chip_nick.pack(fill="x")
        self._chip_sub = tk.Label(col, text="активный аккаунт", bg=side_bg,
                                  fg=DARK["fg_dim"], font=(FONT, 8),
                                  anchor="w")
        self._chip_sub.pack(fill="x")
        self._update_nav_chip()

    def _update_nav_chip(self):
        try:
            nick = self.settings.get("active_account") or ""
            self._chip_nick.configure(text=nick or "нет аккаунта")
        except Exception:
            pass

    def toast(self, text: str, kind: str = "info"):
        try:
            colors = {"info": DARK["accent"], "ok": DARK["ok"],
                      "error": DARK["danger"]}
            bg = colors.get(kind, DARK["accent"])

            # Было ли у лаунчера фокус до тоста — если да и тост его
            # отобрал, вернём (иначе после «Добавить» поле ника «мертвое»).
            try:
                had_focus = self.root.focus_displayof() is not None
                prev_focus = self.root.focus_get()
            except Exception:
                had_focus, prev_focus = False, None

            win = tk.Toplevel(self.root)
            win.withdraw()
            win.overrideredirect(True)
            win.configure(bg=bg)
            tk.Label(win, text=text, bg=bg, fg="#ffffff",
                     font=("Segoe UI", 10), padx=16, pady=10).pack()
            win.update_idletasks()
            _no_activate(win)
            win.deiconify()

            def _restore_focus():
                try:
                    if not had_focus or not self.root.winfo_exists():
                        return
                    if self.root.focus_displayof() is None:
                        self.root.focus_force()
                    if prev_focus is not None and prev_focus.winfo_exists():
                        prev_focus.focus_set()
                except Exception:
                    pass

            self.root.after(60, _restore_focus)
            w = win.winfo_reqwidth()
            h = win.winfo_reqheight()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            x = sw - w - 20
            y0 = sh - h - 20
            y1 = sh - h - 60
            win.geometry(f"{w}x{h}+{x}+{y0}")

            for i in range(1, 11):
                win.after(i * 12, lambda i=i: _safe(
                    win.geometry,
                    f"{w}x{h}+{x}+{int(y0 + (y1 - y0) * i / 10)}"))
            win.after(3000, win.destroy)
        except Exception:
            pass

    def _startup_tasks(self):
        """Первые действия после заставки: ники, затем проверка обновлений."""
        self.prompt_first_run_nicks()
        self.root.after(1000, self.start_update_check)

    def _open_url(self, url):
        try:
            webbrowser.open(url)
        except Exception as e:
            core.log_exception("_open_url", e)
            messagebox.showinfo(
                "Ссылка", f"Не удалось открыть браузер. Адрес:\n{url}",
                parent=self.root)

    def _on_close(self):
        try:
            try:
                if not self._hidden_for_game:
                    self.settings["window_geometry"] = self.root.geometry()
                    core.save_settings(self.settings)
            except Exception:
                pass

            running = []
            if self.game_process and self.game_process.poll() is None:
                running.append("основной")
            if self.gamepad_process and self.gamepad_process.poll() is None:
                running.append("геймпадный")
            if running:
                if not messagebox.askyesno(
                        "Выход",
                        f"Запущены клиенты: {', '.join(running)}.\n"
                        "Закрыть лаунчер? Игра продолжит работать.",
                        parent=self.root):
                    return
            self.root.destroy()
        except Exception:
            try:
                self.root.destroy()
            except Exception:
                pass


def run():
    try:
        updater.cleanup_old()
    except Exception:
        pass

    try:
        apply_palette(core.load_settings().get("theme") or DEFAULT_THEME)
    except Exception as e:
        core.log_exception("apply_palette", e)

    # Свой идентификатор приложения — кнопка на панели задач не
    # склеивается с python.exe и берёт нашу иконку.
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "MCMT.Launcher")
        except Exception:
            pass

    try:
        root = tk.Tk()
    except Exception as e:
        print("КРИТИЧЕСКАЯ ОШИБКА: не удалось создать окно Tk.")
        print(e)
        raise

    # Прячем главное окно полностью (alpha=0), не withdraw —
    # чтобы Tk корректно мапил дочерний Toplevel-splash.
    try:
        root.geometry("900x640+-2000+-2000")
        root.attributes("-alpha", 0.0)
        root.update_idletasks()
    except Exception:
        pass

    try:
        app = LauncherGUI(root)
    except Exception as e:
        core.log_exception("LauncherGUI_init", e)
        try:
            root.attributes("-alpha", 1.0)
        except Exception:
            pass
        try:
            messagebox.showerror(
                "Критическая ошибка",
                f"Не удалось инициализировать лаунчер:\n{e}")
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass
        raise

    splash_holder = {"splash": None, "closed": False}

    def _show_main():
        if splash_holder["closed"]:
            return
        splash_holder["closed"] = True
        app._startup_splash = False
        try:
            app.enable_taskbar_button(_finish_show)
        except Exception as e:
            core.log_exception("enable_taskbar_button", e)
            _finish_show()

    def _finish_show():
        try:
            root.attributes("-alpha", 1.0)
            app._reapply_geometry()
            root.update_idletasks()
            root.lift()
            root.attributes("-topmost", True)
            root.after(80, lambda: _safe(
                root.attributes, "-topmost", False))
            root.focus_force()
            root.after(400, app._startup_tasks)
        except Exception as e:
            core.log_exception("_show_main", e)
            try:
                root.attributes("-alpha", 1.0)
            except Exception:
                pass

    try:
        splash_holder["splash"] = Splash(root, on_done=_show_main)
    except Exception as e:
        core.log_exception("Splash_init", e)
        _show_main()

    try:
        root.mainloop()
    except Exception as e:
        core.log_exception("mainloop", e)
        try:
            root.attributes("-alpha", 1.0)
        except Exception:
            pass
        try:
            messagebox.showerror("Критическая ошибка", str(e))
        except Exception:
            pass
        raise