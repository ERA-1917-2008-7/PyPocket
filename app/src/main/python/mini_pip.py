"""Мини-pip: ставит чисто-Python пакеты с PyPI прямо на телефоне."""
import importlib
import importlib.metadata as md
import io
import json
import sys
import urllib.request
import zipfile
from email.parser import Parser

SITE = None
_UA = {"User-Agent": "PyPocket"}
_done = set()


def _get(url, timeout=40):
    with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=timeout) as r:
        return r.read()


def _installed(name):
    try:
        return md.version(name)
    except Exception:
        return None


def _pick(req):
    from packaging.specifiers import SpecifierSet
    from packaging.version import InvalidVersion, Version
    data = json.loads(_get("https://pypi.org/pypi/%s/json" % req.name).decode("utf-8"))
    py = "%d.%d.%d" % sys.version_info[:3]
    best = None
    for ver, files in data.get("releases", {}).items():
        try:
            v = Version(ver)
        except InvalidVersion:
            continue
        if v.is_prerelease or v.is_devrelease:
            continue
        if req.specifier and not req.specifier.contains(v):
            continue
        for f in files:
            if f.get("yanked") or not f["filename"].endswith("-none-any.whl"):
                continue
            rp = f.get("requires_python")
            if rp:
                try:
                    if not SpecifierSet(rp).contains(py):
                        continue
                except Exception:
                    pass
            if best is None or v > best[0]:
                best = (v, f)
    if best is None:
        raise RuntimeError(
            "нет чистого Python-колеса для «%s» (пакеты с нативным кодом нужно "
            "добавить в app/build.gradle.kts и пересобрать приложение)" % req.name)
    return best


def install(spec):
    from packaging.requirements import Requirement
    req = Requirement(spec)
    key = req.name.lower().replace("_", "-")
    if key in _done:
        return
    _done.add(key)
    cur = _installed(req.name)
    if cur and (not req.specifier or req.specifier.contains(cur, prereleases=True)):
        print("  уже установлен: %s %s" % (req.name, cur))
        return
    v, f = _pick(req)
    print("  загрузка %s %s ..." % (req.name, v))
    z = zipfile.ZipFile(io.BytesIO(_get(f["url"], 120)))
    deps = []
    meta = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
    if meta:
        m = Parser().parsestr(z.read(meta[0]).decode("utf-8", "replace"))
        for line in m.get_all("Requires-Dist") or []:
            try:
                r2 = Requirement(line)
            except Exception:
                continue
            if r2.marker is not None and not r2.marker.evaluate({"extra": ""}):
                continue
            deps.append(r2)
    z.extractall(SITE)
    importlib.invalidate_caches()
    for r2 in deps:
        install(str(r2))


def cli(args):
    cmd = args[0] if args else "help"
    if cmd == "install":
        names = [a for a in args[1:] if not a.startswith("-")]
        if not names:
            print("использование: pip install имя[==версия] ...")
            return
        _done.clear()
        for n in names:
            try:
                install(n)
            except Exception as e:
                print("Ошибка: %s - %s" % (n, e), file=sys.stderr)
        print("Готово.")
    elif cmd == "list":
        rows = sorted(((d.metadata["Name"] or "?"), d.version) for d in md.distributions())
        for n, v in rows:
            print("%-28s %s" % (n, v))
    else:
        print("pip install <пакет> | pip list   (только чисто-Python пакеты)")
