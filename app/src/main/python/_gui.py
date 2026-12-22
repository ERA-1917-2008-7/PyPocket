"""Мост между Python и окном GUI (WebView) приложения PyPocket."""
import base64
import json
import queue

events = queue.Queue()
screen = [400, 800]
_bridge = None


def set_bridge(b):
    global _bridge
    _bridge = b


def send(obj):
    if _bridge is not None:
        _bridge.gui(json.dumps(obj, default=str, ensure_ascii=False))


def push_event(s):
    """Вызывается из Kotlin: событие от WebView."""
    ev = json.loads(s)
    if ev.get("e") == "win":
        screen[0], screen[1] = ev.get("w", 400), ev.get("h", 800)
        return
    events.put(ev)


def reset():
    try:
        while True:
            events.get_nowait()
    except queue.Empty:
        pass
    if _bridge is not None:
        _bridge.guiReset()


def send_image(png):
    send({"k": "img", "d": base64.b64encode(png).decode("ascii")})
