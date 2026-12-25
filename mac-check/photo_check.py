"""Checks PhotoCraft #29696, #29683, #29708 and #25249 in a running app. Usage: photo_check.py PORT TOKEN_FILE FOLDER CLI [only-PR]

FOLDER is the app's automation read and write root. All input goes through the app's own control channel."""
import json, os, struct, subprocess, sys, tempfile, time, zlib
from control import Control

port, token, folder, cli = sys.argv[1:5]
c = Control(int(port), open(token).read().strip())
ex = lambda command, **p: c("engine.execute", command=command, params=p)
menu = lambda name: c("ui.menu.invoke", id=name)
pause = lambda s=0.8: time.sleep(s)
layers = lambda: ex("layer.list")["layers"]
steps = lambda: [h.get("name", h) if isinstance(h, dict) else h for h in ex("document.inspect")["history"]["entries"]] if isinstance(ex("document.inspect")["history"], dict) else ex("document.inspect")["history"]
pixel = lambda x, y: [round(v, 2) for v in ex("document.pixel", x=x, y=y)["rgba"]] if isinstance(ex("document.pixel", x=x, y=y), dict) else [round(v, 2) for v in ex("document.pixel", x=x, y=y)]
shot = lambda name: c("ui.screenshot", path=f"{name}.png")

def new(**p): ex("file.new", **{"width": 600, "height": 400, "resolution": 72, **p}); pause()
def dialogs(): return json.dumps(c("ui.inspect")["dialogs"])
def close_dialogs():
    for _ in range(4):
        if dialogs() == "[]": return
        c("ui.key", key="Enter"); pause(1.2)
def refusal(command, **p):
    try: return "accepted: " + json.dumps(ex(command, **p))[:100]
    except RuntimeError as e: return str(e)
def pointer(tool, *points):
    kinds = ["down"] + ["move"] * (len(points) - 2) + ["up"]
    c("ui.pointer", tool=tool, events=[{"kind": k, "x": x, "y": y} for k, (x, y) in zip(kinds, points)]); pause(1.2)

def float_a_piece():
    """Selects a black square and drags it 200 px to the right with the Move tool."""
    ex("select.rect", x=50, y=50, width=100, height=100); pause()
    pointer("move", (100, 100), (150, 100), (250, 100), (300, 100))

def black_square(mode_steps):
    new(); ex("select.rect", x=50, y=50, width=100, height=100); ex("edit.fill", color="#000000"); ex("select.deselect")
    for command, params in mode_steps: ex(command, **params)
    pause()

def refused_bucket(title, mode_steps, click, name):
    """After the refusal the piece must still float: only then select.drop answers `dropped: true`. Reading the document drops it too, so that comes last."""
    black_square(mode_steps); float_a_piece()
    answer = click(); pause(); shot(name); alert = dialogs(); close_dialogs()
    floats = ex("select.drop")["dropped"]; history, moved = steps(), pixel(300, 100)[:3]
    ex("edit.undo"); pause(); back = pixel(100, 100)[:3]
    ok = floats and history[-1] == "Move" and moved == back == [0, 0, 0]
    return ok, {"still floating": floats, "history": history[-3:], "moved": moved, "back after undo": back, "answer": answer, "alert": alert[:260]}

def bitmap_click():
    return refused_bucket("Bitmap", [("image.mode.grayscale", {}), ("image.mode.bitmap", {"method": "threshold"})], lambda: pointer("paintBucket", (450, 300), (450, 300)), "bucket-bitmap")
def indexed_clear():
    return refused_bucket("Indexed", [("image.mode.indexedColor", {})], lambda: refusal("paint.bucket", x=450, y=300, mode="clear"), "bucket-indexed")
def indexed_fill():
    """A click that fills still drops the piece first."""
    black_square([("image.mode.indexedColor", {})]); float_a_piece()
    ex("tools.setColors", foreground="#ffffff"); pointer("paintBucket", (300, 100), (300, 100)); shot("bucket-fills")
    floats = ex("select.drop")["dropped"]; after = steps()
    return not floats and after[-2:] == ["Move", "Paint Bucket"] and pixel(300, 100)[:3] == [1, 1, 1], {"still floating": floats, "history": after[-3:], "pixel": pixel(300, 100)}

def index_document():
    new(background="transparent"); ex("select.rect", x=50, y=50, width=200, height=200); ex("edit.fill", color="#ff0000"); ex("select.deselect")
    ex("image.mode.indexedColor", palette="exact", forced="none", dither="none", transparency=True); pause()
def hide(invoke, name):
    index_document(); before = steps(); answer = None
    try: answer = invoke()
    except RuntimeError as e: answer = str(e)
    pause(); shot(name); status = c("ui.inspect").get("status"); alert = dialogs(); close_dialogs()
    l = layers()[0]
    return l["name"] == "Index" and l["visible"] and steps() == before, {"layer": l["name"], "visible": l["visible"], "answer": str(answer)[:200], "status": status, "alert": alert[:200]}
def hide_menu(): return hide(lambda: menu("layer.hideLayers"), "index-menu")
def hide_key(): return hide(lambda: c("ui.key", key=",", command=True), "index-shortcut")
def hide_normal():
    """Any other layer still hides and comes back."""
    new(); ex("layer.new.layer", name="A"); pause(); seen = []
    for _ in range(2): menu("layer.hideLayers"); pause(); seen.append(next(l for l in layers() if l["name"] == "A")["visible"])
    return seen == [False, True], seen

class Mcp:
    """photocraft-cli as an AI client starts it: over stdio, kept inside `root`."""
    def __init__(self, root):
        self.p = subprocess.Popen([cli, "mcp", "--headless", "--automation-read-root", root, "--automation-write-root", root], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.n = 0; self.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "check", "version": "1"}); self.send({"method": "notifications/initialized"})
    def send(self, m): self.p.stdin.write(json.dumps({"jsonrpc": "2.0", **m}) + "\n"); self.p.stdin.flush()
    def ask(self, method, **params):
        self.n += 1; self.send({"id": self.n, "method": method, "params": params})
        while True:
            reply = json.loads(self.p.stdout.readline())
            if reply.get("id") == self.n: return reply
    def run(self, command, **params):
        r = self.ask("tools/call", name="command_run", arguments={"id": command, "params": params}).get("result") or {}
        return r.get("isError", False), " ".join(x.get("text", "") for x in r.get("content", []))
    def enabled(self, command):
        return command in json.dumps(self.ask("tools/call", name="command_list", arguments={"enabled_only": True, "filter": command}).get("result"))
def render_video():
    root = tempfile.mkdtemp(prefix="sandbox", dir=folder); m, cmd = Mcp(root), "file.export.renderVideo"
    m.run("file.new", width=64, height=48, background="white"); listed = m.enabled(cmd)
    refused = m.run(cmd, dir="frames"); nothing = not os.path.exists(f"{root}/frames") or not os.listdir(f"{root}/frames")
    m.run("layer.new.layer"); listed2 = m.enabled(cmd); done = m.run(cmd, dir="frames"); files = len(os.listdir(f"{root}/frames")) if os.path.isdir(f"{root}/frames") else 0
    m.p.stdin.close(); m.p.wait(20)
    return (listed, refused[0], nothing, listed2, done[0]) == (False, True, True, True, False) and files > 0, {"listed": [listed, listed2], "refused": refused[1][:160], "files": files}

def header_only_png(path, w, h):
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0" * 64)) + chunk(b"IEND", b""))
def huge_png():
    header_only_png(f"{folder}/huge.png", 32000, 39000); count = len(c("ui.inspect").get("documents") or [])
    try: answer = json.dumps(c("app.open", path="huge.png"))
    except RuntimeError as e: answer = str(e)
    pause(2); shot("huge-png"); seen = answer + dialogs() + json.dumps(c("ui.inspect").get("status"), ensure_ascii=False); close_dialogs()
    seen = seen.encode().decode("unicode_escape", "ignore") if "\\u" in seen else seen
    return all(t in seen for t in ("1,248,000,000 pixels in total", "1,073,741,824 pixels in total")), seen[:700]

checks = [("29696 Bitmap click", bitmap_click), ("29696 Indexed Clear", indexed_clear), ("29696 Indexed fill still drops", indexed_fill),
          ("29683 menu", hide_menu), ("29683 shortcut", hide_key), ("29683 other layers", hide_normal), ("29708 Render Video", render_video), ("25249 huge PNG", huge_png)]
if len(sys.argv) > 5: checks = [check for check in checks if check[0].startswith(sys.argv[5])]
failed = 0; pause(3); print("dialogs at the start:", dialogs()[:200]); close_dialogs()
for title, check in checks:
    try: ok, info = check()
    except Exception as e: ok, info = False, repr(e)[:500]
    try: close_dialogs()
    except Exception as e: print("   closing dialogs:", str(e)[:200])
    failed += not ok
    print("OK  " if ok else "FAIL", title, json.dumps(info, ensure_ascii=False), flush=True)
print("failed:", failed)
