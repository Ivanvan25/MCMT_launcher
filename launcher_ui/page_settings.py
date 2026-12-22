"""Страница «Настройки»."""
from .common import *
from .graphics import *


class SettingsPage:
    def _build_settings_tab(self):
        outer = self.tab_settings

        canvas = tk.Canvas(outer, bg=DARK["bg"], highlightthickness=0,
                           borderwidth=0)
        vbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview,
                             style="Page.Vertical.TScrollbar")
        canvas.configure(yscrollcommand=vbar.set)

        vbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        f = tk.Frame(canvas, bg=DARK["bg"])
        window_id = canvas.create_window((0, 0), window=f, anchor="nw")

        def _on_frame_configure(_e=None):
            try:
                canvas.configure(scrollregion=canvas.bbox("all"))
            except Exception:
                pass

        def _on_canvas_configure(event):
            try:
                canvas.itemconfigure(window_id, width=event.width)
            except Exception:
                pass

        def _on_mousewheel(event):
            try:
                if not canvas.winfo_viewable():
                    return
                delta = -1 * (event.delta // 120) if event.delta else 0
                if delta:
                    canvas.yview_scroll(delta, "units")
            except Exception:
                pass

        def _on_mousewheel_linux(event):
            try:
                if not canvas.winfo_viewable():
                    return
                if getattr(event, "num", None) == 4:
                    canvas.yview_scroll(-1, "units")
                elif getattr(event, "num", None) == 5:
                    canvas.yview_scroll(1, "units")
            except Exception:
                pass

        f.bind("<Configure>", _on_frame_configure)
        canvas.bind("<Configure>", _on_canvas_configure)
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Button-4>", _on_mousewheel_linux)
        canvas.bind_all("<Button-5>", _on_mousewheel_linux)

        inner = tk.Frame(f, bg=DARK["bg"])
        inner.pack(fill="both", expand=True, padx=(0, 12), pady=(0, 8))

        head = tk.Frame(inner, bg=DARK["bg"])
        head.pack(fill="x", pady=(0, GAP))
        page_header(head, "Настройки",
                    "Изменения сохраняются автоматически"
                    ).pack(side="left")
        HoverButton(head, "Сбросить к умолчанию", self.reset_settings,
                    kind="ghost", font=(FONT, 10),
                    outer_bg=DARK["bg"]).pack(side="right", anchor="n")

        def card(title=None, **kw):
            c = make_card(inner, title=title, **kw)
            c.card_outer.pack(fill="x", pady=(0, GAP))
            return c

        # заметная карточка автоподключения — самая первая в настройках
        self._build_autoconnect_card(inner)

        theme_frame = card("Оформление")
        self._build_theme_picker(theme_frame)
        self._build_skin3d_option(theme_frame)

        gfx_frame = card("Графика")
        self._build_graphics_card(gfx_frame)

        # ---------- память ----------
        mem_frame = card("Память")
        self.ram_value_var = tk.StringVar(value="—")
        self.ram_scale = self._ram_row(
            mem_frame, "Основной клиент", self.ram_value_var,
            self._on_ram_scale_move)
        self.dual_ram_value_var = tk.StringVar(value="—")
        self.dual_ram_scale = self._ram_row(
            mem_frame, "Второй клиент (два экрана)",
            self.dual_ram_value_var, self._on_dual_ram_scale_move)

        # ---------- окно и аргументы ----------
        win_frame = card("Окно и запуск")

        self.set_fullscreen_var = tk.BooleanVar()
        switch_row(win_frame, "Полноэкранный режим",
                   "Если выключено — игра откроется в окне заданного "
                   "размера.", self.set_fullscreen_var, pady=(0, 6))

        field = form_row(win_frame, "Размер окна")
        self.set_width_var = tk.StringVar()
        self._entry_width = ttk.Entry(
            field, textvariable=self.set_width_var, width=7,
            font=(FONT, 10), justify="center")
        self._entry_width.pack(side="left")
        tk.Label(field, text="×", bg=DARK["bg_card"], fg=DARK["fg_dim"],
                 font=(FONT, 11)).pack(side="left", padx=10)
        self.set_height_var = tk.StringVar()
        self._entry_height = ttk.Entry(
            field, textvariable=self.set_height_var, width=7,
            font=(FONT, 10), justify="center")
        self._entry_height.pack(side="left")
        tk.Label(field, text="пикселей", bg=DARK["bg_card"],
                 fg=DARK["fg_dim"], font=(FONT, 9)).pack(
                     side="left", padx=(10, 0))

        field = form_row(win_frame, "Доп. JVM-аргументы")
        self.set_jvm_var = tk.StringVar()
        self._entry_jvm = ttk.Entry(
            field, textvariable=self.set_jvm_var, font=(FONT, 10))
        self._entry_jvm.pack(fill="x")

        field = form_row(win_frame, "Доп. аргументы игры", pady=(6, 0))
        self.set_game_var = tk.StringVar()
        self._entry_game = ttk.Entry(
            field, textvariable=self.set_game_var, font=(FONT, 10))
        self._entry_game.pack(fill="x")

        # ---------- файлы ----------
        files_frame = card("Файлы")

        field = form_row(files_frame, "Игра", top=True)
        self._path_label(field, core.MINECRAFT_DIR)
        self._button_row(field, (
            ("Открыть папку", self.on_open_folder, "ghost"),
            ("Переустановить", self.on_reinstall_minecraft,
             "ghost"),
        ))

        field = form_row(files_frame, "Второй клиент", top=True)
        self._path_label(field, core.MINECRAFT_DIR_GAMEPAD)
        self._button_row(field, (
            ("Открыть папку", self.on_open_gamepad_folder, "ghost"),
            ("Переустановить", self.on_reinstall_dual_screen, "ghost"),
        ))

        field = form_row(files_frame, "Java", top=True, pady=(6, 0))
        self._path_label(field, core.JAVA_DIR)

        # ---------- опасная зона ----------
        danger_frame = card("Опасная зона", title_fg=DARK["danger"])
        self._danger_row(
            danger_frame, "Удалить все файлы игры",
            "Полное удаление папки minecraft_files со всеми модами, "
            "мирами и настройками. При следующем запуске всё скачается "
            "заново.", self.on_delete_minecraft_files, pady=(0, 6))
        self._danger_row(
            danger_frame, "Удалить файлы второго клиента",
            "Удаляется только папка второго клиента. Основной клиент "
            "не трогается.", self.on_delete_dual_screen_files,
            pady=(6, 0))

        for entry in (self._entry_width, self._entry_height,
                      self._entry_jvm, self._entry_game):
            entry.bind("<FocusOut>", lambda _e: self._auto_save_settings())
            entry.bind("<Return>", lambda _e: self._auto_save_settings())

        # Ctrl+V / C / X / A в поле JVM-аргументов при любой раскладке
        self._enable_clipboard_keys(self._entry_jvm)

        self.set_fullscreen_var.trace_add(
            "write", lambda *_: self._auto_save_settings())
        self.set_autoconnect_var.trace_add(
            "write", lambda *_: self._auto_save_settings())

        self.ram_scale.bind("<ButtonRelease-1>",
                            lambda _e: self._auto_save_settings())
        self.dual_ram_scale.bind("<ButtonRelease-1>",
                                 lambda _e: self._auto_save_settings())

    # ================= МЕЛКИЕ СБОРЩИКИ СТРОК =================
    @staticmethod
    def _enable_clipboard_keys(entry):
        """
        Ctrl+V / C / X / A в поле ввода при любой раскладке клавиатуры.
        Tk привязывает вставку к букве, и при русской раскладке Ctrl+V
        не срабатывает, поэтому смотрим на код клавиши (только Windows).
        """
        if os.name != "nt":
            return
        actions = {86: "<<Paste>>", 67: "<<Copy>>", 88: "<<Cut>>"}

        def on_key(e):
            try:
                if e.state & 0x20000:       # Alt (в т.ч. AltGr) — не трогаем
                    return None
                if e.keycode == 65:         # A — выделить всё
                    entry.select_range(0, "end")
                    entry.icursor("end")
                    return "break"
                ev = actions.get(e.keycode)
                if ev:
                    entry.event_generate(ev)
                    return "break"
            except Exception as ex:
                core.log_exception("clipboard_keys", ex)
            return None

        entry.bind("<Control-KeyPress>", on_key)

    def _ram_row(self, parent, label, value_var, command):
        """Строка памяти: крупное значение и ползунок. Возвращает ползунок."""
        field = form_row(
            parent, label,
            hint=f"от {self._fmt_gb(self.ram_min_mb)} "
                 f"до {self._fmt_gb(self.ram_max_mb)}",
            top=True)
        _cl(field, textvariable=value_var,
            style="CardBig.TLabel").pack(anchor="w")
        scale = SliderBar(field, from_=self.ram_min_mb,
                          to=self.ram_max_mb, command=command)
        scale.pack(fill="x", pady=(4, 0))
        return scale

    @staticmethod
    def _path_label(parent, text):
        """Серый путь к папке; переносится по ширине карточки."""
        lb = tk.Label(parent, text=text, bg=DARK["bg_card"],
                      fg=DARK["fg_dim"], font=(FONT, 9), justify="left",
                      anchor="w", wraplength=300)
        lb.bind("<Configure>",
                lambda e, l=lb: l.configure(
                    wraplength=max(160, e.width - 4)))
        lb.pack(fill="x")
        return lb

    @staticmethod
    def _button_row(parent, buttons):
        """Ряд кнопок слева направо: (текст, команда, вид)."""
        row = tk.Frame(parent, bg=DARK["bg_card"])
        row.pack(fill="x", pady=(8, 0))
        for i, (text, command, kind) in enumerate(buttons):
            HoverButton(row, text, command, kind=kind, font=(FONT, 10),
                        outer_bg=DARK["bg_card"]).pack(
                            side="left", padx=(0 if i == 0 else 8, 0))
        return row

    @staticmethod
    def _danger_row(parent, title, text, command, pady=6):
        """Строка опасного действия: слева описание, справа красная кнопка."""
        bg = DARK["bg_card"]
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", pady=pady)
        HoverButton(row, "Удалить", command, kind="danger",
                    outer_bg=bg).pack(side="right", anchor="n",
                                      padx=(16, 0))
        box = tk.Frame(row, bg=bg)
        box.pack(side="left", fill="x", expand=True)
        tk.Label(box, text=title, bg=bg, fg=DARK["fg"], font=(FONT, 10),
                 anchor="w").pack(fill="x")
        lb = tk.Label(box, text=text, bg=bg, fg=DARK["fg_dim"],
                      font=(FONT, 9), justify="left", anchor="w",
                      wraplength=300)
        lb.bind("<Configure>",
                lambda e, l=lb: l.configure(
                    wraplength=max(160, e.width - 4)))
        lb.pack(fill="x", pady=(2, 0))

    # ================= АВТОПОДКЛЮЧЕНИЕ К СЕРВЕРУ =================
    def _build_autoconnect_card(self, parent):
        """
        Отдельная заметная карточка: крупный заголовок, статус и
        переключатель. Кликабельна вся карточка. По умолчанию выключено.
        """
        card = make_card(parent)
        card.card_outer.pack(fill="x", pady=(0, GAP))
        bg = DARK["bg_card"]

        self.set_autoconnect_var = tk.BooleanVar(value=False)

        row = tk.Frame(card, bg=bg)
        row.pack(fill="x")

        # переключатель первым: в узком окне текст ужмётся, а не он
        switch = ToggleSwitch(row, self.set_autoconnect_var, outer_bg=bg)
        switch.pack(side="right", padx=(16, 0))

        text_box = tk.Frame(row, bg=bg)
        text_box.pack(side="left", fill="x", expand=True)

        title = tk.Label(text_box, text="Автоподключение к серверу",
                         bg=bg, fg=DARK["fg"], font=(FONT, 13, "bold"),
                         anchor="w")
        title.pack(fill="x")

        self._autoconnect_state = tk.Label(
            text_box, text="", bg=bg, fg=DARK["fg_dim"],
            font=(FONT, 10, "bold"), anchor="w")
        self._autoconnect_state.pack(fill="x", pady=(2, 0))

        desc = tk.Label(
            text_box,
            text="Игра сразу зайдёт на сервер MCMT, минуя главное меню. "
                 "Если сервер не отвечает, откроется обычное меню. "
                 "Действует для основного клиента.",
            bg=bg, fg=DARK["fg_dim"], font=(FONT, 9),
            justify="left", anchor="w", wraplength=380)
        desc.pack(fill="x", pady=(6, 0))
        desc.bind("<Configure>",
                  lambda e: desc.configure(wraplength=max(200, e.width - 4)))

        # клик в любом месте карточки переключает настройку
        for w in (row, text_box, title, self._autoconnect_state, desc):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e: switch.toggle())

        self.set_autoconnect_var.trace_add(
            "write", lambda *_: self._refresh_autoconnect_state())
        self._refresh_autoconnect_state()

    def _refresh_autoconnect_state(self):
        try:
            on = bool(self.set_autoconnect_var.get())
            self._autoconnect_state.configure(
                text="● Включено" if on else "○ Выключено",
                fg=DARK["ok"] if on else DARK["fg_dim"])
        except Exception:
            pass

    @staticmethod
    def _fmt_gb(mb: int) -> str:
        if mb % 1024 == 0:
            return f"{mb // 1024} ГБ"
        return f"{mb / 1024:.1f} ГБ"

    def _on_ram_scale_move(self, value):
        mb = int(round(float(value) / 512.0) * 512)
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        self._ram_current_mb = mb
        self.ram_value_var.set(self._fmt_gb(mb))

    def _set_ram_from_mb(self, mb: int):
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        mb = int(round(mb / 512.0) * 512)
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        self._ram_current_mb = mb
        self.ram_scale.set(mb)
        self.ram_value_var.set(self._fmt_gb(mb))

    # ================= ПРЕСЕТЫ ГРАФИКИ =================
    def _build_graphics_card(self, parent):
        self._gfx_ids = {p[1]: p[0] for p in GRAPHICS_PRESETS}
        bg = DARK["bg_card"]

        field = form_row(parent, "Пресет", pady=(0, 10))
        self.gfx_combo = DarkCombo(
            field, values=[p[1] for p in GRAPHICS_PRESETS],
            font=(FONT, 10), on_select=self._on_gfx_pick)
        self.gfx_combo.pack(fill="x")

        self.gfx_desc_label = tk.Label(
            parent, text="", bg=bg, fg=DARK["fg"],
            font=(FONT, 10), justify="left", anchor="w", wraplength=420)
        self.gfx_desc_label.pack(fill="x", pady=(0, 6))

        self.gfx_detail_label = tk.Label(
            parent, text="", bg=bg, fg=DARK["fg_dim"],
            font=(FONT, 9), justify="left", anchor="w", wraplength=420)
        self.gfx_detail_label.pack(fill="x", pady=(0, 6))

        for lbl in (self.gfx_desc_label, self.gfx_detail_label):
            lbl.bind("<Configure>",
                     lambda e, l=lbl: l.configure(
                         wraplength=max(200, e.width - 4)))

        btn_row = tk.Frame(parent, bg=bg)
        btn_row.pack(fill="x", pady=(4, 10))
        HoverButton(btn_row, "Применить сейчас", self._on_gfx_apply_now,
                    kind="ghost", font=(FONT, 10),
                    outer_bg=bg).pack(side="left")

        note = tk.Label(
            parent,
            text="Пресет вписывается в options.txt при выборе и при каждом "
                 "запуске игры (для обоих клиентов) и заменяет настройки "
                 "графики из игры. Чтобы настраивать графику вручную, "
                 "выбери «Как в игре».",
            bg=bg, fg=DARK["fg_dim"], font=(FONT, 9),
            justify="left", anchor="w", wraplength=420)
        note.pack(fill="x")
        note.bind("<Configure>",
                  lambda e: note.configure(wraplength=max(200, e.width - 4)))

    def _gfx_current_id(self):
        return gfx_preset(self.settings.get("graphics_preset")
                          or GFX_DEFAULT)[0]

    def _refresh_gfx_ui(self):
        try:
            pid, name, desc, _opts = gfx_preset(self._gfx_current_id())
            self.gfx_combo.set(name)
            self.gfx_desc_label.configure(text=desc)
            self.gfx_detail_label.configure(text=gfx_summary(pid))
        except Exception as e:
            core.log_exception("_refresh_gfx_ui", e)

    def _graphics_game_alive(self) -> bool:
        return any(p is not None and p.poll() is None
                   for p in (self.game_process, self.gamepad_process))

    def _apply_graphics_preset(self, minecraft_dir, create=False) -> bool:
        """Вписывает выбранный пресет в options.txt папки игры."""
        try:
            return apply_graphics_preset(
                minecraft_dir, self._gfx_current_id(),
                create=create, log=self.log)
        except Exception as e:
            core.log_exception("apply_graphics_preset", e)
            try:
                self.log(f"Графика: не удалось записать пресет: {e}")
            except Exception:
                pass
            return False

    def _apply_gfx_now(self):
        """Применяет пресет к уже существующим папкам клиентов."""
        pid = self._gfx_current_id()
        name = gfx_preset(pid)[1]
        done = 0
        for d in (core.MINECRAFT_DIR, core.MINECRAFT_DIR_GAMEPAD):
            if self._apply_graphics_preset(d):
                done += 1
        if done:
            self.toast(f"Пресет «{name}» применён", "ok")
            self.set_status(f"Графика: пресет «{name}» записан в игру.")
        else:
            self.toast("Игра ещё не установлена — пресет применится "
                       "при первом запуске.")

    def _on_gfx_pick(self, name=None):
        try:
            name = name or self.gfx_combo.get()
            pid = self._gfx_ids.get(name, GFX_DEFAULT)
            self.settings["graphics_preset"] = pid
            self._refresh_gfx_ui()
            self._auto_save_settings()

            if not gfx_options(pid):
                self.toast("Лаунчер больше не меняет графику.")
            elif self._graphics_game_alive():
                self.toast("Игра запущена: пресет применится при "
                           "следующем запуске.")
            else:
                self._apply_gfx_now()
        except Exception as e:
            core.log_exception("_on_gfx_pick", e)

    def _on_gfx_apply_now(self):
        try:
            if not gfx_options(self._gfx_current_id()):
                self.toast("Выбран пресет «Как в игре» — менять нечего.")
                return
            if self._graphics_game_alive():
                messagebox.showwarning(
                    "Игра запущена",
                    "Пока Minecraft открыт, он перезапишет options.txt "
                    "при выходе. Закрой игру и примени пресет снова — "
                    "либо просто запусти игру: пресет применится сам.",
                    parent=self.root)
                return
            self._apply_gfx_now()
        except Exception as e:
            core.log_exception("_on_gfx_apply_now", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    # ================= ТЕМА ОФОРМЛЕНИЯ =================
    def _build_theme_picker(self, parent):
        cur = self.settings.get("theme") or DEFAULT_THEME
        self._theme_id = theme_by_id(cur)[0]
        self._theme_widgets = {}
        bg = DARK["bg_card"]

        # Сетка 4 × 2: ровные столбцы при любой ширине окна.
        grid = tk.Frame(parent, bg=bg)
        grid.pack(fill="x")
        cols = 4
        for c in range(cols):
            grid.columnconfigure(c, weight=1, uniform="theme")

        for i, (tid, name, accent, _hi, base) in enumerate(THEMES):
            cell = tk.Frame(grid, bg=bg, cursor="hand2")
            cell.grid(row=i // cols, column=i % cols, sticky="w", pady=4)
            cv = tk.Canvas(cell, width=34, height=34, bg=bg,
                           highlightthickness=0, cursor="hand2")
            cv.pack(side="left")
            lbl = tk.Label(cell, text=name, bg=bg, fg=DARK["fg_dim"],
                           font=(FONT, 9), cursor="hand2")
            lbl.pack(side="left", padx=(8, 0))
            for w in (cell, cv, lbl):
                w.bind("<Button-1>", lambda _e, t=tid: self._on_theme_pick(t))
            self._theme_widgets[tid] = (cv, lbl, accent, base)

        tk.Label(parent,
                 text="Тема применяется после перезапуска лаунчера.",
                 bg=bg, fg=DARK["fg_dim"], font=(FONT, 9),
                 anchor="w").pack(fill="x", pady=(8, 0))
        self._refresh_theme_swatches()

    # ================= 3D-МОДЕЛЬ СКИНА =================
    def _build_skin3d_option(self, parent):
        """Переключатель: 3D-модель скина на главной или плоская картинка."""
        divider(parent, pady=(12, 10))

        self.set_skin3d_var = tk.BooleanVar(value=False)
        switch_row(parent, "3D-модель скина на главной",
                   "Выключено — просто картинка скина спереди. Включённая "
                   "модель медленно вращается, её можно покрутить мышью. "
                   "Пока идёт подготовка к игре и сама игра, модель "
                   "отключается, чтобы не расходовать ресурсы.",
                   self.set_skin3d_var, pady=0)

        self.set_skin3d_var.trace_add(
            "write", lambda *_: self._on_skin3d_toggle())

    def _on_skin3d_toggle(self):
        """Галочку нажали: сохраняем и сразу меняем вид на главной."""
        try:
            if not getattr(self, "_ui_ready", False):
                return
            self._auto_save_settings()
            self._update_skin3d()
        except Exception as e:
            core.log_exception("_on_skin3d_toggle", e)

    def _refresh_theme_swatches(self):
        for tid, (cv, lbl, accent, base) in self._theme_widgets.items():
            cv.delete("all")
            if base == "amoled":
                cv.create_oval(6, 6, 28, 28, fill="#000000",
                               outline=accent, width=3)
            else:
                cv.create_oval(6, 6, 28, 28, fill=accent, outline=accent)
            selected = (tid == self._theme_id)
            if selected:
                cv.create_oval(1, 1, 33, 33, outline=DARK["fg"], width=2)
            lbl.configure(fg=DARK["fg"] if selected else DARK["fg_dim"])

    def _on_theme_pick(self, tid):
        if tid == getattr(self, "_theme_id", None):
            return
        self._theme_id = tid
        self.settings["theme"] = tid
        self._refresh_theme_swatches()
        try:
            self.settings = self._collect_settings()
            core.save_settings(self.settings)
        except Exception as e:
            core.log_exception("save_theme", e)

        game_alive = any(
            p is not None and p.poll() is None
            for p in (self.game_process, self.gamepad_process))
        if game_alive or self._busy:
            self.toast("Тема применится после перезапуска лаунчера.")
            return

        if messagebox.askyesno(
                "Тема оформления",
                "Новая тема применится после перезапуска лаунчера.\n\n"
                "Перезапустить сейчас?", parent=self.root):
            self._restart_app()
        else:
            self.toast("Тема применится при следующем запуске.")

    def _restart_app(self):
        try:
            self.settings = self._collect_settings()
            core.save_settings(self.settings)
            updater.relaunch()
            self.root.after(200, self.root.destroy)
        except Exception as e:
            core.log_exception("restart_app", e)
            messagebox.showerror(
                "Перезапуск",
                f"Не удалось перезапустить лаунчер:\n{e}\n\n"
                f"Запусти его вручную.", parent=self.root)

    def _load_settings_to_ui(self):
        s = self.settings
        try:
            ram_mb = core.parse_ram_to_mb(s.get("max_ram", "4G"))
        except Exception:
            ram_mb = 4096
        self._set_ram_from_mb(ram_mb)

        self.set_width_var.set(str(s.get("width", 1280)))
        self.set_height_var.set(str(s.get("height", 720)))
        self.set_fullscreen_var.set(bool(s.get("fullscreen", False)))
        self.set_jvm_var.set(" ".join(s.get("jvm_arguments") or []))
        self.set_game_var.set(" ".join(s.get("game_arguments") or []))

        try:
            dual_mb = core.parse_ram_to_mb(s.get("dual_max_ram", "4G"))
        except Exception:
            dual_mb = 4096
        self._set_dual_ram_from_mb(dual_mb)

        self._refresh_gfx_ui()

        # Две последние галочки ставятся в самом конце: их смена запускает
        # автосохранение, а к этому моменту остальные поля уже обновлены.
        self.set_skin3d_var.set(bool(s.get("skin_3d", False)))
        self.set_autoconnect_var.set(bool(s.get("auto_connect", False)))

    def _collect_settings(self):
        s = dict(self.settings)
        mb = int(getattr(self, "_ram_current_mb", self.ram_min_mb))
        s["max_ram"] = core.format_ram(mb)

        try:
            s["width"] = int(self.set_width_var.get() or 1280)
        except ValueError:
            s["width"] = 1280
        try:
            s["height"] = int(self.set_height_var.get() or 720)
        except ValueError:
            s["height"] = 720
        s["fullscreen"] = bool(self.set_fullscreen_var.get())
        s["auto_connect"] = bool(self.set_autoconnect_var.get())
        s["jvm_arguments"] = self.set_jvm_var.get().split()
        s["game_arguments"] = self.set_game_var.get().split()
        s["skin_3d"] = bool(self.set_skin3d_var.get())

        s["dual_max_ram"] = core.format_ram(
            int(getattr(self, "_dual_ram_current_mb", self.ram_min_mb)))

        s["dual_main_account"] = getattr(self, "_dual_main_account", "") or ""
        s["dual_gamepad_account"] = getattr(self, "_dual_gamepad_account", "") or ""

        try:
            if not getattr(self, "_hidden_for_game", False):
                s["window_geometry"] = self.root.geometry()
        except Exception:
            pass

        return s

    def _auto_save_settings(self):
        try:
            if not getattr(self, "_ui_ready", False):
                return
            self.settings = self._collect_settings()
            core.save_settings(self.settings)
        except Exception as e:
            core.log_exception("auto_save_settings", e)

    def save_settings_from_ui(self) -> bool:
        try:
            self.settings = self._collect_settings()
        except Exception as e:
            messagebox.showerror("Ошибка настроек", str(e), parent=self.root)
            return False

        try:
            core.save_settings(self.settings)
        except Exception as e:
            messagebox.showerror(
                "Ошибка сохранения",
                f"Не могу сохранить settings.json:\n{e}", parent=self.root)
            return False

        self.log("Настройки сохранены.")
        self.set_status("Настройки сохранены.")
        return True

    def reset_settings(self):
        try:
            if messagebox.askyesno("Сброс", "Сбросить настройки?",
                                   parent=self.root):
                accounts = list(self.settings.get("accounts") or [])
                active = self.settings.get("active_account", "")
                geo = self.settings.get("window_geometry", "")
                theme = self.settings.get("theme", DEFAULT_THEME)
                self.settings = dict(core.DEFAULT_SETTINGS)
                self.settings["theme"] = theme
                self.settings["accounts"] = accounts
                self.settings["active_account"] = active
                self.settings["window_geometry"] = geo
                self._load_settings_to_ui()
                core.save_settings(self.settings)
                self.log("Настройки сброшены.")
        except Exception as e:
            core.log_exception("reset_settings", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def on_open_folder(self):
        try:
            core.open_minecraft_folder()
            self.log("Открываю папку игры.")
        except core.LauncherError as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)
        except Exception as e:
            core.log_exception("on_open_folder", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def on_delete_minecraft_files(self):
        if self.game_process and self.game_process.poll() is None:
            messagebox.showwarning(
                "Игра запущена",
                "Сначала закрой Minecraft, потом удаляй файлы.",
                parent=self.root)
            return
        if self._busy:
            messagebox.showinfo("Занято", "Лаунчер уже что-то делает.",
                                parent=self.root)
            return

        ok = messagebox.askyesno(
            "Удалить все файлы игры?",
            "Точно удалить папку со всеми файлами игры?\n\n"
            f"{core.MINECRAFT_DIR}\n\n"
            "Будут удалены: миры, моды, настройки, ресурспаки, "
            "шейдеры, логи. Всё это скачается заново при следующем "
            "запуске.\n\n"
            "Продолжить?",
            icon="warning",
            parent=self.root,
        )
        if not ok:
            self.log("Удаление файлов отменено.")
            return

        self._busy = True
        self.set_status("Удаляю файлы игры...")
        self.log("=== Удаление файлов игры ===")

        logger = core.Logger(
            log_cb=self.log,
            status_cb=self.set_status,
            progress_cb=self.set_progress,
        )

        def worker():
            try:
                core.delete_minecraft_files(logger)
                self.log("Готово. Файлы удалены.")
                self.log("При следующем запуске Minecraft скачается заново.")
                self.set_status("Файлы игры удалены.")
                self.root.after(0, lambda: self.toast(
                    "Файлы игры удалены", "ok"))
            except core.LauncherError as e:
                core.log_exception("delete_minecraft_files", e)
                self.log(f"ОШИБКА: {e}")
                self.set_status("Ошибка удаления.")
                self.root.after(0, lambda: messagebox.showerror(
                    "Ошибка удаления", str(e), parent=self.root))
            except Exception as e:
                core.log_exception("delete_minecraft_files_unexpected", e)
                self.log(f"НЕПРЕДВИДЕННАЯ ОШИБКА: {e}")
                self.set_status("Ошибка удаления.")
                self.root.after(0, lambda: messagebox.showerror(
                    "Ошибка удаления",
                    f"{e}\n\nПодробности в launcher_error.log",
                    parent=self.root))
            finally:
                def _done():
                    self._busy = False
                self.root.after(0, _done)

        threading.Thread(target=worker, daemon=True).start()

    def on_reinstall_minecraft(self):
        try:
            ok = messagebox.askyesno(
                "Переустановить Minecraft?",
                "Ванильный клиент Minecraft будет скачан заново.\n\n"
                "Папка mods/, миры (saves/), ресурспаки и настройки "
                "игры НЕ удаляются.\n\n"
                "Продолжить?",
                icon="question",
                parent=self.root,
            )
            if not ok:
                return
            self._force_vanilla_install = True
            self.log("Помечено: Minecraft будет переустановлен "
                     "при следующем запуске.")
            self.set_status("Minecraft будет переустановлен.")
            self.toast("Minecraft будет переустановлен", "info")
        except Exception as e:
            core.log_exception("on_reinstall_minecraft", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)