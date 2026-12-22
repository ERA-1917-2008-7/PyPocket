# matplotlib: график появится на вкладке «ОКНО»
import matplotlib.pyplot as plt
import numpy as np

x = np.linspace(0, 2 * np.pi, 200)
plt.plot(x, np.sin(x), label="sin")
plt.plot(x, np.cos(x), label="cos")
plt.grid(True)
plt.legend()
plt.title("matplotlib")
plt.show()
