from tkinter import Font

NORMAL = "normal"; BOLD = "bold"; ITALIC = "italic"; ROMAN = "roman"


def families(root=None, displayof=None):
    return ("Helvetica", "Times", "Courier")


def nametofont(name, root=None):
    return Font(family="Helvetica", size=10)
