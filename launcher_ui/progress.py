"""Журнал, статус и прогресс-бары."""
from .common import *


class ProgressMixin:
    def log(self, msg: str):
        def _append():
            try:
                self.log_text.configure(state="normal")
                self.log_text.insert("end", str(msg) + "\n")
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
            except Exception:
                pass
        try:
            self.root.after(0, _append)
        except Exception:
            pass

    def clear_log(self):
        try:
            self.log_text.configure(state="normal")
            self.log_text.delete("1.0", "end")
            self.log_text.configure(state="disabled")
        except Exception:
            pass

    def set_status(self, msg: str):
        try:
            self.root.after(0, lambda: self.status_var.set(str(msg)))
        except Exception:
            pass

    def progress_start(self):
        def _start():
            try:
                self._cancel_finish_anim()
                self.progress.stop()
                self.progress.configure(mode="indeterminate",
                                        maximum=100, value=0)
                self.progress.start(15)
                self.progress_label.configure(text="…")
            except Exception:
                pass
        try:
            self.root.after(0, _start)
        except Exception:
            pass

    def progress_finish(self):
        def _start():
            try:
                self._cancel_finish_anim()
                self.progress.stop()
                self.progress.configure(mode="determinate", maximum=100)
                cur = int(self.progress["value"] or 0)
                self._animate_to(100, cur)
            except Exception:
                pass
        try:
            self.root.after(0, _start)
        except Exception:
            pass

    def progress_reset(self):
        def _reset():
            try:
                self._cancel_finish_anim()
                self.progress.stop()
                self.progress.configure(mode="determinate",
                                        maximum=100, value=0)
                self.progress_label.configure(text="0%")
            except Exception:
                pass
        try:
            self.root.after(0, _reset)
        except Exception:
            pass

    def _animate_to(self, target, current):
        try:
            step = 4
            if current >= target:
                self.progress.configure(value=target)
                self.progress_label.configure(text="100%")
                return
            nxt = min(target, current + step)
            self.progress.configure(value=nxt)
            self.progress_label.configure(text=f"{nxt}%")
            if nxt < target:
                self._finish_anim_id = self.root.after(
                    20, lambda: self._animate_to(target, nxt))
        except Exception:
            pass

    def _cancel_finish_anim(self):
        if self._finish_anim_id is not None:
            try:
                self.root.after_cancel(self._finish_anim_id)
            except Exception:
                pass
            self._finish_anim_id = None

    def dual_progress_start(self):
        def _start():
            try:
                self._cancel_dual_finish_anim()
                self.dual_progress.stop()
                self.dual_progress.configure(mode="indeterminate",
                                             maximum=100, value=0)
                self.dual_progress.start(15)
            except Exception:
                pass
        try:
            self.root.after(0, _start)
        except Exception:
            pass

    def dual_progress_finish(self):
        def _start():
            try:
                self._cancel_dual_finish_anim()
                self.dual_progress.stop()
                self.dual_progress.configure(mode="determinate",
                                             maximum=100)
                cur = int(self.dual_progress["value"] or 0)
                self._animate_dual_to(100, cur)
            except Exception:
                pass
        try:
            self.root.after(0, _start)
        except Exception:
            pass

    def dual_progress_reset(self):
        def _reset():
            try:
                self._cancel_dual_finish_anim()
                self.dual_progress.stop()
                self.dual_progress.configure(mode="determinate",
                                             maximum=100, value=0)
            except Exception:
                pass
        try:
            self.root.after(0, _reset)
        except Exception:
            pass

    def _animate_dual_to(self, target, current):
        try:
            step = 4
            if current >= target:
                self.dual_progress.configure(value=target)
                return
            nxt = min(target, current + step)
            self.dual_progress.configure(value=nxt)
            if nxt < target:
                self._dual_finish_anim_id = self.root.after(
                    20, lambda: self._animate_dual_to(target, nxt))
        except Exception:
            pass

    def _cancel_dual_finish_anim(self):
        if self._dual_finish_anim_id is not None:
            try:
                self.root.after_cancel(self._dual_finish_anim_id)
            except Exception:
                pass
            self._dual_finish_anim_id = None

    def set_progress(self, current, maximum):
        if not maximum:
            return

        def _update():
            try:
                self.progress.configure(mode="determinate",
                                        maximum=int(maximum))
                self.progress["value"] = int(current)
                self.progress_label.configure(
                    text=f"{int(current * 100 / maximum)}%")
                self.dual_progress.configure(mode="determinate",
                                             maximum=int(maximum))
                self.dual_progress["value"] = int(current)
            except Exception:
                pass
        try:
            self.root.after(0, _update)
        except Exception:
            pass
