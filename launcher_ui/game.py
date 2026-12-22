"""Запуск и слежение за игрой."""
from .common import *


class GameMixin:
    def set_play_state(self, state: str):
        try:
            if state == "idle":
                self.play_btn.configure(text="▶ Играть", state="normal")
            elif state == "loading":
                self.play_btn.configure(text="⏳ Подготовка...",
                                        state="disabled")
            elif state == "error":
                self.play_btn.configure(text="⚠ Ошибка", state="normal")
                self.root.after(2000,
                                lambda: self.set_play_state("idle"))
        except Exception:
            pass

    def _game_running(self) -> bool:
        try:
            return bool(self.game_process
                        and self.game_process.poll() is None)
        except Exception:
            return False

    def _hide_for_game(self):
        """
        На время игры лаунчер сворачивается на панель задач (а не
        пропадает совсем): кнопка остаётся, по ней его можно вернуть.
        """
        try:
            # к моменту вызова игра могла уже закрыться — не сворачиваем
            if not self._game_running():
                return
            self._hidden_for_game = True
            self.titlebar._minimize()
        except Exception as e:
            self._hidden_for_game = False
            core.log_exception("_hide_for_game", e)

    def _show_after_game(self):
        """После игры возвращает лаунчер, если он всё ещё свёрнут."""
        try:
            if not self._hidden_for_game:
                return
            self._hidden_for_game = False
            if self.root.state() in ("iconic", "withdrawn"):
                # <Map> вернёт окно без рамки и кнопку на панели задач
                self.root.deiconify()
            # геометрию возвращаем после того, как окно «переоденется»
            self.root.after(300, self._reapply_geometry)
        except Exception as e:
            core.log_exception("_show_after_game", e)

    def _apply_auto_connect(self, run_settings):
        """
        Автоподключение к серверу (галочка в настройках, по умолчанию
        выключена): добавляет к аргументам игры --quickPlayMultiplayer
        с адресом сервера. Адрес выбирается по состоянию сервера:
        основной (ZeroTier), если он отвечает, иначе резервный. Если сервер
        не отвечает — игра запускается как обычно, в главное меню.
        Касается только основного клиента. Вызывается из фонового потока.
        """
        try:
            if not run_settings.get("auto_connect"):
                return

            from . import server_status as srv

            self.set_status("Проверяю сервер для автоподключения...")
            self.log("Автоподключение: проверяю сервер...")
            res = srv.check_status()
            state = res.get("state")
            if state == "online":
                addr = srv.fmt_addr(srv.SERVER_MAIN)
            elif state == "no_zerotier":
                addr = srv.fmt_addr(srv.SERVER_BACKUP)
            else:
                addr = ""

            if not addr:
                self.log("Автоподключение: сервер не отвечает — "
                         "запускаю без него.")
                return

            args = list(run_settings.get("game_arguments") or [])
            if "--quickPlayMultiplayer" not in args:
                args += ["--quickPlayMultiplayer", addr]
            run_settings["game_arguments"] = args
            self.log(f"Автоподключение: игра зайдёт на {addr}.")
        except Exception as e:
            core.log_exception("_apply_auto_connect", e)
            self.log(f"Автоподключение пропущено: {e}")

    def _append_game_arguments(self, command, run_settings):
        """
        Дописывает аргументы игры (game_arguments, в том числе
        --quickPlayMultiplayer от автоподключения) в конец готовой команды.

        minecraft-launcher-lib не знает ключа options["gameArguments"] и
        молча его отбрасывает, поэтому в команду эти аргументы сами не
        попадают — добавляем их вручную. Они идут после главного класса,
        то есть уже как аргументы самой игры.
        """
        try:
            extra = [str(a) for a in (run_settings.get("game_arguments")
                                      or []) if str(a) != ""]
            if not extra:
                return command
            command = list(command)
            # не дублируем то, что уже есть в команде (например, флаг,
            # который библиотека добавила сама)
            i = 0
            to_add = []
            while i < len(extra):
                a = extra[i]
                takes_value = (a.startswith("--") and i + 1 < len(extra)
                               and not extra[i + 1].startswith("--"))
                chunk = extra[i:i + 2] if takes_value else [a]
                if not (a.startswith("--") and a in command):
                    to_add.extend(chunk)
                i += len(chunk)
            if not to_add:
                return command
            command.extend(to_add)
            self.log("Аргументы игры добавлены в команду запуска: "
                     + " ".join(to_add))
            return command
        except Exception as e:
            core.log_exception("_append_game_arguments", e)
            self.log(f"Не удалось добавить аргументы игры: {e}")
            return command

    def on_play(self, dual: bool = False):
        try:
            if self._busy:
                return
            if self.game_process and self.game_process.poll() is None:
                messagebox.showinfo("Уже запущено", "Игра уже запущена.",
                                    parent=self.root)
                return

            if dual:
                main_nick = (self.dual_main_combo.get()
                             or self.settings.get("active_account")
                             or "")
                gp_nick = (self.dual_gamepad_combo.get() or main_nick)
                if not main_nick or not gp_nick:
                    messagebox.showwarning(
                        "Два экрана",
                        "Выбери ники для обоих клиентов на вкладке "
                        "«Два экрана».", parent=self.root)
                    return
                if main_nick == gp_nick:
                    messagebox.showwarning(
                        "Два экрана",
                        "Ники клиентов совпадают. Выбери разные ники, "
                        "иначе два клиента не смогут работать "
                        "одновременно.", parent=self.root)
                    return
                if not core.is_dual_screen_ready():
                    messagebox.showwarning(
                        "Второй клиент не настроен",
                        "Сначала нажми «Скачать и настроить» "
                        "на этой вкладке.", parent=self.root)
                    return
                self._dual_main_account = main_nick
                self._dual_gamepad_account = gp_nick
                username = main_nick
            else:
                username = self.settings.get("active_account") or ""
                if not username:
                    messagebox.showwarning(
                        "Нет аккаунта",
                        "Сначала добавь аккаунт на вкладке «Аккаунты».",
                        parent=self.root)
                    self._goto_accounts_tab()
                    return

            if not self.save_settings_from_ui():
                return

            self.settings["username"] = username

            self._busy = True
            self._dual_mode = bool(dual)
            self.set_play_state("loading")
            self.dual_play_btn.configure(state="disabled")
            self.kill_btn.configure(state="disabled")
            self.dual_kill_btn.configure(state="disabled")
            self.titlebar.set_game_state("loading")

            if dual:
                self.set_status(
                    f"Подготовка (два экрана: {self._dual_main_account} / "
                    f"{self._dual_gamepad_account})...")
                self.log(
                    f"=== Запуск (два экрана): "
                    f"основной={self._dual_main_account}, "
                    f"геймпад={self._dual_gamepad_account} ===")
                self.progress_start()
                self.dual_progress_start()
            else:
                self.set_status("Подготовка (обычный)...")
                self.log(f"=== Запуск для {username} (обычный) ===")
                self.progress_start()

            logger = core.Logger(
                log_cb=self.log,
                status_cb=self.set_status,
                progress_cb=self.set_progress,
            )

            run_settings = dict(self.settings)
            if self._force_vanilla_install:
                run_settings["_force_vanilla_install"] = True
            if dual:
                run_settings["fullscreen"] = False

            def worker():
                try:
                    # автоподключение к серверу (если включено в настройках)
                    self._apply_auto_connect(run_settings)
                    command, mc_dir = core.prepare_and_launch(
                        run_settings, logger)
                    # аргументы игры библиотека сама не добавляет
                    command = self._append_game_arguments(
                        command, run_settings)
                    self._force_vanilla_install = False
                    # пресет графики вписываем в options.txt до старта игры
                    self._apply_graphics_preset(mc_dir)
                    self.log("Запускаю Minecraft...")
                    self.progress_finish()
                    if self._dual_mode:
                        self.dual_progress_finish()
                    self.root.after(
                        120, lambda: self._popen_game(command, mc_dir))
                except core.LauncherError as e:
                    core.log_exception("prepare_and_launch", e)
                    self.log(f"ОШИБКА: {e}")
                    self.set_status("Ошибка.")
                    self.root.after(0, self.progress_reset)
                    self.root.after(0, self.dual_progress_reset)
                    self.root.after(0,
                                    lambda: self.set_play_state("error"))
                    self.root.after(0, lambda: self.titlebar.set_game_state(
                        "error"))
                    self.root.after(0, lambda: messagebox.showerror(
                        "Ошибка лаунчера", str(e), parent=self.root))
                    self.root.after(0, self._restore_buttons)
                except Exception as e:
                    core.log_exception("worker_unexpected", e)
                    self.log(f"НЕПРЕДВИДЕННАЯ ОШИБКА: {e}")
                    self.set_status("Ошибка.")
                    self.root.after(0, self.progress_reset)
                    self.root.after(0, self.dual_progress_reset)
                    self.root.after(0,
                                    lambda: self.set_play_state("error"))
                    self.root.after(0, lambda: self.titlebar.set_game_state(
                        "error"))
                    self.root.after(0, lambda: messagebox.showerror(
                        "Непредвиденная ошибка",
                        f"{e}\n\nПодробности в launcher_error.log",
                        parent=self.root))
                    self.root.after(0, self._restore_buttons)

            threading.Thread(target=worker, daemon=True).start()
        except Exception as e:
            core.log_exception("on_play", e)
            messagebox.showerror("Ошибка", str(e), parent=self.root)
            self.progress_reset()
            self.dual_progress_reset()
            self.set_play_state("error")
            self.titlebar.set_game_state("error")
            self._restore_buttons()

    def _popen_game(self, command, cwd):
        try:
            creationflags = 0
            if os.name == "nt":
                creationflags = (subprocess.CREATE_NEW_PROCESS_GROUP
                                 | subprocess.CREATE_NO_WINDOW)
            self.game_process = subprocess.Popen(
                command, cwd=cwd, creationflags=creationflags)
            self.log(f"Minecraft запущен (PID {self.game_process.pid}).")
            self._track_playtime(
                self.game_process, self.settings.get("username"))
            self.set_status("Игра запущена.")
            self.kill_btn.configure(state="normal")
            self.dual_kill_btn.configure(state="normal")
            self._busy = False
            self.set_play_state("idle")
            self.titlebar.set_game_state("running")

            if self._dual_mode and core.is_dual_screen_ready():
                self.log("Два экрана: жду старта основного клиента...")
                threading.Thread(
                    target=self._wait_and_launch_gamepad,
                    daemon=True,
                ).start()
            else:
                self._hide_for_game()

            threading.Thread(target=self._watch_game, daemon=True).start()
        except FileNotFoundError as e:
            self.log(f"Не найдена java или jar: {e}")
            messagebox.showerror(
                "Ошибка запуска",
                f"Не удалось запустить игру: {e}", parent=self.root)
            self.progress_reset()
            self.dual_progress_reset()
            self.set_play_state("error")
            self.titlebar.set_game_state("error")
            self._restore_buttons()
        except Exception as e:
            core.log_exception("_popen_game", e)
            self.log(f"Не удалось запустить игру: {e}")
            messagebox.showerror("Ошибка запуска", str(e), parent=self.root)
            self.progress_reset()
            self.dual_progress_reset()
            self.set_play_state("error")
            self.titlebar.set_game_state("error")
            self._restore_buttons()

    def _wait_and_launch_gamepad(self):
        try:
            self.log("Два экрана: поток ожидания старта основного клиента.")
            startup_delay = 8.0
            step = 0.5
            waited = 0.0
            while waited < startup_delay:
                if not self.game_process:
                    self.log("Два экрана: game_process is None. Отмена.")
                    return
                if self.game_process.poll() is not None:
                    self.log("Два экрана: основной клиент завершился "
                             "до старта второго. Отмена.")
                    return
                time.sleep(step)
                waited += step

            if not self.game_process or \
                    self.game_process.poll() is not None:
                self.log("Два экрана: основной клиент завершился. "
                         "Второй не запускаю.")
                return

            self.log("Два экрана: основной клиент жив, запускаю второй.")
            self._launch_gamepad_client()
        except Exception as e:
            core.log_exception("_wait_and_launch_gamepad", e)
            self.log(f"Два экрана: ошибка ожидания старта: {e}")

    def _launch_gamepad_client(self):
        try:
            logger = core.Logger(
                log_cb=self.log,
                status_cb=self.set_status,
                progress_cb=self.set_progress,
            )

            gp_nick = (self._dual_gamepad_account
                       or self.settings.get("dual_gamepad_account")
                       or self.settings.get("username")
                       or "Player")
            gp_settings = dict(self.settings)
            gp_settings["username"] = gp_nick
            if self._force_dual_install:
                gp_settings["_force_vanilla_install"] = True

            self.log(
                f"Два экрана: готовлю второй клиент (ник: {gp_nick})...")
            cmd_gp, dir_gp = core.prepare_gamepad_client(
                gp_settings, logger)
            self._force_dual_install = False
            # тот же пресет графики — и для второго клиента
            self._apply_graphics_preset(dir_gp)

            creationflags = 0
            if os.name == "nt":
                creationflags = (subprocess.CREATE_NEW_PROCESS_GROUP
                                 | subprocess.CREATE_NO_WINDOW)
            self.gamepad_process = subprocess.Popen(
                cmd_gp, cwd=dir_gp, creationflags=creationflags)
            self.log(
                f"Два экрана: клиент с геймпадом запущен "
                f"(ник: {gp_nick}, PID {self.gamepad_process.pid}).")
            self._track_playtime(self.gamepad_process, gp_nick)

            if self.game_process is not None:
                core.arrange_dual_screen_windows._main_pid = (
                    self.game_process.pid)
                core.arrange_dual_screen_windows._gp_pid = (
                    self.gamepad_process.pid)
                def _arrange_then_minimize():
                    try:
                        core.arrange_dual_screen_windows(logger)
                    except Exception as e:
                        core.log_exception("arrange_dual_screen", e)
                    # окна игры расставлены — лаунчер уходит на панель задач
                    try:
                        self.root.after(0, self._hide_for_game)
                    except Exception:
                        pass

                threading.Thread(
                    target=_arrange_then_minimize, daemon=True,
                ).start()
        except Exception as e:
            core.log_exception("_launch_gamepad_client", e)
            self.log(f"Два экрана: не удалось запустить второй клиент: {e}")

    def _watch_game(self):
        try:
            if not self.game_process:
                return
            self.game_process.wait()
            self.log("Основной клиент закрыт.")

            gp = self.gamepad_process
            if gp is not None and gp.poll() is None:
                self.log("Два экрана: жду закрытия второго клиента...")
                gp.wait()
                self.log("Два экрана: второй клиент закрыт.")

            self.set_status("Игра закрыта.")
        except Exception as e:
            core.log_exception("_watch_game", e)
        finally:
            self.root.after(0, self._show_after_game)
            self.root.after(0, self._restore_buttons)
            self.root.after(0, self.progress_reset)
            self.root.after(0, self.dual_progress_reset)

    def _restore_buttons(self):
        try:
            self._busy = False
            self._dual_mode = False
            self.play_btn.configure(state="normal")
            self.dual_play_btn.configure(
                state="normal" if core.is_dual_screen_ready() else "disabled")
            self.kill_btn.configure(state="disabled")
            self.dual_kill_btn.configure(state="disabled")
            self.game_process = None
            self.gamepad_process = None
            self.set_play_state("idle")
            self.titlebar.set_game_state("idle")
        except Exception:
            pass

    def on_kill(self):
        try:
            procs = [
                (self.game_process, "основной"),
                (self.gamepad_process, "геймпадный"),
            ]
            for proc, name in procs:
                if proc and proc.poll() is None:
                    self.log(f"Завершаю {name} клиент...")
                    try:
                        proc.terminate()
                    except Exception:
                        pass

            def _force():
                for proc, name in procs:
                    try:
                        if proc and proc.poll() is None:
                            self.log(
                                f"Принудительно завершаю {name} клиент...")
                            proc.kill()
                    except Exception:
                        pass
            self.root.after(5000, _force)
        except Exception as e:
            core.log_exception("on_kill", e)