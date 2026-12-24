"""Checks New Video Layer from File and the channel names in a running PhotoCraft. Usage: check2.py PORT TOKEN_FILE FOLDER CLI

The app gives automation no access to files by path, so photocraft-cli makes the video layers and the app opens one."""
import json, subprocess, sys, time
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

folder, cli, NEW = sys.argv[3], sys.argv[4], "layer.videoLayers.newVideoLayerFromFile"
PAGE = json.dumps({"width": 600, "height": 400, "resolution": 72})

def run(*steps, open_=None, out=None):
    """The answers of `steps`, each a command or a (command, params) pair, on a new page or on the file `open_`."""
    args = [cli, "run", *([open_] if open_ else ["--new", PAGE])]
    for step in steps:
        command, params = step if isinstance(step, tuple) else (step, {})
        args += ["--cmd", command, "--params", json.dumps(params)]
    done = subprocess.run(args + (["--out", out] if out else []), capture_output=True, text=True)
    if done.returncode: raise RuntimeError(done.stderr[-300:])
    return [json.loads(line)["result"] for line in done.stdout.splitlines() if line.startswith("{")]

def idat(png):
    """The pixels of a PNG, still compressed, without its metadata."""
    at, out = 8, b""
    while at < len(png):
        size = int.from_bytes(png[at:at + 4], "big")
        if png[at + 4:at + 8] == b"IDAT": out += png[at + 8:at + 8 + size]
        at += size + 12
    return out
def picture(document, frame):
    path = f"{folder}/frame{frame}.png"
    run(("timeline.setFrame", {"frame": frame}), open_=document, out=path); return idat(open(path, "rb").read())

gif, saved = folder + "/Untitled.gif", folder + "/start.pcraft"
run(("layer.new.layer", {"name": "Dot"}), ("edit.fill", {"color": "#e07020"}), ("timeline.create", {"duration": 3, "fps": 30}),
    ("file.export.renderVideo", {"dir": folder, "format": "gif"}))
add = (NEW, {"path": gif})

def start():
    info = run(("timeline.create", {"duration": 30, "fps": 30}), ("timeline.setFrame", {"frame": 29}), add, "timeline.info", out=saved)[-1]["timeline"]
    pictures = [picture(saved, frame) for frame in (0, 28, 29, 31)]
    got = info["tracks"][0]["clip"], info["duration"], [p != pictures[0] for p in pictures]
    return got == ({"start": 29, "length": 3}, 32, [False, False, True, True]), got
def undo():
    got = run(("timeline.create", {"duration": 30, "fps": 30}), ("timeline.setFrame", {"frame": 29}), add, "edit.undo", "timeline.info")[-1]["timeline"]
    return got["duration"] == 30, got["duration"]
def group():
    top = [l["name"] for l in run(("layer.new.group", {"name": "G"}), add, "document.inspect")[-1]["layers"]]
    return len(top) == 3 and "G" in top, top
def name():
    got = [l["name"] for l in run(add, add, "layer.list")[-1]["layers"]]; return {"Layer 1", "Layer 2"} <= set(got), got
def panel():
    """Leaves the Timeline panel open with the saved clip, to look at."""
    c("app.open", path="start.pcraft"); menu("window.panel.timeline"); pause()
    track = ex("timeline.info")["timeline"]["tracks"][0]; return track["clip"] == {"start": 29, "length": 3}, track
def modes():
    new(); on = enabled(NEW); ex("image.mode.indexedColor"); indexed = enabled(NEW)
    new(); ex("image.mode.grayscale"); ex("image.mode.bitmap", method="threshold"); bitmap = enabled(NEW)
    return (on, indexed, bitmap) == (True, False, False), (on, indexed, bitmap)
def alpha():
    new(); [ex("channel.new", name=n) for n in ("Alpha 2", "Alpha 3")]; menu("channel.new"); pause()
    offered = json.dumps(c("ui.inspect")["dialogs"]); close_dialog("Escape"); ex("channel.new", name="")
    got = [ch["name"] for ch in ex("channel.list")["alpha"]]
    return got == ["Alpha 2", "Alpha 3", "Alpha 4"] and (offered == "[]" or "Alpha 4" in offered), (got, offered[:200])

close_dialog("Escape")
failed = 0
for title, check in [("31263 start", start), ("31263 undo", undo), ("31253 group", group), ("31247 name", name), ("31255 modes", modes), ("31187 alpha", alpha), ("31263 panel", panel)]:
    try: ok, info = check()
    except Exception as e: ok, info = False, repr(e)[:400]
    failed += ok is False
    print({True: "OK  ", False: "FAIL", None: "LOOK"}[ok], title, info, flush=True)
print("failed:", failed)
