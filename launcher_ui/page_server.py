"""Страницы «Сервер» (состояние) и «Новости» — две отдельные вкладки меню."""
from .common import *
from . import server_status as srv

SRV_REFRESH_SEC = 30        # как часто обновлять состояние, пока вкладка открыта
SRV_NEWS_REFRESH_SEC = 300  # как часто перечитывать новости
SRV_TICK_MS = 700           # как часто таймер проверяет, открыта ли вкладка


def _srv_ping_color(ms):
    if ms < 80:
        return DARK["ok"]
    if ms < 200:
        return DARK["warn"]
    return DARK["danger"]


class ServerPage:
    # ================= СБОРКА ВКЛАДОК =================
    def _build_server_tab(self):
        """Вкладка «Сервер»: состояние, пинг и игроки."""
        f = self.tab_server

        self._srv_checking = False
        self._srv_has_result = False
        self._srv_last = 0.0
        self._srv_was_visible = False

        page_header(f, "Сервер", "Состояние сервера, пинг и игроки"
                    ).pack(anchor="w", pady=(0, GAP))

        self._build_srv_status(f)

        # Само обновление запускает таймер: он следит, открыта ли вкладка.
        # Один таймер обслуживает обе вкладки — «Сервер» и «Новости».
        self.root.after(SRV_TICK_MS, self._srv_tick)

    def _build_news_tab(self):
        """Вкладка «Новости»: записи из news.json."""
        f = self.tab_news

        self._srv_news_checking = False
        self._srv_news_loaded = False
        self._srv_news_last = 0.0

        page_header(f, "Новости", "Что нового на сервере MCMT"
                    ).pack(anchor="w", pady=(0, GAP))

        self._build_srv_news(f)
        # пока таймер не начал загрузку, вместо пустого поля — подпись
        self._srv_news_render([], loading=True)

    def _srv_tick(self):
        try:
            now = time.time()

            vis = bool(self.tab_server.winfo_viewable())
            if vis and not self._srv_checking:
                age = now - self._srv_last
                # обновляем по таймеру, а при возврате на вкладку — если
                # данные уже не совсем свежие
                if age > SRV_REFRESH_SEC or (not self._srv_was_visible
                                             and age > 8):
                    self._srv_refresh(manual=False)
            self._srv_was_visible = vis

            # новости: первая загрузка — сразу при открытии вкладки
            # (_srv_news_last = 0), дальше — раз в SRV_NEWS_REFRESH_SEC
            news_vis = bool(self.tab_news.winfo_viewable())
            if (news_vis and not self._srv_news_checking
                    and now - self._srv_news_last > SRV_NEWS_REFRESH_SEC):
                self._srv_load_news()
        except Exception as e:
            core.log_exception("_srv_tick", e)
        try:
            self.root.after(SRV_TICK_MS, self._srv_tick)
        except Exception:
            pass

    # ================= ВКЛАДКА «СЕРВЕР» =================
    def _build_srv_status(self, page):
        card = make_card(page)
        card.card_outer.pack(fill="x")
        bg = DARK["bg_card"]

        top = tk.Frame(card, bg=bg)
        top.pack(fill="x")
        names = tk.Frame(top, bg=bg)
        names.pack(side="left")
        tk.Label(names, text="Сервер MCMT", bg=bg, fg=DARK["fg"],
                 font=(FONT, 14, "bold"), anchor="w").pack(anchor="w")
        addrs = tk.Frame(names, bg=bg)
        addrs.pack(anchor="w", pady=(4, 0))
        self._srv_addr_row(addrs, "Основной адрес", srv.SERVER_MAIN)
        self._srv_addr_row(addrs, "Резервный адрес", srv.SERVER_BACKUP)
        self._srv_pill = Pill(top, "Проверяю…", DARK["fg_dim"],
                              DARK["bg_input"], outer_bg=bg)
        self._srv_pill.pack(side="right", anchor="n")

        tiles = tk.Frame(card, bg=bg)
        tiles.pack(fill="x", pady=(18, 0))
        self._srv_ping_val = self._srv_tile(tiles, "ПИНГ", first=True)
        self._srv_players_val = self._srv_tile(tiles, "ИГРОКИ", first=False)

        # Пустые «ячейки» держат порядок: подпись можно показать и скрыть,
        # а её место в карточке не меняется.
        self._srv_msg = self._srv_slot(card, fg=DARK["fg"])
        self._srv_who = self._srv_slot(card, fg=DARK["fg"])
        self._srv_ver = self._srv_slot(card, fg=DARK["fg_dim"],
                                       font=(FONT, 9))

        divider(card, pady=(18, 12))
        foot = tk.Frame(card, bg=bg)
        foot.pack(fill="x")
        self._srv_checked = tk.Label(foot, text="", bg=bg, fg=DARK["fg_dim"],
                                     font=(FONT, 9))
        self._srv_checked.pack(side="left")
        self._srv_refresh_btn = HoverButton(
            foot, "⟳  Обновить", self._srv_refresh, kind="ghost",
            font=(FONT, 10), padx=14, pady=6, outer_bg=bg)
        self._srv_refresh_btn.pack(side="right")

    def _srv_addr_row(self, parent, caption, addr):
        """Строка «подпись: адрес»; клик по адресу копирует его в буфер."""
        bg = DARK["bg_card"]
        text = srv.fmt_addr(addr)
        row = tk.Frame(parent, bg=bg)
        row.pack(anchor="w")
        tk.Label(row, text=f"{caption}:  ", bg=bg, fg=DARK["fg_dim"],
                 font=(FONT, 9), anchor="w").pack(side="left")
        lb = tk.Label(row, text=text, bg=bg, fg=DARK["fg_dim"],
                      font=(FONT, 9), cursor="hand2", anchor="w")
        lb.pack(side="left")
        lb.bind("<Enter>", lambda e: _safe(lb.configure, fg=DARK["accent"]))
        lb.bind("<Leave>", lambda e: _safe(lb.configure, fg=DARK["fg_dim"]))
        lb.bind("<Button-1>", lambda e: self._srv_copy_addr(text))

    def _srv_copy_addr(self, text):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.toast(f"Адрес скопирован: {text}", "ok")
        except Exception as e:
            core.log_exception("_srv_copy_addr", e)
            self.toast("Не удалось скопировать адрес", "error")

    def _srv_tile(self, parent, caption, first):
        """Плитка со значением; возвращает подпись со значением."""
        bg = DARK["bg_input"]
        tile = RoundCard(parent, fill=bg, radius=12,
                         outer_bg=DARK["bg_card"])
        tile.pack(side="left", fill="x", expand=True,
                  padx=(0 if first else GAP, 0))
        box = tk.Frame(tile.inner, bg=bg)
        box.pack(fill="both", expand=True, padx=16, pady=12)
        tk.Label(box, text=caption, bg=bg, fg=DARK["fg_dim"],
                 font=(FONT, 8, "bold"), anchor="w").pack(fill="x")
        val = tk.Label(box, text="—", bg=bg, fg=DARK["fg"],
                       font=(FONT, 20, "bold"), anchor="w")
        val.pack(fill="x", pady=(2, 0))
        return val

    def _srv_slot(self, parent, fg, font=None):
        """Подпись, которую можно показать и спрятать (см. _srv_show)."""
        bg = DARK["bg_card"]
        box = tk.Frame(parent, bg=bg)
        box.pack(fill="x")
        lb = tk.Label(box, text="", bg=bg, fg=fg, font=font or (FONT, 10),
                      justify="left", anchor="w", wraplength=420)
        lb.bind("<Configure>",
                lambda e, l=lb: l.configure(
                    wraplength=max(200, e.width - 4)))
        return lb

    @staticmethod
    def _srv_show(label, text, fg=None):
        if text:
            kw = {"text": text}
            if fg:
                kw["fg"] = fg
            label.configure(**kw)
            label.pack(fill="x", pady=(12, 0))
        else:
            label.pack_forget()

    def _srv_refresh(self, manual=True):
        if self._srv_checking:
            return
        self._srv_checking = True
        self._srv_last = time.time()
        # «Проверяю…» показываем при первой проверке и при нажатии кнопки;
        # фоновое обновление не мигает, а просто подменяет данные.
        if manual or not self._srv_has_result:
            self._srv_pill.configure(text="Проверяю…", fg=DARK["fg_dim"],
                                     bg=DARK["bg_input"])
        try:
            self._srv_refresh_btn.configure(state="disabled")
        except Exception:
            pass

        def worker():
            try:
                res = srv.check_status()
            except Exception as e:
                core.log_exception("srv_check_status", e)
                res = {"state": "error", "info": None,
                       "errors": {"all": str(e)}}
            # из потока нельзя трогать интерфейс — отдаём результат через
            # очередь, которую разбирает главный поток
            self._skin_queue.put(lambda: self._srv_apply(res))

        threading.Thread(target=worker, daemon=True).start()

    def _srv_apply(self, res):
        self._srv_checking = False
        self._srv_has_result = True
        self._srv_last = time.time()
        try:
            self._srv_refresh_btn.configure(state="normal")
            self._srv_checked.configure(
                text="Проверено в " + time.strftime("%H:%M:%S"))

            state = res.get("state")
            info = res.get("info")

            if state == "online":
                self._srv_pill.configure(text="Онлайн", fg=DARK["ok"],
                                         bg=soft("ok"))
                self._srv_show(self._srv_msg, "")
            elif state == "no_zerotier":
                self._srv_pill.configure(text="Нет ZeroTier",
                                         fg=DARK["warn"], bg=soft("warn"))
                self._srv_show(
                    self._srv_msg,
                    "У вас не установлен ZeroTier.\n"
                    "Установи ZeroTier и подключись к сети сервера — тогда "
                    "заработает основной адрес. Пинг и игроки ниже получены "
                    "через резервный адрес.",
                    DARK["warn"])
            elif state == "offline":
                self._srv_pill.configure(text="Оффлайн", fg=DARK["danger"],
                                         bg=soft("danger"))
                self._srv_show(
                    self._srv_msg,
                    "Сервер оффлайн: не отвечает ни основной, ни резервный "
                    "адрес.", DARK["danger"])
            else:
                self._srv_pill.configure(text="Ошибка", fg=DARK["danger"],
                                         bg=soft("danger"))
                why = "; ".join((res.get("errors") or {}).values())
                self._srv_show(
                    self._srv_msg,
                    "Не удалось проверить сервер" + (f": {why}" if why
                                                     else "."),
                    DARK["danger"])

            if info:
                ms = int(info["ping_ms"])
                self._srv_ping_val.configure(text=f"{ms} мс",
                                             fg=_srv_ping_color(ms))
                online, maxp = int(info["online"]), int(info["max"])
                self._srv_players_val.configure(
                    text=f"{online} / {maxp}" if maxp else str(online),
                    fg=DARK["fg"])

                names = list(info.get("players") or [])
                if names:
                    text = "Сейчас на сервере: " + ", ".join(names)
                    extra = online - len(names)
                    if extra > 0:
                        text += f" и ещё {extra}"
                elif online == 0:
                    text = "Сейчас на сервере никого нет."
                else:
                    text = ""
                self._srv_show(self._srv_who, text)
                ver = info.get("version") or ""
                self._srv_show(self._srv_ver,
                               f"Версия сервера: {ver}" if ver else "")
            else:
                self._srv_ping_val.configure(text="—", fg=DARK["fg"])
                self._srv_players_val.configure(text="—",
                                                fg=DARK["fg"])
                self._srv_show(self._srv_who, "")
                self._srv_show(self._srv_ver, "")
        except Exception as e:
            core.log_exception("_srv_apply", e)

    # ================= ВКЛАДКА «НОВОСТИ» =================
    def _build_srv_news(self, page):
        card = make_card(page)
        card.card_outer.pack(fill="both", expand=True)
        bg = DARK["bg_card"]

        head = tk.Frame(card, bg=bg)
        head.pack(fill="x", pady=(0, 12))
        tk.Label(head, text="Обновляются автоматически", bg=bg,
                 fg=DARK["fg_dim"], font=(FONT, 9)).pack(side="left")
        HoverButton(head, "⟳  Обновить", self._srv_load_news,
                    kind="ghost", font=(FONT, 10), padx=14, pady=6,
                    outer_bg=bg).pack(side="right")

        body = tk.Frame(card, bg=bg)
        body.pack(fill="both", expand=True)
        t = tk.Text(
            body, wrap="word", height=2,
            bg=DARK["bg_input"], fg=DARK["fg"],
            selectbackground=DARK["accent"], selectforeground="#ffffff",
            relief="flat", borderwidth=0, highlightthickness=0,
            font=(FONT, 10), padx=16, pady=12, cursor="arrow",
            state="disabled")
        t.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(body, command=t.yview)
        sb.pack(side="right", fill="y", padx=(6, 0))
        t.configure(yscrollcommand=sb.set)

        t.tag_configure("date", foreground=DARK["accent"],
                        font=(FONT, 9, "bold"))
        t.tag_configure("title", foreground=DARK["fg"],
                        font=(FONT, 13, "bold"), spacing1=2, spacing3=4)
        t.tag_configure("body", foreground=DARK["fg"], font=(FONT, 10))
        t.tag_configure("dim", foreground=DARK["fg_dim"], font=(FONT, 9))
        t.tag_configure("gap", font=(FONT, 10), spacing1=6, spacing3=10)
        self._srv_news_text = t

    def _srv_news_render(self, items, from_cache=False, err=None,
                         loading=False):
        t = self._srv_news_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        if loading:
            t.insert("end", "Загружаю новости…\n", "dim")
        elif not items:
            t.insert("end", "Новостей пока нет.\n", "title")
            if err:
                t.insert("end", f"Не удалось загрузить новости: {err}\n",
                         "dim")
        else:
            for i, it in enumerate(items):
                if it.get("date"):
                    t.insert("end", it["date"] + "\n", "date")
                if it.get("title"):
                    t.insert("end", it["title"] + "\n", "title")
                if it.get("text"):
                    t.insert("end", it["text"] + "\n", "body")
                if i < len(items) - 1:
                    t.insert("end", "\n", "gap")
            if from_cache:
                t.insert("end", "\nНет связи — показаны сохранённые "
                                "новости.\n", "dim")
        t.configure(state="disabled")
        t.yview_moveto(0)

    def _srv_load_news(self):
        if self._srv_news_checking:
            return
        self._srv_news_checking = True
        self._srv_news_last = time.time()
        if not self._srv_news_loaded:
            self._srv_news_render([], loading=True)

        def worker():
            try:
                items, from_cache, err = srv.fetch_news()
            except Exception as e:
                core.log_exception("srv_fetch_news", e)
                items, from_cache, err = [], False, str(e)

            def apply():
                self._srv_news_checking = False
                self._srv_news_loaded = True
                self._srv_news_last = time.time()
                try:
                    self._srv_news_render(items, from_cache, err)
                except Exception as e:
                    core.log_exception("_srv_news_render", e)

            self._skin_queue.put(apply)

        threading.Thread(target=worker, daemon=True).start()