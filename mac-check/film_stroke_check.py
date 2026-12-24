"""Checks the stroke of a 1 px line at several places (#7134) in a running FilmCraft. Usage: film_stroke_check.py PORT TOKEN_FILE FOLDER"""
import subprocess, sys, time
from control import Control

c, folder = Control(int(sys.argv[1]), open(sys.argv[2]).read().strip()), sys.argv[3]
ex = lambda command, **p: c("engine.execute", command=command, params=p)

def bitmap(png):
    bmp = png[:-3] + "bmp"
    tool = ["sips", "-s", "format", "bmp", png, "--out", bmp] if sys.platform == "darwin" else ["convert", png, "-type", "TrueColor", "BMP3:" + bmp]
    subprocess.run(tool, check=True, capture_output=True); return open(bmp, "rb").read()

def magenta_width(png):
    """The widest run of magenta pixels over a few rows of the line."""
    b = bitmap(png); num = lambda at, n, signed=False: int.from_bytes(b[at:at + n], "little", signed=signed)
    start, w, h, size = num(10, 4), num(18, 4), abs(num(22, 4, True)), num(28, 2) // 8
    stride = (w * size + 3) // 4 * 4; best = 0
    for y in range(h // 10, h, h // 40):
        row = b[start + y * stride:start + y * stride + w * size]
        best = max(best, sum(1 for x in range(0, len(row) - 2, size) if row[x] > 180 and row[x + 1] < 90 and row[x + 2] > 180))
    return best

c("ui.key", key="Escape"); time.sleep(1); ex("file.newProject"); ex("file.newSequence"); ex("playhead.set", seconds=0.0)
line = ex("graphics.newShape", shape="rectangle", position=[900, 540], size=[1, 900])
magenta = "#ff00ff"
widths = []
for step in range(12):
    ex("graphics.set", clip=line["clip"], layer=line["layer"], props={"position": [900 + step * 0.7, 540], "fill_color": magenta, "stroke": True, "stroke_width": 10, "stroke_color": magenta})
    time.sleep(0.7); shot = f"{folder}/stroke{step}.png"; c("ui.screenshot", path=shot); widths.append(magenta_width(shot))
print("widths on screen, in pixels:", widths)
ok = min(widths) > 3 and max(widths) - min(widths) <= 1
print("OK   7134" if ok else "FAIL 7134"); print("failed:", 0 if ok else 1)
