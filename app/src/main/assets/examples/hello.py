# PyPocket: ввод, numpy, pandas
import sys

import numpy as np
import pandas as pd

print("Python", sys.version.split()[0])
name = input("Как вас зовут? ")
print("Привет,", name)

a = np.arange(1, 6)
print("numpy:", a, "сумма =", a.sum(), "среднее =", a.mean())

df = pd.DataFrame({"x": a, "x²": a ** 2})
print(df)
