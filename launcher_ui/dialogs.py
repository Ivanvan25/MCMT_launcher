"""Модальные диалоги и стилизованные messagebox."""
from .base import *
from .theme import *
from .widgets import *

# Высота заголовка окна (TitleBar.HEIGHT) + разделитель в 1 пиксель.
# Оверлей диалога начинается ниже: заголовок окна остаётся доступным
# (перетаскивание, свернуть, закрыть), что бы ни случилось с диалогом.
_TOP_OFFSET = 37


# ================= МОДАЛЬНЫЕ ДИАЛОГИ =================
class _ModalDialog(tk.Frame):
    """
    Модальный диалог в стиле лаунчера.

    Это НЕ отдельное окно Windows, а карточка, которая рисуется поверх
    страницы внутри главного окна. Раньше диалог был отдельным Toplevel
    без рамки с захватом ввода (grab): на Windows такое окно иногда не
    появлялось или уходило под главное, а захват оставался — лаунчер
    переставал реагировать, и помогал только диспетчер задач. Теперь
    окон и захватов нет, поэтому зависнуть нечему.
    """

    def __init__(self, parent, title, message, *, kind="info"):
        # подложка на всю область ниже заголовка окна: перехватывает
        # клики, чтобы страница под диалогом была недоступна
        self._overlay = tk.Frame(parent, bg=DARK["side_bg"])
        super().__init__(
            self._overlay, bg=DARK["bg"],
            highlightthickness=1, highlightbackground=DARK["border"],
            highlightcolor=DARK["border"])

        self.result = None
        self._parent = parent
        self._closed = False
        self._title_text = title
        self._initial_focus = None
        self._enter_btn = None
        # куда вернуть фокус после закрытия диалога
        try:
            self._prev_focus = parent.focus_get()
        except Exception:
            self._prev_focus = None

        accent = {
            "info":     DARK["accent"],
            "ok":       DARK["ok"],
            "error":    DARK["danger"],
            "warn":     DARK["warn"],
            "question": DARK["accent"],
        }.get(kind, DARK["accent"])
        self._accent = accent

        # --- шапка ---
        header = tk.Frame(self, bg=DARK["title_bg"], height=34)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Frame(header, bg=accent, width=4).pack(side="left", fill="y")

        self._header_title = tk.Label(
            header, text=title,
            bg=DARK["title_bg"], fg=DARK["fg"],
            font=("Segoe UI", 10, "bold"),
            anchor="w", padx=10,
        )
        self._header_title.pack(side="left", fill="x", expand=True)

        close_btn = tk.Label(
            header, text="✕",
            bg=DARK["title_bg"], fg=DARK["title_fg"],
            font=("Segoe UI", 11),
            width=4, cursor="hand2",
        )
        close_btn.pack(side="right", fill="y")
        close_btn.bind("<Enter>", lambda e: _safe(
            close_btn.configure,
            bg=DARK["title_close"], fg="#ffffff"))
        close_btn.bind("<Leave>", lambda e: _safe(
            close_btn.configure,
            bg=DARK["title_bg"], fg=DARK["title_fg"]))
        close_btn.bind("<Button-1>", lambda e: self._close(None))

        # минимальная ширина карточки
        tk.Frame(self, bg=DARK["bg"], width=500, height=1).pack()

        # --- тело ---
        body = tk.Frame(self, bg=DARK["bg"])
        body.pack(fill="both", expand=True, padx=16, pady=(14, 8))
        tk.Label(
            body, text=message,
            bg=DARK["bg"], fg=DARK["fg"],
            font=("Segoe UI", 10),
            justify="left", anchor="w",
            wraplength=460,
        ).pack(fill="x", anchor="w")

        # --- кнопки ---
        self._btn_row = tk.Frame(self, bg=DARK["bg"])
        self._btn_row.pack(fill="x", padx=16, pady=(4, 14))

        # нижняя акцентная полоса
        tk.Frame(self, bg=accent, height=2).pack(side="bottom", fill="x")

        # Показываем сразу: оверлей на всю область под заголовком,
        # карточка по центру.
        self._overlay.place(x=0, y=_TOP_OFFSET, relwidth=1.0,
                            relheight=1.0, height=-_TOP_OFFSET)
        self.place(relx=0.5, rely=0.5, anchor="center")
        self._overlay.lift()

    # ---------- клавиши ----------
    def _bind_keys(self):
        """
        Esc и Enter работают, пока фокус где-то внутри карточки. Для
        этого тег карточки добавляется в bindtags всех её виджетов
        (перед тегом главного окна, чтобы Esc не уходил в «Стоп»).
        """
        self.bind("<Escape>", lambda e: (self._close(None), "break")[1])
        self.bind("<Return>", lambda e: (self._on_enter(), "break")[1])
        tag = str(self)

        def walk(w):
            try:
                tags = list(w.bindtags())
                if tag not in tags:
                    tags.insert(min(2, len(tags)), tag)
                    w.bindtags(tuple(tags))
            except Exception:
                pass
            try:
                for c in w.winfo_children():
                    walk(c)
            except Exception:
                pass

        walk(self)

    def _on_enter(self):
        if self._closed:
            return
        if self._enter_btn is not None:
            try:
                self._enter_btn.invoke()
            except Exception:
                pass

    def _focus_initial(self):
        if self._closed:
            return
        try:
            self._parent.focus_force()
        except Exception:
            pass
        try:
            target = self._initial_focus or self
            target.focus_set()
        except Exception:
            pass

    def _close(self, result):
        if self._closed:
            return
        self._closed = True
        self.result = result
        try:
            self._overlay.destroy()      # вместе с карточкой
        except Exception:
            pass
        # возвращаем фокус туда, где он был до диалога
        try:
            self._parent.focus_force()
            prev = self._prev_focus
            if prev is not None and prev.winfo_exists():
                prev.focus_set()
        except Exception:
            pass

    def show(self):
        try:
            self._overlay.update_idletasks()
            self._bind_keys()
            self._overlay.lift()
            self.after(30, self._focus_initial)
            self.wait_window(self._overlay)
        except Exception as e:
            core.log_exception("dialog_show", e)
            print(f"[dialog] show() error: {e}")
            try:
                self._overlay.destroy()
            except Exception:
                pass
        return self.result


class InfoDialog(_ModalDialog):
    def __init__(self, parent, title, message, kind="info"):
        super().__init__(parent, title, message, kind=kind)
        btn = HoverButton(
            self._btn_row, "OK", lambda: self._close(True),
            kind="accent", padx=22, pady=8)
        btn.pack(side="right")
        self._enter_btn = btn


class NotifyDialog(_ModalDialog):
    def __init__(self, parent, title, message, kind="warn"):
        super().__init__(parent, title, message, kind=kind)
        btn = HoverButton(
            self._btn_row, "Понятно", lambda: self._close(True),
            kind="accent", padx=22, pady=8)
        btn.pack(side="right")
        self._enter_btn = btn


class AskDialog(_ModalDialog):
    def __init__(self, parent, title, message,
                 yes_text="Да", no_text="Нет",
                 danger=False, kind="question"):
        super().__init__(parent, title, message, kind=kind)

        no_btn = HoverButton(
            self._btn_row, no_text, lambda: self._close(False),
            kind="ghost", padx=20, pady=8, font=(FONT, 10))
        no_btn.pack(side="right", padx=(8, 0))

        yes_btn = HoverButton(
            self._btn_row, yes_text, lambda: self._close(True),
            kind="danger" if danger else "accent", padx=22, pady=8)
        yes_btn.pack(side="right")
        self._enter_btn = yes_btn

    def _on_enter(self):
        if not self._closed:
            self._close(True)


# Обычный ник: латиница, цифры и «_», 3–16 символов. Исключение — «$teve»:
# этот ник разрешён, хотя «$» в общее правило не входит.
NICK_RE = re.compile(r"[A-Za-z0-9_]{3,16}|\$teve")
MAX_ACCOUNTS = 50
ELY_SKINS_URL = "https://ely.by/skins"


def parse_nicknames(text):
    """
    'Steve, Alex  Bob' -> (['Steve', 'Alex', 'Bob'], None).
    Ники разделяются пробелами, запятыми или точкой с запятой; повторы
    отбрасываются. При ошибке возвращает ([], 'текст ошибки').
    """
    parts = [p for p in re.split(r"[\s,;]+", str(text or "")) if p]
    if not parts:
        return [], "Введи хотя бы один ник."

    nicks, seen = [], set()
    for p in parts:
        if not NICK_RE.fullmatch(p):
            return [], (f"Ник «{p}» не подходит: только латинские буквы, "
                        f"цифры и «_», от 3 до 16 символов.")
        if p.lower() in seen:
            continue
        seen.add(p.lower())
        nicks.append(p)
    if len(nicks) > MAX_ACCOUNTS:
        return [], f"Слишком много ников (максимум {MAX_ACCOUNTS})."
    return nicks, None


class NicknamesDialog(_ModalDialog):
    """Первый запуск: просит ввести один или несколько ников."""

    def __init__(self, parent):
        super().__init__(
            parent, "Добро пожаловать!",
            "Введи свой ник в Minecraft. Можно сразу несколько — через "
            "пробел или запятую (например: Steve Alex). Первый станет "
            "активным, остальные можно переключать на вкладке «Аккаунты».",
            kind="info")

        box = tk.Frame(self, bg=DARK["bg"])
        box.pack(fill="x", padx=16, pady=(0, 4), before=self._btn_row)

        self.var = tk.StringVar()
        self.entry = tk.Entry(
            box, textvariable=self.var, font=("Segoe UI", 12),
            bg=DARK["bg_input"], fg=DARK["fg"],
            insertbackground=DARK["fg"],
            selectbackground=DARK["accent"], selectforeground="#ffffff",
            relief="flat", borderwidth=0,
            highlightthickness=1, highlightbackground=DARK["border"],
            highlightcolor=DARK["accent"],
        )
        self.entry.pack(fill="x", ipady=7)

        self.error_label = tk.Label(
            box, text="", bg=DARK["bg"], fg=DARK["danger"],
            font=("Segoe UI", 9), justify="left", anchor="w",
            wraplength=460)
        self.error_label.pack(fill="x", pady=(6, 0))

        later = HoverButton(
            self._btn_row, "Позже", lambda: self._close(None),
            kind="ghost", padx=20, pady=8, font=(FONT, 10))
        later.pack(side="right", padx=(8, 0))

        ok = HoverButton(
            self._btn_row, "Продолжить", self._submit,
            kind="accent", padx=22, pady=8)
        ok.pack(side="right")
        self._enter_btn = ok

        self._initial_focus = self.entry
        # Клик по полю сам переводит в него фокус (у главного окна без
        # рамки фокус ОС иногда «теряется»).
        self.entry.bind("<Button-1>", lambda e: self._focus_entry(), add="+")

    def _focus_entry(self):
        try:
            self._parent.focus_force()
            self.entry.focus_set()
        except Exception:
            pass

    def _on_enter(self):
        self._submit()

    def _submit(self):
        if self._closed:
            return
        nicks, err = parse_nicknames(self.var.get())
        if err:
            self.error_label.configure(text=err)
            self.entry.focus_set()
            return
        self._close(nicks)


class ElySkinDialog(_ModalDialog):
    """Подсказка: как получить свой скин через Ely.by."""

    def __init__(self, parent, open_cb):
        super().__init__(
            parent, "Как получить скин",
            "Скин берётся с Ely.by по твоему нику:\n\n"
            "1.  Зарегистрируйся на ely.by. Имя пользователя должно "
            "совпадать с ником в игре.\n"
            "2.  Открой раздел «Скины», нажми «Добавить скин» и загрузи "
            "PNG-файл со скином.\n"
            "3.  Примени скин к своему профилю — галочка на карточке "
            "скина.\n"
            "4.  Вернись в лаунчер и нажми «Обновить скин».",
            kind="info")

        close = HoverButton(
            self._btn_row, "Закрыть", lambda: self._close(None),
            kind="ghost", padx=20, pady=8, font=(FONT, 10))
        close.pack(side="right", padx=(8, 0))

        open_btn = HoverButton(
            self._btn_row, "Открыть Ely.by", open_cb,
            kind="accent", padx=22, pady=8)
        open_btn.pack(side="right")
        self._enter_btn = open_btn


class _StyledMessageBox:
    """
    Заменитель tkinter.messagebox с тёмным оформлением.
    Fallback на нативный messagebox, если кастомный диалог упал.
    """

    def _parent(self, parent):
        if parent is not None:
            return parent
        try:
            r = tk._default_root
            if r is not None and r.winfo_exists():
                return r
        except Exception:
            pass
        return None

    def showinfo(self, title, message, parent=None, **_kw):
        p = self._parent(parent)
        if p is None:
            print(f"[INFO] {title}: {message}")
            return
        try:
            InfoDialog(p, title, str(message), kind="info").show()
        except Exception as e:
            print(f"[INFO fallback] {title}: {message} ({e})")
            _safe(_native_mb.showinfo, title, str(message), parent=p)

    def showwarning(self, title, message, parent=None, **_kw):
        p = self._parent(parent)
        if p is None:
            print(f"[WARN] {title}: {message}")
            return
        try:
            NotifyDialog(p, title, str(message), kind="warn").show()
        except Exception as e:
            print(f"[WARN fallback] {title}: {message} ({e})")
            _safe(_native_mb.showwarning, title, str(message), parent=p)

    def showerror(self, title, message, parent=None, **_kw):
        p = self._parent(parent)
        if p is None:
            print(f"[ERR] {title}: {message}")
            return
        try:
            NotifyDialog(p, title, str(message), kind="error").show()
        except Exception as e:
            print(f"[ERR fallback] {title}: {message} ({e})")
            _safe(_native_mb.showerror, title, str(message), parent=p)

    def askyesno(self, title, message, parent=None, icon=None, **_kw):
        p = self._parent(parent)
        if p is None:
            print(f"[ASK] {title}: {message} -> False")
            return False
        try:
            dlg = AskDialog(
                p, title, str(message),
                yes_text="Да", no_text="Нет",
                danger=(icon == "warning"),
                kind="question",
            )
            return bool(dlg.show())
        except Exception as e:
            print(f"[ASK fallback] {title}: {message} ({e})")
            try:
                return bool(_native_mb.askyesno(
                    title, str(message), parent=p))
            except Exception:
                return False

    def askokcancel(self, title, message, parent=None, icon=None, **_kw):
        return self.askyesno(title, message, parent=parent, icon=icon)


messagebox = _StyledMessageBox()


__all__ = [n for n in dir() if not n.startswith("__")]