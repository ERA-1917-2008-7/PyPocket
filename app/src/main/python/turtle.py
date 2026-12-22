"""Упрощённый turtle поверх tkinter-слоя PyPocket (рисует мгновенно)."""
import math

import tkinter as _tk

_W, _H = 360, 480
_st = {"root": None, "cv": None, "mode": 1.0, "turtle": None}


def _cv():
    r = _st["root"]
    if _st["cv"] is None or r is None or not r._alive:
        r = _tk.Tk()
        r.title("Turtle")
        c = _tk.Canvas(r, width=_W, height=_H, bg="white")
        c.pack()
        _st["root"], _st["cv"] = r, c
    return _st["cv"]


def _col(*a):
    if len(a) == 1:
        a = a[0]
    if isinstance(a, (tuple, list)) and len(a) == 3:
        m = _st["mode"]
        return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(x * 255.0 / m)))) for x in a)
    return a


class Terminator(Exception):
    pass


class Turtle:
    def __init__(self, shape="classic", undobuffersize=1000, visible=True):
        self._cv = _cv()
        self._x = self._y = 0.0
        self._h = 0.0
        self._down = True
        self._pc = self._fc = "black"
        self._size = 1
        self._vis = visible
        self._fid = None
        self._poly = []
        self._mid = None
        self._upd()

    # --- служебное
    def _p(self, x, y):
        return (_W / 2.0 + x, _H / 2.0 - y)

    def _upd(self):
        if self._mid is not None:
            self._cv.delete(self._mid)
            self._mid = None
        if not self._vis:
            return
        r = math.radians(self._h)
        c, s = math.cos(r), math.sin(r)
        pts = [(self._x + 12 * c, self._y + 12 * s),
               (self._x - 6 * c - 5 * s, self._y - 6 * s + 5 * c),
               (self._x - 6 * c + 5 * s, self._y - 6 * s - 5 * c)]
        flat = [v for p in pts for v in self._p(*p)]
        self._mid = self._cv.create_polygon(*flat, fill=self._fc, outline=self._pc)

    def _go(self, x, y):
        if self._down:
            a, b = self._p(self._x, self._y), self._p(x, y)
            self._cv.create_line(a[0], a[1], b[0], b[1], fill=self._pc, width=self._size)
        self._x, self._y = x, y
        if self._fid is not None:
            self._poly.append(self._p(x, y))
        self._upd()

    # --- движение
    def forward(self, d):
        r = math.radians(self._h)
        self._go(self._x + d * math.cos(r), self._y + d * math.sin(r))

    fd = forward

    def backward(self, d):
        self.forward(-d)

    bk = back = backward

    def left(self, a):
        self._h = (self._h + a) % 360.0
        self._upd()

    lt = left

    def right(self, a):
        self.left(-a)

    rt = right

    def goto(self, x, y=None):
        if y is None:
            x, y = x
        self._go(float(x), float(y))

    setpos = setposition = goto

    def setx(self, x):
        self._go(float(x), self._y)

    def sety(self, y):
        self._go(self._x, float(y))

    def setheading(self, a):
        self._h = float(a) % 360.0
        self._upd()

    seth = setheading

    def home(self):
        self.goto(0, 0)
        self.setheading(0)

    def circle(self, radius, extent=None, steps=None):
        if extent is None:
            extent = 360
        frac = abs(extent) / 360.0
        if steps is None:
            steps = 1 + int(min(11 + abs(radius) / 6.0, 59.0) * frac)
        w = 1.0 * extent / steps
        w2 = 0.5 * w
        ln = 2.0 * radius * math.sin(math.radians(w2))
        if radius < 0:
            ln, w, w2 = -ln, -w, -w2
        self.left(w2)
        for _ in range(steps):
            self.forward(ln)
            self.left(w)
        self.left(-w2)

    def dot(self, size=None, *color):
        size = size or max(self._size + 4, 2 * self._size)
        x, y = self._p(self._x, self._y)
        c = _col(*color) if color else self._pc
        self._cv.create_oval(x - size / 2.0, y - size / 2.0, x + size / 2.0, y + size / 2.0, fill=c, outline=c)
        self._upd()

    def write(self, arg, move=False, align="left", font=("Arial", 8, "normal")):
        x, y = self._p(self._x, self._y)
        anchor = {"left": "sw", "center": "s", "right": "se"}.get(align, "sw")
        self._cv.create_text(x, y, text=str(arg), fill=self._pc, font=font, anchor=anchor)
        self._upd()

    # --- перо и цвет
    def penup(self):
        self._down = False

    pu = up = penup

    def pendown(self):
        self._down = True

    pd = down = pendown

    def isdown(self):
        return self._down

    def pensize(self, w=None):
        if w is None:
            return self._size
        self._size = w

    width = pensize

    def pencolor(self, *c):
        if not c:
            return self._pc
        self._pc = _col(*c)
        self._upd()

    def fillcolor(self, *c):
        if not c:
            return self._fc
        self._fc = _col(*c)
        self._upd()

    def color(self, *c):
        if not c:
            return (self._pc, self._fc)
        if len(c) == 1:
            self._pc = self._fc = _col(c[0])
        elif len(c) == 2:
            self._pc, self._fc = _col(c[0]), _col(c[1])
        else:
            self._pc = self._fc = _col(*c)
        self._upd()

    def begin_fill(self):
        self._poly = [self._p(self._x, self._y)]
        p = self._poly[0]
        self._fid = self._cv.create_polygon(p[0], p[1], p[0], p[1], p[0], p[1], fill=self._fc, outline="")

    def end_fill(self):
        if self._fid is not None and len(self._poly) > 2:
            self._cv.coords(self._fid, *[v for p in self._poly for v in p])
            self._cv.itemconfigure(self._fid, fill=self._fc)
        self._fid = None
        self._upd()

    def filling(self):
        return self._fid is not None

    # --- состояние
    def hideturtle(self):
        self._vis = False
        self._upd()

    ht = hideturtle

    def showturtle(self):
        self._vis = True
        self._upd()

    st = showturtle

    def isvisible(self):
        return self._vis

    def position(self):
        return (self._x, self._y)

    pos = position

    def xcor(self):
        return self._x

    def ycor(self):
        return self._y

    def heading(self):
        return self._h

    def distance(self, x, y=None):
        if y is None:
            x, y = x
        return math.hypot(x - self._x, y - self._y)

    def towards(self, x, y=None):
        if y is None:
            x, y = x
        return math.degrees(math.atan2(y - self._y, x - self._x)) % 360.0

    def clear(self):
        self._cv.delete("all")
        self._mid = self._fid = None
        self._upd()

    def reset(self):
        self.clear()
        self._x = self._y = self._h = 0.0
        self._pc = self._fc = "black"
        self._size = 1
        self._down = True
        self._upd()

    def speed(self, s=None):
        return 0

    def shape(self, name=None):
        return "classic"

    shapesize = turtlesize = stamp = undo = tracer = delay = speed


Pen = RawTurtle = RawPen = Turtle


class _Screen:
    def bgcolor(self, *c):
        if not c:
            return _cv().cget("bg")
        _cv().configure(bg=_col(*c))

    def title(self, t):
        _cv()
        _st["root"].title(t)

    def setup(self, width=_W, height=_H, startx=None, starty=None):
        global _W, _H
        _W = int(width) if width > 1 else _W
        _H = int(height) if height > 1 else _H
        _cv().configure(width=_W, height=_H)

    def screensize(self, canvwidth=None, canvheight=None, bg=None):
        if canvwidth:
            self.setup(canvwidth, canvheight or _H)
        if bg:
            self.bgcolor(bg)
        return (_W, _H)

    def colormode(self, c=None):
        if c is None:
            return _st["mode"]
        _st["mode"] = float(c)

    def tracer(self, n=None, delay=None):
        return 1

    delay = tracer

    def update(self):
        _tk._flush()

    def listen(self, *a):
        pass

    def onkey(self, fun, key):
        _cv()
        _st["root"].bind("<Key-%s>" % key, lambda e: fun())

    onkeypress = onkeyrelease = onkey

    def onscreenclick(self, fun, btn=1, add=None):
        _cv().bind("<Button-%d>" % btn, lambda e: fun(e.x - _W / 2.0, _H / 2.0 - e.y))

    onclick = onscreenclick

    def ontimer(self, fun, t=0):
        _cv()
        _st["root"].after(t, fun)

    def mainloop(self):
        _cv()
        _tk.mainloop()

    done = mainloop

    def exitonclick(self):
        self.onscreenclick(lambda x, y: _st["root"].destroy())
        self.mainloop()

    def bye(self):
        if _st["root"] is not None and _st["root"]._alive:
            _st["root"].destroy()

    def window_width(self):
        return _W

    def window_height(self):
        return _H

    def clearscreen(self):
        _cv().delete("all")

    clear = resetscreen = reset = clearscreen

    def textinput(self, title, prompt):
        from tkinter import simpledialog
        return simpledialog.askstring(title, prompt)

    def numinput(self, title, prompt, default=None, minval=None, maxval=None):
        from tkinter import simpledialog
        return simpledialog.askfloat(title, prompt, initialvalue=default)


_screen = _Screen()


def Screen():
    return _screen


TurtleScreen = Screen


def _t():
    t = _st["turtle"]
    r = _st["root"]
    if t is None or r is None or not r._alive:
        t = _st["turtle"] = Turtle()
    return t


for _n in ("forward fd backward back bk left lt right rt goto setpos setposition setx sety setheading seth home "
           "circle dot write penup pu up pendown pd down isdown pensize width pencolor fillcolor color "
           "begin_fill end_fill filling hideturtle ht showturtle st isvisible position pos xcor ycor heading "
           "distance towards clear reset speed shape shapesize turtlesize stamp undo").split():
    globals()[_n] = (lambda n: lambda *a, **k: getattr(_t(), n)(*a, **k))(_n)

for _n in ("bgcolor title setup screensize colormode tracer delay update listen onkey onkeypress onkeyrelease "
           "onscreenclick onclick ontimer mainloop done exitonclick bye window_width window_height "
           "clearscreen resetscreen textinput numinput").split():
    globals()[_n] = getattr(_screen, _n)
