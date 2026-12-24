"""Checks New Layer on empty track time (#6881) in a running FilmCraft. Usage: film_check.py PORT TOKEN_FILE"""
import json, sys, time
from control import Control

c = Control(int(sys.argv[1]), open(sys.argv[2]).read().strip())
ex = lambda command, **p: c("engine.execute", command=command, params=p)
rect = lambda prefix: next((e["rect"] for e in c("ui.elements", prefix=prefix) if e.get("rect")), None)
failed = 0

def check(title, ok, info=""):
    global failed
    failed += not ok
    print("OK  " if ok else "FAIL", title, info, flush=True)

def click(x, y, button="left"): c("ui.click", x=x, y=y, button=button); time.sleep(0.8)
def click_id(prefix):
    r = rect(prefix); click(r[0] + r[2] / 2, r[1] + r[3] / 2)
def items():
    out = []
    for t in ex("sequence.inspect")["video"]:
        for i in t["items"]: out.append((t.get("name"), i.get("name"), i.get("start"), i.get("end"), i.get("clip")))
    return out

c("ui.key", key="Escape"); time.sleep(1); ex("file.newProject"); ex("file.newSequence"); ex("playhead.set", seconds=0.0); a = ex("graphics.newText", text="One")["clip"]
ex("playhead.set", seconds=9.0); b = ex("graphics.newText", text="Two")["clip"]; time.sleep(1)
c("ui.set", timeline={"pps": 35, "scroll": 0}); time.sleep(1)  # room after the last clip
print(items())
ra, rb = rect(f"timeline.clip.{a}"), rect(f"timeline.clip.{b}")
y = ra[1] + ra[3] / 2
click((ra[0] + ra[2] + rb[0]) / 2, y, "right")
check("gap menu keeps Ripple Delete", rect("timeline.gapMenu.edit.rippleDelete") is not None)
click_id("timeline.gapMenu.newLayer"); c("ui.screenshot", path=sys.argv[3]) if len(sys.argv) > 3 else None
click_id("timeline.gapMenu.graphics.newText"); got = items(); check("title added in the gap", len(got) == 3, got)
c("ui.set", timeline={"pps": 35, "scroll": 0}); time.sleep(1); rb = rect(f"timeline.clip.{b}")
click(rb[0] + rb[2] + 40, y, "right"); print("after the last clip:", rb)
if len(sys.argv) > 3: c("ui.screenshot", path=sys.argv[3])
check("no Ripple Delete after the last clip", rect("timeline.gapMenu.edit.rippleDelete") is None)
click_id("timeline.gapMenu.newLayer"); click_id("timeline.gapMenu.graphics.newRectangle"); got = items(); check("rectangle after the last clip", len(got) == 4, got)
ex("edit.undo"); check("one undo removes it", len(items()) == 3)
print("failed:", failed)
