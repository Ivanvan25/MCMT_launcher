"""Страница «Два экрана»."""
from .common import *


class DualPage:
    def _build_dual_tab(self):
        f = self.tab_dual
        card_bg = DARK["bg_card"]

        page_header(f, "Два экрана",
                    "Два клиента Minecraft — второй управляется геймпадом"
                    ).pack(anchor="w", pady=(0, GAP))

        # ---------- аккаунты ----------
        accounts_card = make_card(f, title="Аккаунты")
        accounts_card.card_outer.pack(fill="x", pady=(0, GAP))
        self.dual_accounts_frame = accounts_card.card_outer

        grid = tk.Frame(accounts_card, bg=card_bg)
        grid.pack(fill="x")
        grid.columnconfigure(1, minsize=150)
        grid.columnconfigure(2, weight=1)

        rows = (
            ("Основной клиент", lambda: self._dual_main_account,
             "dual_main_combo", self._on_dual_main_account_change),
            ("Клиент с геймпадом", lambda: self._dual_gamepad_account,
             "dual_gamepad_combo", self._on_dual_gamepad_account_change),
        )
        for i, (text, getter, attr, callback) in enumerate(rows):
            pady = (0, 8) if i == 0 else (0, 0)
            self._make_head_label(grid, getter, size=28).grid(
                row=i, column=0, padx=(0, 12), pady=pady)
            tk.Label(grid, text=text, bg=card_bg, fg=DARK["fg"],
                     font=(FONT, 10), anchor="w").grid(
                         row=i, column=1, sticky="w", padx=(0, 14),
                         pady=pady)
            combo = DarkCombo(grid, values=[], font=(FONT, 10),
                              on_select=callback)
            combo.grid(row=i, column=2, sticky="we", pady=pady)
            setattr(self, attr, combo)

        # ---------- запуск ----------
        launch = make_card(f, title="Запуск")
        launch.card_outer.pack(fill="x")

        self.dual_state_pill = Pill(
            launch.card_head, "Не настроено", DARK["warn"], soft("warn"),
            outer_bg=card_bg)
        self.dual_state_pill.pack(side="right")

        self.dual_status_var = tk.StringVar(value="")
        self.dual_status_label = tk.Label(
            launch, textvariable=self.dual_status_var, bg=card_bg,
            fg=DARK["fg_dim"], font=(FONT, 10), justify="left",
            anchor="w", wraplength=600)
        self.dual_status_label.pack(anchor="w", fill="x", pady=(0, 12))
        self.dual_status_label.bind(
            "<Configure>",
            lambda e: self.dual_status_label.configure(
                wraplength=max(200, e.width - 4)))

        self.dual_setup_btn = HoverButton(
            launch, "Скачать и настроить", self.on_setup_dual_screen,
            kind="accent", font=(FONT, 11, "bold"), pady=10, radius=12,
            outer_bg=card_bg)
        self.dual_setup_btn.pack(fill="x", pady=(0, 10))

        play_row = tk.Frame(launch, bg=card_bg)
        play_row.pack(fill="x")
        self._dual_play_row = play_row
        self.dual_play_btn = HoverButton(
            play_row, "▶ Играть (два экрана)",
            lambda: self.on_play(dual=True), kind="accent",
            font=(FONT, 13, "bold"), pady=12, radius=12,
            outer_bg=card_bg)
        self.dual_play_btn.pack(side="left", fill="x", expand=True)

        self.dual_kill_btn = HoverButton(
            play_row, "■ Стоп", self.on_kill, kind="danger",
            font=(FONT, 12, "bold"), padx=20, radius=12,
            outer_bg=card_bg)
        self.dual_kill_btn.pack(side="left", fill="y", padx=(10, 0))
        self.dual_kill_btn.configure(state="disabled")

        dual_prog_frame = tk.Frame(launch, bg=card_bg)
        dual_prog_frame.pack(fill="x", pady=(14, 0))
        _dbox, self.dual_progress = thin_progress(dual_prog_frame)
        _dbox.pack(fill="x")

    def _on_dual_ram_scale_move(self, value):
        mb = int(round(float(value) / 512.0) * 512)
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        self._dual_ram_current_mb = mb
        self.dual_ram_value_var.set(self._fmt_gb(mb))

    def _set_dual_ram_from_mb(self, mb: int):
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        mb = int(round(mb / 512.0) * 512)
        mb = max(self.ram_min_mb, min(self.ram_max_mb, mb))
        self._dual_ram_current_mb = mb
        self.dual_ram_scale.set(mb)
        self.dual_ram_value_var.set(self._fmt_gb(mb))

    def on_open_gamepad_folder(self):
        try:
            core.open_gamepad_folder()
            self.log("Открываю папку второго клиента.")
        except core.LauncherError as e:
            messagebox.showerror("Ошибка", str(e), parent=self.root)
        except Exception as e:
            core.log_exception("on_open_gamepad_folder", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def on_delete_dual_screen_files(self):
        if self.gamepad_process and self.gamepad_process.poll() is None:
            messagebox.showwarning(
                "Игра запущена",
                "Сначала закрой второй клиент Minecraft.",
                parent=self.root)
            return
        if self._busy:
            messagebox.showinfo("Занято", "Лаунчер уже что-то делает.",
                                parent=self.root)
            return

        ok = messagebox.askyesno(
            "Удалить файлы второго клиента?",
            "Точно удалить папку второго клиента?\n\n"
            f"{core.MINECRAFT_DIR_GAMEPAD}\n\n"
            "Основной клиент не трогается. Всё скачается заново "
            "при следующей настройке.",
            icon="warning",
            parent=self.root,
        )
        if not ok:
            return

        self._busy = True
        self.set_status("Удаляю файлы второго клиента...")
        self.log("=== Удаление файлов второго клиента ===")

        logger = core.Logger(
            log_cb=self.log,
            status_cb=self.set_status,
            progress_cb=self.set_progress,
        )

        def worker():
            try:
                core.delete_gamepad_files(logger)
                self.log("Файлы второго клиента удалены.")
                self.set_status("Файлы второго клиента удалены.")
                self.root.after(0, self._refresh_dual_screen_ui)
                self.root.after(0, lambda: self.toast(
                    "Файлы второго клиента удалены", "ok"))
            except core.LauncherError as e:
                core.log_exception("delete_gamepad_files", e)
                self.log(f"ОШИБКА: {e}")
                self.set_status("Ошибка удаления.")
                self.root.after(0, lambda: messagebox.showerror(
                    "Ошибка удаления", str(e), parent=self.root))
            except Exception as e:
                core.log_exception("delete_gamepad_files_unexpected", e)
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

    def on_reinstall_dual_screen(self):
        try:
            ok = messagebox.askyesno(
                "Переустановить второй клиент?",
                "Ванильный клиент второго Minecraft будет скачан заново.\n\n"
                "Миры и настройки игры НЕ удаляются.\n\n"
                "Продолжить?",
                icon="question",
                parent=self.root,
            )
            if not ok:
                return
            self._force_dual_install = True
            self.log("Помечено: второй клиент будет переустановлен при "
                     "следующей настройке/запуске.")
            self.set_status("Второй клиент будет переустановлен.")
            self.toast("Второй клиент будет переустановлен", "info")
        except Exception as e:
            core.log_exception("on_reinstall_dual_screen", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def _refresh_dual_screen_ui(self):
        try:
            if core.is_dual_screen_ready():
                self.dual_status_var.set(
                    "Второй клиент настроен. Кнопка «Играть (два экрана)» "
                    "запустит оба клиента, окна расставятся автоматически "
                    "(Windows): при двух мониторах — по одному клиенту "
                    "на каждый, при одном — сверху и снизу.")
                self.dual_state_pill.configure(
                    text="Готово к игре", fg=DARK["ok"], bg=soft("ok"))
                self.dual_play_btn.configure(state="normal")
                try:
                    self.dual_setup_btn.pack_forget()
                except Exception:
                    pass
            else:
                self.dual_status_var.set(
                    "Второй клиент ещё не настроен. Нажми «Скачать и "
                    "настроить» — после этого можно играть. Окна "
                    "расставятся автоматически (Windows).")
                self.dual_state_pill.configure(
                    text="Не настроено", fg=DARK["warn"], bg=soft("warn"))
                self.dual_play_btn.configure(state="disabled")
                try:
                    self.dual_setup_btn.pack(
                        fill="x", pady=(0, 10), before=self._dual_play_row)
                except Exception:
                    pass
        except Exception:
            pass

    def _on_dual_main_account_change(self, nick=None):
        try:
            nick = nick or self.dual_main_combo.get()
            if not nick:
                return
            self._dual_main_account = nick
            self.settings["dual_main_account"] = nick
            core.save_settings(self.settings)
            self.log(f"Два экрана: основной клиент — {nick}")
            self._refresh_heads()
        except Exception as e:
            core.log_exception("_on_dual_main_account_change", e)

    def _on_dual_gamepad_account_change(self, nick=None):
        try:
            nick = nick or self.dual_gamepad_combo.get()
            if not nick:
                return
            self._dual_gamepad_account = nick
            self.settings["dual_gamepad_account"] = nick
            core.save_settings(self.settings)
            self.log(f"Два экрана: клиент с геймпадом — {nick}")
            self._refresh_heads()
        except Exception as e:
            core.log_exception("_on_dual_gamepad_account_change", e)

    def on_setup_dual_screen(self):
        if self._busy:
            messagebox.showinfo("Занято", "Лаунчер уже что-то делает.",
                                parent=self.root)
            return

        if not self.save_settings_from_ui():
            return

        self._busy = True
        self.dual_setup_btn.configure(state="disabled")
        self.set_status("[Два экрана] Настройка...")
        self.log("=== Настройка двух экранов ===")

        self.dual_progress_start()

        logger = core.Logger(
            log_cb=self.log,
            status_cb=self.set_status,
            progress_cb=self.set_progress,
        )

        def worker():
            try:
                gp_nick = (self._dual_gamepad_account
                           or self.settings.get("dual_gamepad_account")
                           or self.settings.get("active_account")
                           or "Player")
                setup_settings = dict(self.settings)
                setup_settings["username"] = gp_nick
                if self._force_dual_install:
                    setup_settings["_force_vanilla_install"] = True

                core.prepare_gamepad_client(setup_settings, logger)
                self._force_dual_install = False

                self.log("Второй клиент готов. Нажми «Играть "
                         "(два экрана)» на этой вкладке.")
                self.set_status("[Два экрана] Готово.")
                self.root.after(0, self.dual_progress_finish)
                self.root.after(0, lambda: self.toast(
                    "Второй клиент готов", "ok"))
            except core.LauncherError as e:
                core.log_exception("setup_dual_screen", e)
                self.log(f"ОШИБКА (два экрана): {e}")
                self.set_status("[Два экрана] Ошибка.")
                self.root.after(0, self.dual_progress_reset)
                self.root.after(0, lambda: messagebox.showerror(
                    "Ошибка (два экрана)", str(e), parent=self.root))
            except Exception as e:
                core.log_exception("setup_dual_screen_unexpected", e)
                self.log(f"НЕПРЕДВИДЕННАЯ ОШИБКА (два экрана): {e}")
                self.set_status("[Два экрана] Ошибка.")
                self.root.after(0, self.dual_progress_reset)
                self.root.after(0, lambda: messagebox.showerror(
                    "Ошибка (два экрана)",
                    f"{e}\n\nПодробности в launcher_error.log",
                    parent=self.root))
            finally:
                def _done():
                    self._busy = False
                    try:
                        self.dual_setup_btn.configure(state="normal")
                    except Exception:
                        pass
                    self._refresh_dual_screen_ui()
                self.root.after(0, _done)

        threading.Thread(target=worker, daemon=True).start()
