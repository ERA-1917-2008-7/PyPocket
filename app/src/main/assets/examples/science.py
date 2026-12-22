# scipy, scikit-learn, sympy
import numpy as np
import sympy as sp
from scipy import integrate, optimize
from sklearn.linear_model import LinearRegression

x = sp.symbols("x")
print("sympy:", sp.diff(sp.sin(x) * x ** 2, x))

print("scipy интеграл sin(x) на [0, pi]:", integrate.quad(np.sin, 0, np.pi)[0])
print("scipy корень x^2-2:", optimize.brentq(lambda v: v * v - 2, 0, 2))

X = np.arange(10).reshape(-1, 1)
y = 3 * X.ravel() + 1
m = LinearRegression().fit(X, y)
print("sklearn: коэффициент =", m.coef_[0], "свободный член =", m.intercept_)
