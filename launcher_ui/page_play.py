"""Страница «Игра»."""
from .common import *


class PlayPage:
    def _build_play_tab(self):
        f = self.tab_play
        card_bg = DARK["bg_card"]

        # ---------- справа: большая 3D-модель скина ----------
        # (пакуется первой, чтобы забрать свою ширину у левой колонки)
        skin_card = make_card(f, pad=16)
        skin_card.card_outer.configure(width=SKIN_COL_W)
        skin_card.card_outer.pack_propagate(False)
        skin_card.card_outer.pack(side="right", fill="y", padx=(GAP, 0))

        pill = Pill(skin_card, "Готов к запуску", DARK["accent"],
                    DARK["accent_soft"], outer_bg=card_bg)
        pill.pack(pady=(0, 8))
        self.hero_pill = pill

        self._build_skin3d(skin_card)

        self.play_skin_nick = tk.Label(
            skin_card, text="", bg=card_bg, fg=DARK["fg"],
            font=(FONT, 12, "bold"))
        self.play_skin_nick.pack(pady=(8, 0))
        self.play_skin_time = tk.Label(
            skin_card, text="", bg=card_bg, fg=DARK["fg_dim"],
            font=(FONT, 9))
        self.play_skin_time.pack(pady=(2, 0))

        # ---------- слева: заголовок, запуск, журнал ----------
        left = tk.Frame(f, bg=DARK["bg"])
        left.pack(side="left", fill="both", expand=True)

        page_header(
            left, "Игра",
            f"Minecraft {core.VERSION}  ·  NeoForge  ·  AutoModpack"
        ).pack(anchor="w", pady=(0, GAP))

        # ---------- запуск: аккаунт, кнопки, прогресс ----------
        card = make_card(left, title="Запуск")
        card.card_outer.pack(fill="x", pady=(0, GAP))

        section_label(card, "Аккаунт").pack(anchor="w")

        account_row = tk.Frame(card, bg=card_bg)
        account_row.pack(fill="x", pady=(6, 14))

        self.account_combo = DarkCombo(
            account_row, values=[], font=(FONT, 11),
            on_select=self._on_account_combo_change,
        )
        self.account_combo.pack(side="left", fill="x", expand=True)

        add_btn = HoverButton(account_row, "+", self._goto_accounts_tab,
                              kind="ghost", font=(FONT, 12, "bold"),
                              padx=14, outer_bg=card_bg)
        add_btn.pack(side="left", fill="y", padx=(8, 0))

        btn_row = tk.Frame(card, bg=card_bg)
        btn_row.pack(fill="x")

        self.play_btn = HoverButton(
            btn_row, "▶ Играть", self.on_play, kind="accent",
            font=(FONT, 13, "bold"), pady=12, radius=12,
            outer_bg=card_bg)
        self.play_btn.pack(side="left", fill="x", expand=True)

        self.kill_btn = HoverButton(
            btn_row, "■ Стоп", self.on_kill, kind="danger",
            font=(FONT, 12, "bold"), padx=20, radius=12,
            outer_bg=card_bg)
        self.kill_btn.pack(side="left", fill="y", padx=(10, 0))
        self.kill_btn.configure(state="disabled")

        prog_row = tk.Frame(card, bg=card_bg)
        prog_row.pack(fill="x", pady=(16, 0))
        _pbox, self.progress = thin_progress(prog_row)
        _pbox.pack(side="left", fill="x", expand=True)

        self.progress_label = tk.Label(
            prog_row, text="0%", width=5, anchor="e",
            bg=card_bg, fg=DARK["fg_dim"], font=(FONT, 9, "bold"),
        )
        self.progress_label.pack(side="left", padx=(8, 0))

        # ---------- журнал ----------
        log_card = make_card(left, title="Журнал")
        log_card.card_outer.pack(fill="both", expand=True)

        bottom = tk.Frame(log_card, bg=card_bg)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))

        log_body = tk.Frame(log_card, bg=card_bg)
        log_body.pack(side="top", fill="both", expand=True)

        self.log_text = tk.Text(
            log_body, wrap="word", height=2,
            bg=DARK["bg_input"], fg=DARK["fg"],
            insertbackground=DARK["fg"],
            selectbackground=DARK["accent"], selectforeground="#ffffff",
            relief="flat", borderwidth=0, font=("Consolas", 9),
            padx=12, pady=10, highlightthickness=0,
        )
        self.log_text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(log_body, command=self.log_text.yview)
        sb.pack(side="right", fill="y", padx=(6, 0))
        self.log_text.configure(yscrollcommand=sb.set, state="disabled")

        # кнопка первой: в узком окне подсказка ужмётся, а не кнопка
        HoverButton(bottom, "Очистить", self.clear_log, kind="ghost",
                    font=(FONT, 9), padx=12, pady=4,
                    outer_bg=card_bg).pack(side="right")
        hotkeys = tk.Label(bottom, text="Ctrl+Enter — играть  •  Esc — стоп",
                           bg=card_bg, fg=DARK["fg_dim"], font=(FONT, 8))
        hotkeys.pack(side="left")

        def _fit_hotkeys(e):
            # в узком окне подсказка сокращается, а не налезает на кнопку
            hotkeys.configure(
                text="Ctrl+Enter — играть  •  Esc — стоп" if e.width >= 330
                else "Ctrl+Enter  •  Esc")
        bottom.bind("<Configure>", _fit_hotkeys)
