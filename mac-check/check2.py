"""Checks New Video Layer from File and the channel names in a running PhotoCraft. Usage: check2.py PORT TOKEN_FILE FOLDER"""
import json, sys, time
from control import Control

c = Control(int(sys.argv[1]), open(sys.argv[2]).read().strip())
ex = lambda command, **p: c("engine.execute", command=command, params=p)
menu = lambda name: c("ui.menu.invoke", id=name)
layers = lambda: ex("layer.list")["layers"]
names = lambda: [l["name"] for l in layers()]
layer = lambda n: next(l for l in layers() if l["name"] == n)
pause = lambda: time.sleep(0.8)

def close_dialog(name):
    """Presses `name` until no dialog is open: a dialog's first Escape only leaves its field."""
    for _ in range(3):
        try: c("ui.key", key=name)
        except RuntimeError as e: print("   key", name, str(e)[:120])  # the dialog closed while the key was queued
        time.sleep(1.2)
        if not c("ui.inspect")["dialogs"]: return

def tree():
    out = []
    def walk(ls):
        for l in ls: out.append(l); walk(l.get("children") or [])
    walk(ex("document.inspect")["layers"]); return out
def new(**p): ex("file.new", **{"width": 600, "height": 400, "resolution": 72, **p})
def select(*ns):
    for i, n in enumerate(ns): ex("layer.select", layer=layer(n)["id"], mode="add" if i else "replace")
def enabled(cid):
    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == cid: yield o.get("enabled")
            for v in o.values(): yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    return next(walk(c("ui.menu.list")), None)
def dialog_text():
    i = c("ui.inspect"); return json.dumps(i.get("dialogs") or i.get("dialog") or i.get("modal") or "")

folder, NEW = sys.argv[3], "layer.videoLayers.newVideoLayerFromFile"

def footage():
    """A three-frame GIF made by the app itself."""
    new(); ex("layer.new.layer", name="Dot"); ex("edit.fill", color="#e07020"); ex("timeline.create", duration=3, fps=30)
    ex("file.export.renderVideo", dir=folder, format="gif", name="clip")
    import glob; return glob.glob(folder + "/*.gif")[0]
gif = footage()
clip = lambda: ex("timeline.info")["timeline"]["tracks"][0]["clip"]
def start():
    new(); ex("timeline.create", duration=30, fps=30); ex("timeline.setFrame", frame=29); r = ex(NEW, path=gif)
    got = clip(), ex("timeline.info")["timeline"]["duration"]; ex("layer.setProps", layer=layer("Background")["id"], visible=False)
    seen = []
    for f in (0, 28, 29, 31): ex("timeline.setFrame", frame=f); seen.append(ex("layer.list")["layers"][0].get("bounds") or ex("document.inspect")["layers"][0].get("bounds"))
    c("ui.menu.invoke", id="window.panel.timeline"); pause()
    return got == ({"start": 29, "length": 3}, 32) and not any(seen[0:2]) or got == ({"start": 29, "length": 3}, 32) and seen[0] != seen[2], (got, seen)
def undo():
    ex("edit.undo"); 
    while len(names()) > 1: ex("edit.undo")
    return ex("timeline.info")["timeline"]["duration"] == 30, ex("timeline.info")["timeline"]["duration"]
def group():
    new(); ex("layer.new.group", name="G"); ex("layer.new.layer", name="In"); select("G"); ex(NEW, path=gif); pause()
    top = [l["name"] for l in ex("document.inspect")["layers"]]; return len(top) == 3 and "G" in top, top
def name():
    new(); ex(NEW, path=gif); ex(NEW, path=gif); got = names(); return {"Layer 1", "Layer 2"} <= set(got), got
def modes():
    new(); on = enabled(NEW); ex("image.mode.indexedColor"); indexed = enabled(NEW)
    new(); ex("image.mode.grayscale"); ex("image.mode.bitmap", method="threshold"); bitmap = enabled(NEW)
    return (on, indexed, bitmap) == (True, False, False), (on, indexed, bitmap)
def alpha():
    new(); [ex("channel.new", name=n) for n in ("Alpha 2", "Alpha 3")]; menu("channel.new"); pause()
    offered = json.dumps(c("ui.inspect")["dialogs"]); close_dialog("Escape"); ex("channel.new", name="")
    got = [ch["name"] for ch in ex("channel.list")["channels"] if "Alpha" in ch["name"]]
    return got == ["Alpha 2", "Alpha 3", "Alpha 4"] and (offered == "[]" or "Alpha 4" in offered), (got, offered[:200])

close_dialog("Escape")
failed = 0
for title, check in [("31263 start", start), ("31263 undo", undo), ("31253 group", group), ("31247 name", name), ("31255 modes", modes), ("31187 alpha", alpha)]:
    try: ok, info = check()
    except Exception as e: ok, info = False, repr(e)[:400]
    failed += ok is False
    print({True: "OK  ", False: "FAIL", None: "LOOK"}[ok], title, info, flush=True)
print("failed:", failed)
