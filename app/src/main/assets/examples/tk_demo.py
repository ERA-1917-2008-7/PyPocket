# tkinter: окно рисуется на вкладке «ОКНО»
import tkinter as tk
from tkinter import messagebox

root = tk.Tk()
root.title("Счётчик")

count = tk.IntVar(value=0)
name = tk.StringVar()

tk.Label(root, text="Счётчик", font=("Arial", 18, "bold")).pack(pady=8)
tk.Label(root, textvariable=count, font=("Arial", 32)).pack()

def plus():
    count.set(count.get() + 1)

def hello():
    messagebox.showinfo("Привет", "Привет, " + (name.get() or "незнакомец") + "!")

tk.Button(root, text="+1", width=10, command=plus).pack(pady=4)
tk.Entry(root, textvariable=name).pack(pady=4)
tk.Button(root, text="Поздороваться", command=hello).pack(pady=4)

canvas = tk.Canvas(root, width=220, height=80, bg="white")
canvas.pack(pady=8)
ball = canvas.create_oval(10, 20, 50, 60, fill="tomato")

def move():
    canvas.move(ball, 4, 0)
    if canvas.coords(ball)[2] > 220:
        canvas.move(ball, -210, 0)
    root.after(40, move)

move()
root.mainloop()
