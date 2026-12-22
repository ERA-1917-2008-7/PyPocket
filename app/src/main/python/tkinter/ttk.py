"""Минимальный ttk поверх tkinter-слоя PyPocket."""
from tkinter import (Button, Checkbutton, Combobox, Entry, Frame, Label, LabelFrame, Menubutton,  # noqa: F401
                     Notebook, OptionMenu, Progressbar, Radiobutton, Scale, Scrollbar, Separator, Spinbox)

Labelframe = LabelFrame
Panedwindow = PanedWindow = Frame
Sizegrip = Frame


class Style:
    def __init__(self, master=None):
        pass

    def configure(self, *a, **k):
        return None

    map = layout = element_create = configure

    def theme_use(self, name=None):
        return "default"

    def theme_names(self):
        return ("default",)

    def lookup(self, *a, **k):
        return ""
