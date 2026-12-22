"""Автообновление лаунчера."""
from .common import *


class UpdatesMixin:
    # ================= АВТООБНОВЛЕНИЕ =================
    def start_update_check(self):
        """Фоновая проверка новой версии на GitHub (не мешает запуску)."""
        if getattr(self, "_update_checked", False):
            return
        self._update_checked = True

        def worker():
            try:
                info = updater.check_for_update()
            except Exception as e:
                core.log_exception("check_for_update", e)
                return
            if info:
                self.root.after(0, lambda: self._offer_update(info))

        threading.Thread(target=worker, daemon=True).start()

    def _offer_update(self, info):
        try:
            if self._busy or (self.game_process
                              and self.game_process.poll() is None):
                self.log(f"Доступна новая версия лаунчера {info['version']} "
                         f"— обнови после закрытия игры.")
                return

            if not updater.is_frozen():
                self.log(f"Доступна новая версия лаунчера {info['version']}. "
                         f"Из исходников автообновление не работает.")
                return

            if updater.AUTO_UPDATE:
                self.log(f"Найдена новая версия лаунчера {info['version']} "
                         f"(у тебя {updater.APP_VERSION}) — обновляюсь...")
                self._run_update(info)
                return

            notes = (info.get("notes") or "").strip()
            if len(notes) > 400:
                notes = notes[:400].rstrip() + "…"
            text = (f"Доступна новая версия лаунчера: {info['version']} "
                    f"(у тебя {updater.APP_VERSION}).")
            if notes:
                text += f"\n\nЧто нового:\n{notes}"
            text += "\n\nОбновить сейчас? Лаунчер перезапустится."

            if not messagebox.askyesno("Обновление лаунчера", text,
                                       parent=self.root):
                self.log("Обновление отложено.")
                return
            self._run_update(info)
        except Exception as e:
            core.log_exception("_offer_update", e)

    def _run_update(self, info):
        self._busy = True
        self.set_play_state("loading")
        self.set_status("Скачиваю обновление лаунчера...")
        self.log(f"=== Обновление лаунчера до {info['version']} ===")
        self.progress_start()

        def worker():
            new_path = updater.staging_path()
            try:
                updater.download_update(
                    info, new_path,
                    progress_cb=lambda c, m: self.set_progress(c, m or 0))
                self.log("Обновление скачано, проверено. Перезапускаюсь...")
                updater.apply_update(new_path)
                self.root.after(300, self.root.destroy)
            except updater.UpdateError as e:
                core.log_exception("update", e)
                self.log(f"ОШИБКА ОБНОВЛЕНИЯ: {e}")
                self.set_status("Не удалось обновить лаунчер.")
                self.root.after(0, self.progress_reset)
                self.root.after(0, self._restore_buttons)
                self.root.after(0, lambda: messagebox.showerror(
                    "Обновление", str(e), parent=self.root))
            except Exception as e:
                core.log_exception("update_unexpected", e)
                self.log(f"НЕПРЕДВИДЕННАЯ ОШИБКА ОБНОВЛЕНИЯ: {e}")
                self.root.after(0, self.progress_reset)
                self.root.after(0, self._restore_buttons)
                self.root.after(0, lambda: messagebox.showerror(
                    "Обновление",
                    f"{e}\n\nПодробности в launcher_error.log",
                    parent=self.root))

        threading.Thread(target=worker, daemon=True).start()
