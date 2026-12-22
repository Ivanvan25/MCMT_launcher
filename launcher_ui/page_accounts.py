"""Страница «Аккаунты» и время в игре."""
from .common import *


class AccountsPage:
    def _build_accounts_tab(self):
        f = self.tab_accounts
        card_bg = DARK["bg_card"]

        page_header(f, "Аккаунты",
                    "Двойной клик по нику — сделать его активным."
                    ).pack(anchor="w", pady=(0, GAP))

        body = tk.Frame(f, bg=DARK["bg"])
        body.pack(fill="both", expand=True)

        # справа — скин (той же ширины, что и на странице «Игра»),
        # слева — список и добавление ника
        skin_card = make_card(body, title="Скин", pad=16)
        skin_card.card_outer.configure(width=SKIN_COL_W)
        skin_card.card_outer.pack_propagate(False)
        skin_card.card_outer.pack(side="right", fill="y", padx=(GAP, 0))
        self._build_skin_panel(skin_card)

        card = make_card(body, title="Ники")
        card.card_outer.pack(side="left", fill="both", expand=True)

        # --- список ---
        list_frame = tk.Frame(card, bg=card_bg)
        list_frame.pack(fill="both", expand=True)

        self.accounts_listbox = AccountList(list_frame, height=120)
        self.accounts_listbox.pack(side="left", fill="both", expand=True)
        self.accounts_listbox.configure(yscrollincrement=52)
        self.accounts_listbox.bind("<Double-Button-1>",
                                   lambda e: self.on_set_active_account())
        self.accounts_listbox.bind("<<ListboxSelect>>",
                                   lambda e: self._update_skin_panel())

        # --- кнопки под списком ---
        actions = tk.Frame(card, bg=card_bg)
        actions.pack(fill="x", pady=(12, 0))
        HoverButton(actions, "★  Сделать активным",
                    self.on_set_active_account, kind="accent",
                    outer_bg=card_bg
                    ).pack(side="left", fill="x", expand=True)
        HoverButton(actions, "Удалить", self.on_delete_account,
                    kind="danger", padx=14, outer_bg=card_bg
                    ).pack(side="left", padx=(8, 0))

        divider(card, pady=(16, 14))

        # --- добавление ---
        section_label(card, "Новый ник").pack(anchor="w")

        row = tk.Frame(card, bg=card_bg)
        row.pack(fill="x", pady=(6, 0))

        self.new_account_var = tk.StringVar()
        # кнопка первой: в узком окне поле ввода ужмётся, а не она
        HoverButton(row, "Добавить", self.on_add_account,
                    kind="accent", padx=14, outer_bg=card_bg
                    ).pack(side="right", fill="y")
        entry = ttk.Entry(row, textvariable=self.new_account_var,
                          font=(FONT, 10))
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry.bind("<Return>", lambda e: self.on_add_account())
        self.new_account_entry = entry

        hint = tk.Label(card,
                        text="Латиница, цифры и «_», 3–16 символов.",
                        bg=card_bg, fg=DARK["fg_dim"], font=(FONT, 9),
                        justify="left", anchor="w", wraplength=260)
        hint.pack(fill="x", pady=(8, 0))
        hint.bind("<Configure>",
                  lambda e: hint.configure(wraplength=max(120, e.width - 4)))

    def _refresh_accounts_ui(self):
        accounts = list(self.settings.get("accounts") or [])
        active = self.settings.get("active_account") or ""

        self._rebuild_accounts_listbox()
        self._update_nav_chip()

        self.account_combo.configure_values(accounts)
        if active and active in accounts:
            self.account_combo.set(active)
        elif accounts:
            self.account_combo.set(accounts[0])
        else:
            self.account_combo.set("")

        self.dual_main_combo.configure_values(accounts)
        self.dual_gamepad_combo.configure_values(accounts)

        main_nick = self._dual_main_account
        if not main_nick or main_nick not in accounts:
            main_nick = active or (accounts[0] if accounts else "")
            self._dual_main_account = main_nick
        self.dual_main_combo.set(main_nick)

        gp_nick = self._dual_gamepad_account
        if not gp_nick or gp_nick not in accounts:
            gp_nick = active or (accounts[0] if accounts else "")
            self._dual_gamepad_account = gp_nick
        self.dual_gamepad_combo.set(gp_nick)

        self._refresh_heads()
        self._update_skin_panel()

    # ---------- список аккаунтов с временем игры ----------
    def _rebuild_accounts_listbox(self):
        accounts = list(self.settings.get("accounts") or [])
        active = self.settings.get("active_account") or ""

        selected = None
        try:
            sel = self.accounts_listbox.curselection()
            if sel and sel[0] < len(accounts):
                selected = accounts[sel[0]]
        except Exception:
            selected = None

        self.accounts_listbox.delete(0, "end")
        for nick in accounts:
            sec = self._playtime_of(nick)
            sub = core.format_playtime(sec) if sec >= 60 else ""
            self.accounts_listbox.insert("end", nick,
                                         active=(nick == active), sub=sub)

        if selected in accounts:
            self.accounts_listbox.selection_set(accounts.index(selected))

    # ---------- время в игре ----------
    def _track_playtime(self, proc, nick):
        """Считает время работы процесса игры и пишет его аккаунту."""
        nick = str(nick or "").strip()
        if not nick or proc is None:
            return

        def run():
            last = time.time()
            try:
                while True:
                    try:
                        proc.wait(timeout=60)
                        finished = True
                    except subprocess.TimeoutExpired:
                        finished = False
                    now = time.time()
                    self._add_playtime(nick, now - last)
                    last = now
                    if finished:
                        break
            except Exception as e:
                core.log_exception("_track_playtime", e)

        threading.Thread(target=run, daemon=True).start()

    def _add_playtime(self, nick, seconds):
        if seconds <= 0:
            return
        key = core.playtime_key(nick)
        if not key:
            return
        # Сохраняем под замком: два клиента (режим «Два экрана») пишут
        # из разных потоков, и старый снимок не должен затереть новый.
        with self._playtime_lock:
            self.playtime[key] = (
                float(self.playtime.get(key, 0) or 0) + float(seconds))
            try:
                core.save_playtime(dict(self.playtime))
            except Exception:
                pass
        try:
            self.root.after(0, self._refresh_playtime_ui)
        except Exception:
            pass

    def _playtime_of(self, nick) -> float:
        try:
            return float(
                self.playtime.get(core.playtime_key(nick), 0) or 0)
        except Exception:
            return 0.0

    def _refresh_playtime_ui(self):
        try:
            self._rebuild_accounts_listbox()
            self._update_skin_panel()
        except Exception as e:
            core.log_exception("_refresh_playtime_ui", e)

    def _on_account_combo_change(self, nick=None):
        try:
            nick = nick or self.account_combo.get()
            if not nick:
                return
            self.settings["active_account"] = nick
            core.save_settings(self.settings)
            self._refresh_accounts_ui()
            self.log(f"Активный аккаунт: {nick}")
        except Exception as e:
            core.log_exception("_on_account_combo_change", e)

    def _goto_accounts_tab(self):
        try:
            self.tabbar.select("accounts")
        except Exception:
            pass

    def on_add_account(self):
        try:
            nick = self.new_account_var.get().strip()
            if not nick:
                messagebox.showwarning("Аккаунт", "Введи ник.",
                                       parent=self.root)
                return
            if not NICK_RE.fullmatch(nick):
                messagebox.showwarning(
                    "Аккаунт",
                    "Ник должен содержать только латинские буквы, "
                    "цифры и «_», длиной от 3 до 16 символов.",
                    parent=self.root)
                return

            accounts = list(self.settings.get("accounts") or [])
            if nick in accounts:
                messagebox.showinfo("Аккаунт", "Такой аккаунт уже есть.",
                                    parent=self.root)
                return

            accounts.append(nick)
            self.settings["accounts"] = accounts
            if not self.settings.get("active_account"):
                self.settings["active_account"] = nick

            self.new_account_var.set("")
            core.save_settings(self.settings)
            self._refresh_accounts_ui()
            self.log(f"Аккаунт добавлен: {nick}")
            self.toast(f"Аккаунт добавлен: {nick}", "ok")
            self._focus_new_account_entry()
        except Exception as e:
            core.log_exception("on_add_account", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def prompt_first_run_nicks(self):
        """Если аккаунтов нет (первый запуск) — просит ввести ники."""
        try:
            if self.settings.get("accounts"):
                return
            nicks = NicknamesDialog(self.root).show()
            if not nicks:
                self.set_status(
                    "Добавь ник на вкладке «Аккаунты», чтобы играть.")
                return

            self.settings["accounts"] = list(nicks)
            self.settings["active_account"] = nicks[0]
            self.settings["username"] = nicks[0]
            if len(nicks) > 1:
                # для режима «Два экрана»: основной — первый, геймпад — второй
                self._dual_main_account = nicks[0]
                self._dual_gamepad_account = nicks[1]
                self.settings["dual_main_account"] = nicks[0]
                self.settings["dual_gamepad_account"] = nicks[1]
            core.save_settings(self.settings)
            self._refresh_accounts_ui()
            self.log("Добавлены аккаунты: " + ", ".join(nicks))
            self.toast(
                f"Привет, {nicks[0]}!" if len(nicks) == 1
                else f"Добавлено ников: {len(nicks)}", "ok")
        except Exception as e:
            core.log_exception("prompt_first_run_nicks", e)

    def _focus_new_account_entry(self):
        """Возвращает курсор в поле ника — можно сразу вводить следующий."""
        def _do():
            try:
                if self.root.focus_displayof() is None:
                    self.root.focus_force()
                self.new_account_entry.focus_set()
            except Exception:
                pass
        self.root.after(120, _do)

    def on_set_active_account(self):
        try:
            sel = self.accounts_listbox.curselection()
            if not sel:
                messagebox.showinfo("Аккаунт",
                                    "Выбери аккаунт в списке.",
                                    parent=self.root)
                return
            accounts = list(self.settings.get("accounts") or [])
            nick = accounts[sel[0]]
            self.settings["active_account"] = nick
            core.save_settings(self.settings)
            self._refresh_accounts_ui()
            self.log(f"Активный аккаунт: {nick}")
        except Exception as e:
            core.log_exception("on_set_active_account", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)

    def on_delete_account(self):
        try:
            sel = self.accounts_listbox.curselection()
            if not sel:
                messagebox.showinfo("Аккаунт",
                                    "Выбери аккаунт в списке.",
                                    parent=self.root)
                return
            accounts = list(self.settings.get("accounts") or [])
            nick = accounts[sel[0]]
            if not messagebox.askyesno("Удалить",
                                       f"Удалить аккаунт «{nick}»?",
                                       parent=self.root):
                return

            accounts.remove(nick)
            self.settings["accounts"] = accounts

            if self.settings.get("active_account") == nick:
                self.settings["active_account"] = (
                    accounts[0] if accounts else "")

            core.save_settings(self.settings)
            self._refresh_accounts_ui()
            self.log(f"Аккаунт удалён: {nick}")
        except Exception as e:
            core.log_exception("on_delete_account", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)
