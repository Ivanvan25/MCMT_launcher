"""Тёмный выпадающий список."""
from .base import *
from .theme import *
from .widgets import *

# ================= КАСТОМНЫЙ COMBOBOX (тёмный dropdown) =================
class DarkCombo(tk.Frame):
    """Combobox в стиле лаунчера: кнопка + собственный тёмный выпадающий список."""

    def __init__(self, parent, values=None, font=("Segoe UI", 11),
                 height=8, on_select=None, **kwargs):
        super().__init__(parent, bg=DARK["bg_input"],
                         highlightthickness=1,
                         highlightbackground=DARK["border"],
                         highlightcolor=DARK["accent"], **kwargs)
        self._values = list(values or [])
        self._on_select = on_select
        self._font = font
        self._list_height = height
        self._var = tk.StringVar(value="")
        self._popup = None
        self._listbox = None
        self._disabled = False
        self._pressed_in_list = False

        self._label = tk.Label(
            self, textvariable=self._var, anchor="w",
            bg=DARK["bg_input"], fg=DARK["fg"],
            font=font, padx=10, pady=6, cursor="hand2",
        )
        self._label.pack(side="left", fill="both", expand=True)

        self._arrow = tk.Label(
            self, text="▾", bg=DARK["bg_input"], fg=DARK["fg_dim"],
            font=font, padx=8, cursor="hand2",
        )
        self._arrow.pack(side="right")

        for w in (self, self._label, self._arrow):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda e: self._set_hover(True))
            w.bind("<Leave>", lambda e: self._set_hover(False))

        self.bind("<Configure>", lambda e: self._reposition())

    def _set_hover(self, on):
        col = DARK["bg_alt"] if on else DARK["bg_input"]
        try:
            self._label.configure(bg=col)
            self._arrow.configure(bg=col)
            self.configure(bg=col)
        except Exception:
            pass

    def get(self):
        return self._var.get()

    def set(self, value):
        self._var.set(str(value) if value is not None else "")

    def configure_values(self, values):
        self._values = list(values or [])

    def set_state(self, state):
        self._disabled = (state == "disabled")
        col = DARK["fg_dim"] if self._disabled else DARK["fg"]
        try:
            self._label.configure(fg=col)
            self._arrow.configure(fg=col)
        except Exception:
            pass

    def _toggle(self, _e=None):
        if self._disabled:
            return
        if self._popup is not None:
            self._close()
        else:
            self._open()

    def _open(self):
        if not self._values:
            return
        self.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()

        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        popup.configure(bg=DARK["border"])
        self._popup = popup
        self._pressed_in_list = False

        inner = tk.Frame(popup, bg=DARK["bg_input"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        lb = tk.Listbox(
            inner,
            bg=DARK["bg_input"], fg=DARK["fg"],
            selectbackground=DARK["accent"],
            selectforeground="#ffffff",
            highlightthickness=0, borderwidth=0,
            activestyle="none",
            font=self._font,
            height=min(self._list_height, max(1, len(self._values))),
        )
        lb.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(inner, command=lb.yview)
        sb.pack(side="right", fill="y")
        lb.configure(yscrollcommand=sb.set)

        for v in self._values:
            lb.insert("end", v)

        cur = self.get()
        if cur in self._values:
            idx = self._values.index(cur)
            lb.selection_set(idx)
            lb.see(idx)

        # Выбор срабатывает по ОТПУСКАНИЮ кнопки мыши, а не по нажатию.
        # Иначе список закрывается на нажатии, и отпускание кнопки попадает
        # в виджет под ним — например, в кнопку «Играть», и игра стартует.
        lb.bind("<ButtonPress-1>", self._on_list_press, add="+")
        lb.bind("<ButtonRelease-1>", self._on_list_release)
        lb.bind("<Return>", lambda e: self._on_pick())
        lb.bind("<Escape>", lambda e: self._close())
        lb.bind("<FocusOut>", lambda e: self._close())

        popup.bind("<FocusOut>", lambda e: self._close())

        self.update_idletasks()
        w = max(self.winfo_width(), 120)
        popup.geometry(
            f"{w}x{min(300, 22 * min(self._list_height, len(self._values)) + 6)}+{x}+{y}")
        popup.lift()
        try:
            popup.grab_set()
        except Exception:
            pass
        lb.focus_set()

        self._listbox = lb
        # Клик мимо списка закрывает его по НАЖАТИЮ. По отпусканию нельзя:
        # отпускание кнопки, которой список открыли, происходит над
        # комбобоксом (вне списка) и сразу бы его закрыло.
        popup.bind("<ButtonPress-1>",
                   lambda e: self._maybe_close_on_click(e))

    def _on_list_press(self, _e=None):
        self._pressed_in_list = True

    def _on_list_release(self, e):
        # нажатие началось не в списке (например, на полосе прокрутки)
        if not self._pressed_in_list:
            return
        self._pressed_in_list = False
        lb = self._listbox
        if lb is None:
            return
        try:
            i = lb.nearest(e.y)
            if 0 <= i < lb.size():
                lb.selection_clear(0, "end")
                lb.selection_set(i)
        except Exception:
            pass
        self._on_pick()

    def _maybe_close_on_click(self, event):
        try:
            if self._popup is not None and \
                    (event.x_root < self._popup.winfo_rootx() or
                     event.y_root < self._popup.winfo_rooty() or
                     event.x_root > self._popup.winfo_rootx() + self._popup.winfo_width() or
                     event.y_root > self._popup.winfo_rooty() + self._popup.winfo_height()):
                self._close()
        except Exception:
            pass

    def _reposition(self):
        if self._popup is None:
            return
        try:
            x = self.winfo_rootx()
            y = self.winfo_rooty() + self.winfo_height()
            self._popup.geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _on_pick(self):
        lb = self._listbox
        if lb is None:
            return
        sel = lb.curselection()
        if not sel:
            return
        value = lb.get(sel[0])
        self._var.set(value)
        self._close()
        if self._on_select:
            try:
                self._on_select(value)
            except Exception:
                pass

    def _close(self):
        popup = self._popup
        self._popup = None
        self._listbox = None
        self._pressed_in_list = False
        if popup is not None:
            try:
                popup.grab_release()
            except Exception:
                pass
            try:
                popup.destroy()
            except Exception:
                pass


__all__ = [n for n in dir() if not n.startswith("__")]