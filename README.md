# PyPocket — Python на Android

Редактор + консоль + REPL + окно GUI. Python 3.10 (Chaquopy), минималистичный тёмный интерфейс.

## Сборка в GitHub
1. Создайте репозиторий, загрузите все файлы проекта (папки `.github`, `app` и файлы в корне).
2. Вкладка **Actions** → **Build APK** → **Run workflow** (или просто сделайте push).
3. Когда сборка завершится, скачайте артефакт **PyPocket-debug-apk** и установите `app-debug.apk`.
Первая сборка долгая (скачиваются numpy, scipy, pandas, matplotlib, scikit-learn).

## Вкладки
- **КОД** — редактор с подсветкой, автоотступом и панелью символов. ▶ запускает файл, ■ останавливает
  (второе нажатие ■ — полный перезапуск приложения).
- **КОНСОЛЬ** — вывод программы, `input()`, и интерактивный REPL (`>>>`), когда программа не запущена.
  После запуска файла его переменные доступны в REPL.
- **ОКНО** — tkinter / turtle / matplotlib (`plt.show()`) / PIL (`Image.show()`).
- **ФАЙЛЫ** — свои скрипты (долгое нажатие: переименовать/удалить).

## Библиотеки
Встроены: стандартная библиотека Python, numpy, scipy, pandas, matplotlib, scikit-learn, pillow,
sympy, requests, beautifulsoup4, networkx.
- Чисто-Python пакеты ставятся прямо в приложении: в консоли `pip install имя`.
- Пакеты с нативным кодом (C/C++) под Android нужно добавлять в сборку: строка `install "имя"` в
  `app/build.gradle` (только то, что есть в репозитории Chaquopy: https://chaquo.com/pypi-13.1/).

## Ограничения (честно)
- Настоящих `tkinter` и `turtle` на Android нет. Здесь их заменяют совместимые реализации: окна
  отрисовываются в WebView. Поддержаны основные виджеты (Frame, Label, Button, Entry, Text, Canvas,
  Listbox, Checkbutton, Radiobutton, Scale, Spinbox, ttk.Combobox/Notebook/Progressbar, Menu, Toplevel),
  pack/grid/place, bind, after, переменные, messagebox/simpledialog. Нет: ttk.Treeview, tag_bind у
  Canvas, перетаскивания и т.п. turtle рисует мгновенно (без анимации).
- Другие GUI-фреймворки (PyQt, Kivy, pygame) не работают.
- `multiprocessing`, `curses`, `subprocess` с внешними программами — ограничены Android.
- Пакеты вроде torch, tensorflow, opencv под эту сборку не подключены.
