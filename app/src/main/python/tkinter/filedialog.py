import os

from tkinter import _ask


def _path(title, prompt, kw):
    r = _ask("input", kw.get("title") or title, prompt, init=kw.get("initialdir") or os.getcwd() + os.sep)
    return r or ""


def askopenfilename(**kw):
    return _path("Открыть файл", "Путь к файлу:", kw)


def asksaveasfilename(**kw):
    return _path("Сохранить как", "Путь для сохранения:", kw)


def askdirectory(**kw):
    return _path("Папка", "Путь к папке:", kw)


def askopenfilenames(**kw):
    p = askopenfilename(**kw)
    return (p,) if p else ()


def askopenfile(mode="r", **kw):
    p = askopenfilename(**kw)
    return open(p, mode) if p else None


def asksaveasfile(mode="w", **kw):
    p = asksaveasfilename(**kw)
    return open(p, mode) if p else None
