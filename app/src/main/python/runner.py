"""Исполнитель кода PyPocket: запуск файлов, REPL, stdin/stdout, остановка."""
import builtins
import codeop
import ctypes
import io
import os
import queue
import sys
import threading
import time
import traceback

_bridge = None
_scripts = None
_thread = None
_ns = {"__name__": "__main__", "__doc__": None}
_repl_buf = []
_stdin_q = queue.Queue()
_CANCEL = object()
_waiting = False
_pil_done = False


class _Buf:
    def __init__(self, out):
        self._o = out

    def write(self, b):
        self._o.write(bytes(b).decode("utf-8", "replace"))
        return len(b)

    def flush(self):
        pass


class _Out:
    encoding = "utf-8"
    errors = "strict"

    def __init__(self, err):
        self._err = err
        self.buffer = _Buf(self)

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        if s:
            _bridge.write(s, self._err)
        return len(s)

    def writelines(self, lines):
        for ln in lines:
            self.write(ln)

    def flush(self):
        pass

    def isatty(self):
        return False

    def writable(self):
        return True

    def readable(self):
        return False

    def fileno(self):
        raise io.UnsupportedOperation("fileno")


class _In:
    encoding = "utf-8"

    def readline(self, size=-1):
        return _read_line() + "\n"

    def read(self, size=-1):
        return self.readline()

    def isatty(self):
        return False

    def readable(self):
        return True

    def writable(self):
        return False

    def fileno(self):
        raise io.UnsupportedOperation("fileno")

    def __iter__(self):
        return self

    def __next__(self):
        return self.readline()


def _read_line():
    global _waiting
    _waiting = True
    _bridge.inputWait(True)
    try:
        item = _stdin_q.get()
    finally:
        _waiting = False
        _bridge.inputWait(False)
    if item is _CANCEL:
        raise KeyboardInterrupt
    return item


def _input(prompt=""):
    if prompt:
        sys.stdout.write(str(prompt))
    return _read_line()


def setup(bridge, files_dir):
    global _bridge, _scripts
    _bridge = bridge
    _scripts = os.path.join(files_dir, "scripts")
    site = os.path.join(files_dir, "site-packages")
    cache = os.path.join(files_dir, "cache")
    for d in (_scripts, site, cache):
        os.makedirs(d, exist_ok=True)
    if site not in sys.path:
        sys.path.append(site)
    os.environ["MPLBACKEND"] = "module://mpl_backend_pp"
    os.environ["MPLCONFIGDIR"] = os.path.join(cache, "mpl")
    os.chdir(_scripts)
    sys.stdout = _Out(False)
    sys.stderr = _Out(True)
    sys.stdin = _In()
    builtins.input = _input
    import _gui
    import mini_pip
    _gui.set_bridge(bridge)
    mini_pip.SITE = site
    print("Python %s  |  pip install <пакет> — установка чисто-Python пакетов" % sys.version.split()[0])


def deliver(line):
    _stdin_q.put(line)


def stop():
    if _waiting:
        _stdin_q.put(_CANCEL)
        return
    t = _thread
    if t is not None and t.is_alive():
        ctypes.pythonapi.PyThreadState_SetAsyncExc(
            ctypes.c_ulong(t.ident), ctypes.py_object(KeyboardInterrupt))


def _print_exc():
    et, ev, tb = sys.exc_info()
    while tb is not None and tb.tb_frame.f_code.co_filename == _THIS:
        tb = tb.tb_next
    sys.stderr.write("".join(traceback.format_exception(et, ev, tb)))


_THIS = _print_exc.__code__.co_filename


def _is_user_mod(m):
    f = getattr(m, "__file__", None)
    return bool(f) and isinstance(f, str) and f.startswith(_scripts + os.sep)


def _hook_pil():
    global _pil_done
    if _pil_done:
        return
    _pil_done = True
    try:
        import types
        import tkinter
        from PIL import ImageShow
        import PIL
        import _gui

        class _Viewer(ImageShow.Viewer):
            def show_image(self, image, **options):
                b = io.BytesIO()
                image.save(b, "PNG")
                _gui.send_image(b.getvalue())
                return True

        ImageShow.register(_Viewer(), -1)

        class PhotoImage(tkinter.PhotoImage):
            def __init__(self, image=None, size=None, **kw):
                b = io.BytesIO()
                image.save(b, "PNG")
                tkinter.PhotoImage.__init__(self, data=b.getvalue())

        m = types.ModuleType("PIL.ImageTk")
        m.PhotoImage = PhotoImage
        sys.modules["PIL.ImageTk"] = m
        PIL.ImageTk = m
    except Exception:
        pass


def _prepare():
    import _gui
    for n in [n for n, m in list(sys.modules.items())
              if n == "tkinter" or n.startswith("tkinter.") or n == "turtle" or _is_user_mod(m)]:
        sys.modules.pop(n, None)
    try:
        while True:
            _stdin_q.get_nowait()
    except queue.Empty:
        pass
    _gui.reset()
    _hook_pil()


def _finish_gui():
    tk = sys.modules.get("tkinter")
    if tk is not None:
        try:
            tk._final_flush()
        except Exception:
            pass


def _run_file(path):
    ok = True
    t0 = time.time()
    g = {"__name__": "__main__", "__file__": path, "__builtins__": builtins, "__doc__": None}
    try:
        _prepare()
        with open(path, encoding="utf-8") as f:
            src = f.read()
        d = os.path.dirname(path)
        os.chdir(d)
        if d not in sys.path:
            sys.path.insert(0, d)
        sys.argv = [path]
        exec(compile(src, path, "exec"), g)
    except SystemExit as e:
        if e.code not in (None, 0):
            ok = False
            sys.stderr.write("SystemExit: %s\n" % (e.code,))
    except KeyboardInterrupt:
        ok = False
        sys.stderr.write("\nПрервано (KeyboardInterrupt)\n")
    except BaseException:
        ok = False
        _print_exc()
    finally:
        _ns.clear()
        _ns.update(g)
        _finish_gui()
    sys.stdout.write("\n— завершено за %.2f с —\n" % (time.time() - t0))
    return ok, False


def _run_repl(line):
    s = line.strip()
    if not _repl_buf:
        if not s:
            return True, False
        if s == "pip" or s.startswith("pip ") or s.startswith("!pip"):
            import mini_pip
            mini_pip.cli(s.lstrip("!").split()[1:])
            return True, False
    _repl_buf.append(line)
    try:
        code = codeop.compile_command("\n".join(_repl_buf), "<console>", "single")
    except (SyntaxError, OverflowError, ValueError):
        _repl_buf.clear()
        _print_exc()
        return True, False
    if code is None:
        return True, True
    _repl_buf.clear()
    try:
        exec(code, _ns)
    except SystemExit:
        pass
    except KeyboardInterrupt:
        sys.stderr.write("KeyboardInterrupt\n")
    except BaseException:
        _print_exc()
    return True, False


def _worker(fn, arg):
    ok, more = False, False
    try:
        ok, more = fn(arg)
    finally:
        _bridge.done(bool(ok), bool(more))


def _start(fn, arg):
    global _thread
    _thread = threading.Thread(target=_worker, args=(fn, arg), daemon=True, name="user")
    _thread.start()


def start_file(path):
    _start(_run_file, path)


def start_repl(line):
    _start(_run_repl, line)
