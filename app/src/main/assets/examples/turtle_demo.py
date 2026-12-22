# turtle: рисунок появится на вкладке «ОКНО»
import turtle

t = turtle.Turtle()
t.pensize(2)
colors = ["red", "orange", "gold", "green", "blue", "purple"]
for i in range(120):
    t.pencolor(colors[i % 6])
    t.forward(i * 2)
    t.left(59)
turtle.done()
