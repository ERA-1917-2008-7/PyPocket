from tkinter import _ask

ERROR = "error"; INFO = "info"; QUESTION = "question"; WARNING = "warning"
ABORT = "abort"; RETRY = "retry"; IGNORE = "ignore"; OK = "ok"; CANCEL = "cancel"; YES = "yes"; NO = "no"


def showinfo(title=None, message=None, **kw):
    _ask("info", title, message)
    return "ok"


showwarning = showerror = showinfo


def askquestion(title=None, message=None, **kw):
    return "yes" if _ask("yesno", title, message) == "yes" else "no"


def askyesno(title=None, message=None, **kw):
    return _ask("yesno", title, message) == "yes"


def askokcancel(title=None, message=None, **kw):
    return _ask("okcancel", title, message) == "ok"


def askretrycancel(title=None, message=None, **kw):
    return _ask("retrycancel", title, message) == "retry"


def askyesnocancel(title=None, message=None, **kw):
    r = _ask("yesnocancel", title, message)
    return True if r == "yes" else False if r == "no" else None
