from tkinter import _ask


def askcolor(color=None, **kw):
    r = _ask("input", "Цвет", "Цвет (например #ff8800 или red):", init=color or "#000000")
    if not r:
        return (None, None)
    if r.startswith("#") and len(r) == 7:
        try:
            return ((int(r[1:3], 16), int(r[3:5], 16), int(r[5:7], 16)), r)
        except ValueError:
            pass
    return (None, r)
