"""tkinter-совместимый слой PyPocket: интерфейс рисуется в WebView приложения."""
import base64
import itertools
import os
import queue
import re
import sys
import time
import traceback

import _gui


class TclError(Exception):
    pass


TkVersion = 8.6
TclVersion = 8.6
END = "end"; INSERT = "insert"; CURRENT = "current"; ANCHOR = "anchor"; ALL = "all"; SEL = "sel"
SEL_FIRST = "sel.first"; SEL_LAST = "sel.last"
LEFT = "left"; RIGHT = "right"; TOP = "top"; BOTTOM = "bottom"; CENTER = "center"
BOTH = "both"; X = "x"; Y = "y"; NONE = "none"
N = "n"; S = "s"; E = "e"; W = "w"; NW = "nw"; NE = "ne"; SW = "sw"; SE = "se"
NS = "ns"; EW = "ew"; NSEW = "nsew"
NORMAL = "normal"; DISABLED = "disabled"; ACTIVE = "active"; HIDDEN = "hidden"; READONLY = "readonly"
HORIZONTAL = "horizontal"; VERTICAL = "vertical"
WORD = "word"; CHAR = "char"
SINGLE = "single"; BROWSE = "browse"; MULTIPLE = "multiple"; EXTENDED = "extended"
FLAT = "flat"; RAISED = "raised"; SUNKEN = "sunken"; GROOVE = "groove"; RIDGE = "ridge"; SOLID = "solid"
YES = TRUE = ON = 1
NO = FALSE = OFF = 0
PIESLICE = "pieslice"; CHORD = "chord"; ARC = "arc"
ROUND = "round"; BUTT = "butt"; PROJECTING = "projecting"; MITER = "miter"; BEVEL = "bevel"
FIRST = "first"; LAST = "last"; UNITS = "units"; PAGES = "pages"

_S = {"root": None, "struct": False, "quit": False}
_ids = itertools.count(1)
_widgets = {}
_dirty = set()
_afters = []
_aid = itertools.count(1)
_dlg = {}
_dlgid = itertools.count(1)
_tops = []
_all_binds = {}
_ALIASES = {"background": "bg", "foreground": "fg", "borderwidth": "bd"}


def _struct():
    _S["struct"] = True


def _touch(w):
    _dirty.add(w)


def _bool(v):
    return v in (1, True, "1", "yes", "true", "on", "y", "Y", "True")


def _norm_opts(d):
    out = {}
    for k, v in d.items():
        k = _ALIASES.get(k, k)
        if k.endswith("_"):
            k = k[:-1]
        out[k] = v
    return out


def _call(func, *args):
    try:
        return func(*args)
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception:
        traceback.print_exc()


def _jv(v):
    if isinstance(v, Variable):
        return v.get()
    if hasattr(v, "_uri"):
        return v._uri()
    if hasattr(v, "_js_font"):
        return v._js_font()
    if isinstance(v, (list, tuple)):
        return [_jv(x) for x in v]
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    return str(v)


def _flat(args):
    out = []
    for a in args:
        if isinstance(a, (list, tuple)):
            out.extend(_flat(a))
        else:
            out.append(float(a))
    return out


# ---------------------------------------------------------------- переменные
class Variable:
    _default = ""

    def __init__(self, master=None, value=None, name=None):
        self._v = self._default if value is None else self._cast(value)
        self._tr = []
        self._users = set()

    def _cast(self, v):
        return v

    def get(self):
        return self._v

    def set(self, v, _skip=None):
        self._v = self._cast(v)
        for w in list(self._users):
            if w is not _skip:
                _touch(w)
        for cb in list(self._tr):
            _call(cb, "PY_VAR", "", "write")

    initialize = set

    def trace_add(self, mode, cb):
        self._tr.append(cb)
        return cb

    trace_variable = trace = lambda self, mode, cb: self.trace_add(mode, cb)

    def trace_remove(self, mode, cbname):
        if cbname in self._tr:
            self._tr.remove(cbname)


class StringVar(Variable):
    _default = ""

    def _cast(self, v):
        return str(v)


class IntVar(Variable):
    _default = 0

    def _cast(self, v):
        return int(float(v))


class DoubleVar(Variable):
    _default = 0.0

    def _cast(self, v):
        return float(v)


class BooleanVar(Variable):
    _default = False

    def _cast(self, v):
        return _bool(v) if isinstance(v, str) else bool(v)


class Event:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __repr__(self):
        return "<Event %s>" % self.__dict__


class PhotoImage:
    def __init__(self, master=None, name=None, cnf=None, **kw):
        self._file = kw.get("file")
        self._data = kw.get("data")

    def _uri(self):
        d = self._data
        if d is None and self._file:
            with open(self._file, "rb") as f:
                d = f.read()
        if d is None:
            return ""
        b64 = d if isinstance(d, str) else base64.b64encode(d).decode("ascii")
        ext = os.path.splitext(self._file or "")[1].lower()
        mime = {".gif": "image/gif", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext, "image/png")
        return "data:%s;base64,%s" % (mime, b64)

    def zoom(self, *a):
        return self

    subsample = zoom

    def width(self):
        return 0

    height = width


BitmapImage = PhotoImage


# ------------------------------------------------------------------ главный цикл
def _flush():
    if _S["struct"]:
        _S["struct"] = False
        _dirty.clear()
        wins = []
        r = _S["root"]
        if r is not None and r._alive:
            wins.append(r._ser())
        for t in _tops:
            if t._alive and t._shown:
                wins.append(t._ser())
        _gui.send({"k": "tree", "w": wins, "ba": list(_all_binds)})
    elif _dirty:
        ws = []
        for w in list(_dirty):
            if w._alive:
                ws.append({"i": w._id, "o": w._js_opts()})
        _dirty.clear()
        if ws:
            _gui.send({"k": "set", "w": ws})


def _final_flush():
    _flush()


def _handle(ev):
    k = ev.get("e")
    w = _widgets.get(ev.get("i"))
    if k == "dlg":
        _dlg[ev["d"]] = ev.get("r")
    elif w is None:
        return
    elif k == "close":
        w._close()
    elif k == "click":
        w._invoke()
    elif k == "value":
        w._set_from_ui(ev)
    elif k == "sel":
        w._sel_from_ui(ev)
    elif k == "menu":
        w._invoke_item(ev["n"])
    elif k == "ev":
        w._fire(ev["s"], ev)


def _pump(timeout=0.0):
    _flush()
    now = time.time()
    for a in [a for a in _afters if a[0] <= now]:
        if a in _afters:
            _afters.remove(a)
            _call(a[2], *a[3])
    wait = timeout
    if _afters:
        wait = min(wait, max(0.0, min(a[0] for a in _afters) - time.time()))
    try:
        ev = _gui.events.get(timeout=wait) if wait > 0 else _gui.events.get_nowait()
    except queue.Empty:
        ev = None
    n = 0
    while ev is not None and n < 300:
        _handle(ev)
        n += 1
        try:
            ev = _gui.events.get_nowait()
        except queue.Empty:
            ev = None
    _flush()


def _ask(kind, title, message, **kw):
    d = next(_dlgid)
    _flush()
    msg = {"k": "dlg", "d": d, "t": kind, "title": title or "", "msg": message or ""}
    msg.update(kw)
    _gui.send(msg)
    while d not in _dlg:
        _pump(0.02)
    return _dlg.pop(d)


def _default_root():
    if _S["root"] is None or not _S["root"]._alive:
        Tk()
    return _S["root"]


def mainloop(n=0):
    if _S["root"] is not None:
        _S["root"].mainloop()


class _TkStub:
    def call(self, *a, **k):
        return ""

    eval = call
    createcommand = call


# ------------------------------------------------------------------- базовые классы
class Misc:
    master = None

    # --- геометрия
    def pack(self, cnf=None, **kw):
        o = _norm_opts(dict(cnf or {}, **kw))
        for k in ("in", "before", "after"):
            o.pop(k, None)
        if "expand" in o:
            o["expand"] = _bool(o["expand"])
        self._geom = dict(o, m="pack")
        _struct()

    pack_configure = configure_pack = pack

    def grid(self, cnf=None, **kw):
        o = _norm_opts(dict(cnf or {}, **kw))
        for k in ("in", "before", "after"):
            o.pop(k, None)
        if "row" not in o:
            rows = [c._geom.get("row", 0) + c._geom.get("rowspan", 1)
                    for c in self.master._children if c is not self and c._geom and c._geom.get("m") == "grid"]
            o["row"] = max(rows) if rows else 0
        o.setdefault("column", 0)
        if "sticky" in o:
            o["sticky"] = str(o["sticky"]).lower()
        self._geom = dict(o, m="grid")
        _struct()

    grid_configure = grid

    def place(self, cnf=None, **kw):
        o = _norm_opts(dict(cnf or {}, **kw))
        o.pop("in", None)
        self._geom = dict(o, m="place")
        _struct()

    place_configure = place

    def pack_forget(self):
        self._geom = None
        _struct()

    grid_forget = grid_remove = place_forget = forget = pack_forget

    def _cfg_axis(self, d, index, kw):
        w = kw.get("weight", 0)
        for i in (index if isinstance(index, (list, tuple)) else [index]):
            d[int(i)] = w
        _struct()

    def grid_columnconfigure(self, index, cnf=None, **kw):
        self._cfg_axis(self._cw, index, dict(cnf or {}, **kw))

    def grid_rowconfigure(self, index, cnf=None, **kw):
        self._cfg_axis(self._rw, index, dict(cnf or {}, **kw))

    columnconfigure = grid_columnconfigure
    rowconfigure = grid_rowconfigure

    def grid_propagate(self, *a):
        pass

    pack_propagate = propagate = grid_propagate

    def winfo_children(self):
        return list(self._children)

    def pack_slaves(self):
        return [c for c in self._children if c._geom]

    grid_slaves = slaves = pack_slaves

    # --- события и таймеры
    def bind(self, sequence=None, func=None, add=None):
        if func is None:
            return self._binds.get(sequence)
        if add and sequence in self._binds:
            self._binds[sequence].append(func)
        else:
            self._binds[sequence] = [func]
        _struct()
        return sequence

    def unbind(self, sequence, funcid=None):
        self._binds.pop(sequence, None)
        _struct()

    def bind_all(self, sequence=None, func=None, add=None):
        if func is not None:
            _all_binds.setdefault(sequence, [])
            if not add:
                _all_binds[sequence] = []
            _all_binds[sequence].append(func)
            _struct()
        return sequence

    def unbind_all(self, sequence):
        _all_binds.pop(sequence, None)
        _struct()

    def bind_class(self, *a, **k):
        pass

    def event_generate(self, sequence, **kw):
        self._fire(sequence, kw)

    def _fire(self, seq, ev):
        e = Event(widget=self, type=seq, x=int(ev.get("x", 0)), y=int(ev.get("y", 0)),
                  x_root=int(ev.get("x", 0)), y_root=int(ev.get("y", 0)),
                  char=ev.get("c", ""), keysym=ev.get("k", ""), num=ev.get("n", 0),
                  delta=ev.get("d", 0), keycode=0, width=0, height=0)
        funcs = list(_all_binds.get(seq, [])) if ev.get("a") else list(self._binds.get(seq, []))
        for f in funcs:
            if _call(f, e) == "break":
                break

    def after(self, ms, func=None, *args):
        if func is None:
            time.sleep(ms / 1000.0)
            return None
        aid = "after#%d" % next(_aid)
        _afters.append([time.time() + ms / 1000.0, aid, func, args])
        return aid

    def after_idle(self, func, *args):
        return self.after(0, func, *args)

    def after_cancel(self, aid):
        _afters[:] = [a for a in _afters if a[1] != aid]

    def mainloop(self, n=0):
        while _S["root"] is not None and _S["root"]._alive and not _S["quit"]:
            _pump(0.02)
        _S["quit"] = False

    def quit(self):
        _S["quit"] = True

    def update(self):
        _pump(0)

    def update_idletasks(self):
        _flush()

    def wait_window(self, w=None):
        w = w or self
        while w._alive:
            _pump(0.02)

    def wait_variable(self, var):
        old = var.get()
        while var.get() == old and _S["root"] is not None and _S["root"]._alive:
            _pump(0.02)

    # --- прочее
    def focus_set(self):
        _flush()
        _gui.send({"k": "focus", "i": self._id})

    focus = focus_force = focus_set

    def grab_set(self):
        pass

    grab_release = lift = lower = tkraise = option_add = tk_focusNext = grab_set

    def winfo_exists(self):
        return int(self._alive)

    def winfo_width(self):
        return int(self._opts.get("width", 100) or 100)

    def winfo_height(self):
        return int(self._opts.get("height", 100) or 100)

    winfo_reqwidth = winfo_width
    winfo_reqheight = winfo_height

    def winfo_screenwidth(self):
        return int(_gui.screen[0])

    def winfo_screenheight(self):
        return int(_gui.screen[1])

    def winfo_x(self):
        return 0

    winfo_y = winfo_rootx = winfo_rooty = winfo_x

    def winfo_toplevel(self):
        w = self
        while w.master is not None:
            w = w.master
        return w

    def clipboard_clear(self):
        _S["clip"] = ""

    def clipboard_append(self, s, **kw):
        _S["clip"] = _S.get("clip", "") + s

    def clipboard_get(self, **kw):
        return _S.get("clip", "")

    def nametowidget(self, name):
        return self.children.get(str(name).split(".")[-1])


class BaseWidget(Misc):
    _cls = "Widget"

    def __init__(self, master=None, cnf=None, **kw):
        if master is None and not isinstance(self, Tk):
            master = _default_root()
        self._setup(master, cnf, kw)

    def _setup(self, master, cnf, kw):
        self.master = master
        self._id = next(_ids)
        _widgets[self._id] = self
        self._opts = _norm_opts(dict(cnf or {}, **kw))
        self._children = []
        self.children = {}
        self._geom = None
        self._binds = {}
        self._cw = {}
        self._rw = {}
        self._alive = True
        self._tkname = "%s%d" % (self._cls.lower(), self._id)
        self.tk = _TkStub()
        if master is not None:
            master._children.append(self)
            master.children[self._tkname] = self
        for v in self._vars():
            v._users.add(self)
        self._init()
        _struct()

    def _init(self):
        pass

    def _vars(self):
        return [v for k, v in self._opts.items() if isinstance(v, Variable)]

    def _extra(self, d):
        pass

    def _js_opts(self):
        d = {}
        for k, v in self._opts.items():
            if callable(v) and not hasattr(v, "_uri") and not hasattr(v, "_js_font"):
                continue
            d[k] = _jv(v)
        tv = self._opts.get("textvariable")
        if isinstance(tv, Variable) and self._cls in ("Label", "Button", "Checkbutton", "Radiobutton", "Message"):
            d["text"] = str(tv.get())
        d.pop("textvariable", None)
        d.pop("variable", None)
        self._extra(d)
        return d

    def _show_in_tree(self, c):
        return c._geom is not None

    def _ser(self):
        d = {"i": self._id, "t": self._cls, "o": self._js_opts()}
        if self._geom:
            d["g"] = self._geom
        if self._binds:
            d["b"] = list(self._binds)
        if self._cw:
            d["cw"] = self._cw
        if self._rw:
            d["rw"] = self._rw
        kids = [c._ser() for c in self._children if self._show_in_tree(c)]
        if kids:
            d["c"] = kids
        return d

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, str):
            return self._opts.get(_ALIASES.get(cnf, cnf))
        if cnf is None and not kw:
            return dict(self._opts)
        o = _norm_opts(dict(cnf or {}, **kw))
        for v in self._vars():
            v._users.discard(self)
        self._opts.update(o)
        for v in self._vars():
            v._users.add(self)
        self._cfg(o)
        _touch(self)

    config = configure

    def _cfg(self, o):
        pass

    def cget(self, key):
        return self._opts.get(_ALIASES.get(key, key), "")

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def keys(self):
        return list(self._opts)

    def destroy(self):
        for c in list(self._children):
            c.destroy()
        if self.master is not None and self in self.master._children:
            self.master._children.remove(self)
            self.master.children.pop(self._tkname, None)
        self._alive = False
        _widgets.pop(self._id, None)
        _dirty.discard(self)
        for v in self._vars():
            v._users.discard(self)
        _struct()

    def _close(self):
        self.destroy()

    def _invoke(self):
        pass

    def _set_from_ui(self, ev):
        pass

    def _sel_from_ui(self, ev):
        pass

    def _invoke_item(self, n):
        pass

    def _run_cmd(self, *args):
        cmd = self._opts.get("command")
        if callable(cmd) and self._opts.get("state") != "disabled":
            _call(cmd, *args)


# ---------------------------------------------------------------------- окна
class _Window(BaseWidget):
    _shown = True

    def title(self, s=None):
        if s is None:
            return self._opts.get("title", "")
        self._opts["title"] = str(s)
        _touch(self)

    wm_title = title

    def _wm(self, *a, **k):
        return None

    geometry = wm_geometry = resizable = minsize = maxsize = iconbitmap = iconphoto = _wm
    attributes = wm_attributes = overrideredirect = state = iconify = transient = _wm
    wm_state = wm_resizable = focusmodel = _wm

    def protocol(self, name=None, func=None):
        if func is not None:
            self._protocols[name] = func

    wm_protocol = protocol

    def withdraw(self):
        self._shown = False
        _struct()

    def deiconify(self):
        self._shown = True
        _struct()

    def _close(self):
        f = self._protocols.get("WM_DELETE_WINDOW")
        if f is not None:
            _call(f)
        else:
            self.destroy()

    def _extra(self, d):
        m = self._opts.get("menu")
        d["menu"] = m._menu_ser() if isinstance(m, Menu) else None


class Tk(_Window):
    _cls = "Tk"

    def __init__(self, screenName=None, baseName=None, className="Tk", useTk=1, sync=0, use=None, **kw):
        self._protocols = {}
        self._setup(None, None, dict(kw, title="tk"))
        _S["root"] = self
        _S["quit"] = False

    def destroy(self):
        _Window.destroy(self)
        if _S["root"] is self:
            _S["root"] = None
        del _afters[:]

    def report_callback_exception(self, *a):
        traceback.print_exc()


class Toplevel(_Window):
    _cls = "Toplevel"

    def __init__(self, master=None, cnf=None, **kw):
        self._protocols = {}
        BaseWidget.__init__(self, master, cnf, **dict(kw, title="Окно"))
        _tops.append(self)

    def destroy(self):
        _Window.destroy(self)
        if self in _tops:
            _tops.remove(self)


# ------------------------------------------------------------------ простые виджеты
class Frame(BaseWidget):
    _cls = "Frame"


class LabelFrame(BaseWidget):
    _cls = "LabelFrame"


class Label(BaseWidget):
    _cls = "Label"


class Message(Label):
    pass


class Button(BaseWidget):
    _cls = "Button"

    def _invoke(self):
        self._run_cmd()

    def invoke(self):
        self._invoke()

    def flash(self):
        pass


class Scrollbar(BaseWidget):
    _cls = "Scrollbar"

    def set(self, *a):
        pass


class _Text(BaseWidget):
    def yview(self, *a, **k):
        return (0.0, 1.0)

    xview = yview_moveto = xview_moveto = yview_scroll = xview_scroll = see = yview


class Entry(_Text):
    _cls = "Entry"

    def _init(self):
        self._val = str(self._opts.get("text", ""))

    def get(self):
        tv = self._opts.get("textvariable")
        return str(tv.get()) if isinstance(tv, Variable) else self._val

    def _put(self, s):
        tv = self._opts.get("textvariable")
        if isinstance(tv, Variable):
            tv.set(s)
        else:
            self._val = s
            _touch(self)

    def _idx(self, i):
        t = self.get()
        if i in ("end", "insert", "anchor"):
            return len(t)
        return max(0, min(len(t), int(i)))

    def insert(self, index, string):
        t = self.get()
        p = self._idx(index)
        self._put(t[:p] + str(string) + t[p:])

    def delete(self, first, last=None):
        t = self.get()
        a = self._idx(first)
        b = a + 1 if last is None else self._idx(last)
        self._put(t[:a] + t[b:])

    def icursor(self, *a):
        pass

    selection_range = select_range = selection_clear = select_clear = icursor

    def _extra(self, d):
        d["value"] = self.get()

    def _set_from_ui(self, ev):
        v = ev.get("v", "")
        tv = self._opts.get("textvariable")
        if isinstance(tv, Variable):
            try:
                tv.set(v, _skip=self)
            except ValueError:
                pass
        else:
            self._val = v


class Spinbox(Entry):
    _cls = "Spinbox"

    def _init(self):
        vals = self._opts.get("values")
        self._val = str(vals[0]) if vals else str(self._opts.get("from", 0))

    def invoke(self, *a):
        pass


class Text(_Text):
    _cls = "Text"

    def _init(self):
        self._text = ""
        self._ins = 0

    def _tidx(self, i):
        t = self._text
        full = len(t) + 1
        st = str(i)
        if st == "insert":
            return self._ins
        m = re.match(r"^(end|\d+\.(?:\d+|end))((?:[+-]\d+c)*)$", st)
        if not m:
            return 0
        base, mods = m.groups()
        if base == "end":
            off = full
        else:
            ln, col = base.split(".")
            lines = t.split("\n")
            ln = int(ln)
            if ln > len(lines):
                off = full
            else:
                off = sum(len(x) + 1 for x in lines[:ln - 1])
                off += len(lines[ln - 1]) if col == "end" else min(int(col), len(lines[ln - 1]))
        for sign, num in re.findall(r"([+-])(\d+)c", mods):
            off += int(num) if sign == "+" else -int(num)
        return max(0, min(full, off))

    def get(self, index1="1.0", index2=None):
        a = self._tidx(index1)
        b = self._tidx(index2) if index2 is not None else a + 1
        return (self._text + "\n")[a:b]

    def insert(self, index, chars, *tags):
        p = min(self._tidx(index), len(self._text))
        self._text = self._text[:p] + str(chars) + self._text[p:]
        self._ins = p + len(str(chars))
        _touch(self)

    def delete(self, index1, index2=None):
        a = min(self._tidx(index1), len(self._text))
        b = a + 1 if index2 is None else min(self._tidx(index2), len(self._text))
        self._text = self._text[:a] + self._text[b:]
        _touch(self)

    def index(self, i):
        return "1.0"

    def tag_configure(self, *a, **k):
        pass

    tag_add = tag_remove = tag_delete = mark_set = tag_bind = edit_reset = tag_configure

    def _extra(self, d):
        d["value"] = self._text

    def _set_from_ui(self, ev):
        self._text = ev.get("v", "")


class Listbox(_Text):
    _cls = "Listbox"

    def _init(self):
        self._items = []
        self._sel = ()

    def _i(self, i):
        if i in ("end", "anchor", "active"):
            return len(self._items)
        return int(i)

    def insert(self, index, *items):
        p = self._i(index)
        self._items[p:p] = [str(x) for x in items]
        _touch(self)

    def delete(self, first, last=None):
        a = self._i(first)
        b = a + 1 if last is None else (len(self._items) if last == "end" else int(last) + 1)
        del self._items[a:b]
        self._sel = tuple(i for i in self._sel if i < len(self._items))
        _touch(self)

    def get(self, first, last=None):
        if last is None:
            return self._items[int(first)]
        b = len(self._items) if last == "end" else int(last) + 1
        return tuple(self._items[self._i(first):b])

    def size(self):
        return len(self._items)

    def curselection(self):
        return tuple(self._sel)

    def selection_set(self, first, last=None):
        b = int(first) if last is None else int(last)
        self._sel = tuple(sorted(set(self._sel) | set(range(int(first), b + 1))))
        _touch(self)

    select_set = selection_set

    def selection_clear(self, first=None, last=None):
        self._sel = ()
        _touch(self)

    select_clear = selection_clear

    def activate(self, i):
        pass

    def _extra(self, d):
        d["items"] = list(self._items)
        d["sel"] = list(self._sel)

    def _sel_from_ui(self, ev):
        self._sel = tuple(ev.get("v", []))
        self._fire("<<ListboxSelect>>", {})


class Combobox(Entry):
    _cls = "Combobox"

    def _init(self):
        self._val = str(self._opts.get("text", ""))
        self._cmd = None

    def current(self, i=None):
        v = list(self._opts.get("values") or ())
        if i is None:
            g = self.get()
            return v.index(g) if g in v else -1
        self._put(str(v[i]))

    def set(self, s):
        self._put(str(s))

    def _set_from_ui(self, ev):
        Entry._set_from_ui(self, ev)
        if ev.get("sel"):
            self._fire("<<ComboboxSelected>>", {})
            if self._cmd:
                _call(self._cmd, ev.get("v", ""))


class OptionMenu(Combobox):
    def __init__(self, master, variable, value, *values, **kw):
        cmd = kw.pop("command", None)
        Combobox.__init__(self, master, None, values=(value,) + values, textvariable=variable,
                          state="readonly", **kw)
        self._cmd = cmd
        if variable.get() != value and variable.get() not in values:
            variable.set(value)


class Checkbutton(BaseWidget):
    _cls = "Checkbutton"

    def _init(self):
        if not isinstance(self._opts.get("variable"), Variable):
            self._own = IntVar()
            self._opts["variable"] = self._own
            self._own._users.add(self)

    def _on(self):
        return self._opts.get("onvalue", 1)

    def _off(self):
        return self._opts.get("offvalue", 0)

    def _extra(self, d):
        d["checked"] = self._opts["variable"].get() == self._on()

    def select(self):
        self._opts["variable"].set(self._on())

    def deselect(self):
        self._opts["variable"].set(self._off())

    def toggle(self):
        (self.deselect if self._opts["variable"].get() == self._on() else self.select)()

    def invoke(self):
        self.toggle()
        self._run_cmd()

    def _sel_from_ui(self, ev):
        self._opts["variable"].set(self._on() if ev.get("v") else self._off(), _skip=self)
        self._run_cmd()


class Radiobutton(BaseWidget):
    _cls = "Radiobutton"

    def _init(self):
        if not isinstance(self._opts.get("variable"), Variable):
            self._opts["variable"] = StringVar()
            self._opts["variable"]._users.add(self)

    def _extra(self, d):
        d["checked"] = str(self._opts["variable"].get()) == str(self._opts.get("value", ""))

    def select(self):
        self._opts["variable"].set(self._opts.get("value", ""))

    def invoke(self):
        self.select()
        self._run_cmd()

    def _sel_from_ui(self, ev):
        self._opts["variable"].set(self._opts.get("value", ""))
        self._run_cmd()


class Scale(BaseWidget):
    _cls = "Scale"

    def _init(self):
        self._val = self._opts.get("from", 0)

    def get(self):
        v = self._opts.get("variable")
        return v.get() if isinstance(v, Variable) else self._val

    def set(self, value):
        v = self._opts.get("variable")
        if isinstance(v, Variable):
            v.set(value)
        else:
            self._val = value
            _touch(self)

    def _extra(self, d):
        d["value"] = self.get()
        d["res"] = self._opts.get("resolution", 1)

    def _sel_from_ui(self, ev):
        v = float(ev.get("v", 0))
        res = self._opts.get("resolution", 1)
        if float(res).is_integer():
            v = int(round(v))
        v2 = self._opts.get("variable")
        if isinstance(v2, Variable):
            v2.set(v, _skip=self)
        else:
            self._val = v
        cmd = self._opts.get("command")
        if callable(cmd):
            _call(cmd, str(v))


class Progressbar(BaseWidget):
    _cls = "Progressbar"

    def start(self, *a):
        pass

    stop = start

    def step(self, amount=1.0):
        self._opts["value"] = self._opts.get("value", 0) + amount
        _touch(self)


class Separator(BaseWidget):
    _cls = "Separator"


class Notebook(BaseWidget):
    _cls = "Notebook"

    def _init(self):
        self._tabs = []
        self._cur = 0

    def add(self, child, **kw):
        child._geom = {"m": "tab"}
        self._tabs.append((child, kw.get("text", "")))
        _struct()

    def forget(self, child):
        self._tabs = [t for t in self._tabs if t[0] is not child]
        child._geom = None
        _struct()

    def select(self, i=None):
        if i is None:
            return str(self._tabs[self._cur][0]) if self._tabs else ""
        if isinstance(i, int):
            self._cur = i
        else:
            for n, (c, _t) in enumerate(self._tabs):
                if c is i:
                    self._cur = n
        _touch(self)

    def index(self, i):
        return self._cur

    def tab(self, i, option=None, **kw):
        pass

    def _extra(self, d):
        d["tabs"] = [{"i": c._id, "t": t} for c, t in self._tabs]
        d["sel"] = self._cur

    def _sel_from_ui(self, ev):
        self._cur = int(ev.get("v", 0))
        self._fire("<<NotebookTabChanged>>", {})


# ------------------------------------------------------------------------ Canvas
class Canvas(_Text):
    _cls = "Canvas"
    _DEF = {"line": {"fill": "black"}, "rectangle": {"outline": "black", "fill": ""},
            "oval": {"outline": "black", "fill": ""}, "polygon": {"fill": "black", "outline": ""},
            "arc": {"outline": "black", "fill": ""}, "text": {"fill": "black"}, "image": {}}

    def _init(self):
        self._items = []
        self._nid = 0

    def _new(self, typ, args, kw):
        o = _norm_opts(kw)
        tags = o.pop("tags", ())
        tags = (tags,) if isinstance(tags, str) else tuple(tags)
        coords = _flat(args)
        opts = dict(self._DEF[typ])
        opts.update(o)
        self._nid += 1
        self._items.append({"id": self._nid, "t": typ, "c": coords, "o": opts, "tags": tags})
        _touch(self)
        return self._nid

    def create_line(self, *a, **k):
        return self._new("line", a, k)

    def create_rectangle(self, *a, **k):
        return self._new("rectangle", a, k)

    def create_oval(self, *a, **k):
        return self._new("oval", a, k)

    def create_polygon(self, *a, **k):
        return self._new("polygon", a, k)

    def create_arc(self, *a, **k):
        return self._new("arc", a, k)

    def create_text(self, *a, **k):
        return self._new("text", a, k)

    def create_image(self, *a, **k):
        return self._new("image", a, k)

    def _find(self, tag):
        if tag == "all":
            return list(self._items)
        if isinstance(tag, int) or str(tag).isdigit():
            return [i for i in self._items if i["id"] == int(tag)]
        return [i for i in self._items if tag in i["tags"]]

    find_withtag = lambda self, t: [i["id"] for i in self._find(t)]

    def find_all(self):
        return tuple(i["id"] for i in self._items)

    def delete(self, *tags):
        for t in tags:
            for it in self._find(t):
                if it in self._items:
                    self._items.remove(it)
        _touch(self)

    def move(self, tag, dx, dy):
        for it in self._find(tag):
            it["c"] = [v + (dx if n % 2 == 0 else dy) for n, v in enumerate(it["c"])]
        _touch(self)

    def coords(self, tag, *args):
        its = self._find(tag)
        if not args:
            return list(its[0]["c"]) if its else []
        for it in its:
            it["c"] = _flat(args)
        _touch(self)

    def itemconfigure(self, tag, cnf=None, **kw):
        o = _norm_opts(dict(cnf or {}, **kw))
        for it in self._find(tag):
            if "tags" in o:
                t = o["tags"]
                it["tags"] = (t,) if isinstance(t, str) else tuple(t)
            it["o"].update({k: v for k, v in o.items() if k != "tags"})
        _touch(self)

    itemconfig = itemconfigure

    def itemcget(self, tag, option):
        its = self._find(tag)
        return its[0]["o"].get(option, "") if its else ""

    def gettags(self, tag):
        its = self._find(tag)
        return its[0]["tags"] if its else ()

    def addtag_withtag(self, newtag, tag):
        for it in self._find(tag):
            it["tags"] = it["tags"] + (newtag,)

    def bbox(self, *tags):
        xs, ys = [], []
        for t in tags or ("all",):
            for it in self._find(t):
                xs += it["c"][0::2]
                ys += it["c"][1::2]
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    def tag_raise(self, tag, above=None):
        its = self._find(tag)
        self._items = [i for i in self._items if i not in its] + its
        _touch(self)

    def tag_lower(self, tag, below=None):
        its = self._find(tag)
        self._items = its + [i for i in self._items if i not in its]
        _touch(self)

    lift = tag_raise
    lower = tag_lower

    def canvasx(self, x, gridspacing=None):
        return x

    canvasy = canvasx

    def _extra(self, d):
        d["items"] = [{"id": i["id"], "t": i["t"], "c": i["c"],
                       "o": {k: _jv(v) for k, v in i["o"].items()}} for i in self._items]


# -------------------------------------------------------------------------- Меню
class Menu(BaseWidget):
    _cls = "Menu"

    def _init(self):
        self._entries = []

    def _add(self, kind, cnf, kw):
        e = dict(_norm_opts(dict(cnf or {}, **kw)), kind=kind)
        self._entries.append(e)

    def add_command(self, cnf=None, **kw):
        self._add("command", cnf, kw)

    def add_cascade(self, cnf=None, **kw):
        self._add("cascade", cnf, kw)

    def add_separator(self, cnf=None, **kw):
        self._add("separator", cnf, kw)

    def add_checkbutton(self, cnf=None, **kw):
        self._add("check", cnf, kw)

    def add_radiobutton(self, cnf=None, **kw):
        self._add("radio", cnf, kw)

    def add(self, kind, cnf=None, **kw):
        self._add(kind, cnf, kw)

    def delete(self, a, b=None):
        del self._entries[:]

    def entryconfig(self, index, **kw):
        self._entries[int(index)].update(_norm_opts(kw))

    entryconfigure = entryconfig

    def post(self, *a):
        pass

    tk_popup = post

    def _items_ser(self):
        out = []
        for n, e in enumerate(self._entries):
            if e["kind"] == "separator":
                out.append({"sep": 1})
                continue
            label = e.get("label", "")
            v = e.get("variable")
            if e["kind"] == "check":
                on = isinstance(v, Variable) and v.get() == e.get("onvalue", 1)
                label = ("\u2611 " if on else "\u2610 ") + label
            elif e["kind"] == "radio":
                on = isinstance(v, Variable) and str(v.get()) == str(e.get("value", ""))
                label = ("\u25c9 " if on else "\u25cb ") + label
            out.append({"l": label, "n": n, "id": self._id})
        return out

    def _menu_ser(self):
        bar = []
        for e in self._entries:
            sub = e.get("menu")
            if e["kind"] == "cascade" and isinstance(sub, Menu):
                bar.append({"l": e.get("label", ""), "items": sub._items_ser()})
            elif e["kind"] == "command":
                bar.append({"l": e.get("label", ""), "items": [], "n": self._entries.index(e), "id": self._id})
        return bar

    def _invoke_item(self, n):
        e = self._entries[n]
        v = e.get("variable")
        if e["kind"] == "check" and isinstance(v, Variable):
            v.set(e.get("offvalue", 0) if v.get() == e.get("onvalue", 1) else e.get("onvalue", 1))
        elif e["kind"] == "radio" and isinstance(v, Variable):
            v.set(e.get("value", ""))
        cmd = e.get("command")
        if callable(cmd):
            _call(cmd)
        _touch(self.winfo_toplevel())


class Menubutton(Button):
    pass


class Font:
    def __init__(self, root=None, font=None, name=None, exists=False, **kw):
        self.family = kw.get("family", "Helvetica")
        self.size = kw.get("size", 10)
        self.weight = kw.get("weight", "normal")
        self.slant = kw.get("slant", "roman")
        self.underline = kw.get("underline", 0)

    def _js_font(self):
        st = []
        if self.weight == "bold":
            st.append("bold")
        if self.slant == "italic":
            st.append("italic")
        if self.underline:
            st.append("underline")
        return [self.family, self.size, " ".join(st)]

    def measure(self, text):
        return int(len(text) * abs(self.size) * 0.6)

    def metrics(self, *a):
        return abs(self.size) * 1.3

    def actual(self, *a):
        return {"family": self.family, "size": self.size, "weight": self.weight}

    def configure(self, **kw):
        self.__dict__.update(kw)

    config = configure


__all__ = [n for n, v in list(globals().items()) if not n.startswith("_") and not isinstance(v, type(sys))]
