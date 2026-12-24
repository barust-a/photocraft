"""Checks the ten evening fixes in a running PhotoCraft. Usage: check.py PORT TOKEN_FILE"""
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

def arrange():
    new(); [ex("layer.new.layer", name=n) for n in "ABCDE"]
    select("B", "D"); menu("layer.arrange.bringToFront"); pause(); got = names()
    return got[:2] == ["D", "B"] or got[-2:] == ["B", "D"], got
def via_copy():
    new(); ex("layer.new.layer", name="Src"); ex("edit.fill", color="#e07020")
    ex("layer.setProps", opacity=0.5, blend="multiply"); ex("layer.layerStyle.dropShadow", size=8, distance=12)
    ex("select.rect", x=80, y=80, width=100, height=100); menu("layer.new.layerViaCopy"); pause()
    copy = next(l for l in tree() if l["name"] not in ("Src", "Background"))
    src = next(l for l in tree() if l["name"] == "Src")
    keys = ("opacity", "blend", "effects")
    return all(copy.get(k) == src.get(k) for k in keys), {k: copy.get(k) for k in keys}
def link():
    new(); [ex("layer.new.layer", name=n) for n in "ABC"]
    select("A", "B"); menu("layer.linkLayers"); select("B", "C"); menu("layer.linkLayers"); pause()
    rows = {l["name"]: {k: v for k, v in l.items() if "link" in k.lower()} for l in tree() if l["name"] in "ABC"}
    return rows["A"] == rows["B"] == rows["C"] and any(rows["A"].values()), rows
def delete_hidden():
    new(); [ex("layer.new.layer", name=n) for n in "ABCD"]
    ex("layer.setProps", layer=layer("B")["id"], visible=False); select("B"); menu("layer.delete.hiddenLayers"); pause()
    active = [l["name"] for l in layers() if l["active"]]; return active == ["A"], active
def paste_style():
    new(); ex("layer.new.layer", name="S"); ex("layer.layerStyle.dropShadow", size=8, distance=12); menu("layer.layerStyle.copyLayerStyle")
    new(width=1200, height=800, resolution=144); ex("layer.new.layer", name="T"); menu("layer.layerStyle.pasteLayerStyle"); pause()
    menu("layer.layerStyle.dropShadow"); pause(); shown = json.dumps(c("ui.inspect")["dialogs"])
    return '"distance": 24.0' in shown and '"size": 16.0' in shown, "12/8 px at 72 ppi pasted at 144 ppi"
def filter_mask():
    new(); ex("layer.new.layer", name="P"); ex("edit.fill", color="#3080c0"); ex("layer.smartObjects.convertToSmartObject"); ex("filter.blur.gaussianBlur", radius=6)
    a, d = "layer.smartFilter.addFilterMask", "layer.smartFilter.deleteFilterMask"
    if enabled(d): menu(d); pause()
    before = enabled(a), enabled(d); ex("select.rect", x=100, y=80, width=200, height=150); menu(a); pause(); after = enabled(a), enabled(d)
    return bool(before[0]) and bool(after[1]) and not after[0], (before, after)
def mask_menus():
    new(); ex("layer.new.layer", name="M"); got = {}
    for kind, entries in {"layerMask": ["revealAll", "hideAll", "fromTransparency"], "vectorMask": ["revealAll", "hideAll", "currentPath"]}.items():
        free = enabled(f"layer.{kind}.revealAll"); menu(f"layer.{kind}.revealAll"); pause()
        got[kind] = (free, [enabled(f"layer.{kind}.{e}") for e in entries])
    return all(free and not any(taken) for free, taken in got.values()), got
def flatten():
    new(); [ex("layer.new.layer", name=n) for n in "AB"]; ex("layer.setProps", layer=layer("A")["id"], visible=False); n = len(names())
    def refused():
        try: names(); return False
        except RuntimeError as e: return "modal dialog" in str(e)
    menu("layer.flattenImage"); pause(); asked = refused(); close_dialog("Escape"); cancelled = len(names())
    menu("layer.flattenImage"); pause(); asked = asked and refused(); close_dialog("Enter"); done = len(names())
    return asked and (cancelled, done) == (n, 1), (asked, n, cancelled, done)

close_dialog("Escape")
failed = 0
for title, check in [("30463 arrange", arrange), ("30544 via copy", via_copy), ("30571 link", link), ("30500 delete hidden", delete_hidden), ("30607 filter mask", filter_mask), ("30510 + 30650 mask menus", mask_menus), ("30584 flatten", flatten), ("30534 paste style (last: its dialog stays open)", paste_style)]:
    try: ok, info = check()
    except Exception as e: ok, info = False, repr(e)[:400]
    failed += ok is False
    print({True: "OK  ", False: "FAIL", None: "LOOK"}[ok], title, info, flush=True)
print("failed:", failed)
