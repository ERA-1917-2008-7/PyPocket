from tkinter import _ask


def askstring(title, prompt, **kw):
    return _ask("input", title, prompt, init=kw.get("initialvalue") or "", show=kw.get("show"))


def askinteger(title, prompt, **kw):
    r = askstring(title, prompt, **kw)
    try:
        v = int(r)
    except (TypeError, ValueError):
        return None
    lo, hi = kw.get("minvalue"), kw.get("maxvalue")
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        return None
    return v


def askfloat(title, prompt, **kw):
    r = askstring(title, prompt, **kw)
    try:
        return float(r)
    except (TypeError, ValueError):
        return None
