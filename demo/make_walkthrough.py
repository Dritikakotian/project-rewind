"""Builds the walkthrough video for the live demo: what to do, and what you will see.

The story is REAL: both demo projects are built with setup_demo / seed_inventory, then driven through the real engine
(rewind.py). Terminal output is what Python and Git really printed. Every panel and the graph are the real UI
(panel.html, graph_template.html) rendered with the engine's real output. Only the editor and terminal chrome is a mock.

    python demo/make_walkthrough.py <work-dir> <path-to-ffmpeg> <output.mp4>
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(sys.argv[1]).resolve()
FFMPEG = sys.argv[2]
MP4 = Path(sys.argv[3]).resolve()
EDGE = next(p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p))
REWIND = ROOT / "rewind.py"
os.environ["REWIND_HOME"] = str(WORK / "home")          # all memory goes to a throw-away folder
sys.path.insert(0, str(ROOT / "demo" / "live-demo"))
import setup_demo  # noqa: E402
import seed_inventory  # noqa: E402

rmtree = setup_demo.rmtree
rmtree(WORK / "home")
WORK.mkdir(parents=True, exist_ok=True)
env = {**os.environ}


def rw(project, *args, stdin=None):
    r = subprocess.run([sys.executable, "-I", str(REWIND), "--project", str(project), *args], input=stdin,
                       capture_output=True, text=True, encoding="utf-8", env=env)
    return r.stdout


def state(project):
    return json.loads(rw(project, "state").strip().splitlines()[-1])


def notes(out):
    return [l.replace("[rewind] ", "") for l in out.splitlines() if l.startswith("[rewind]")]


def runpy(project, script):
    r = subprocess.run([sys.executable, script], cwd=project, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr)


def lines_of(text, n):
    return [l.replace(str(WORK), "C:\RewindDemo") for l in text.strip().splitlines() if l.strip()][-n:]


S = {}
# ---------------------------------------------------------------- project 1: inventory-api (the one left mid-task)
INV = seed_inventory.build_inventory(WORK / "inventory-api", setup_demo.wipe, setup_demo.git)
S["inv"] = state(INV)
INV_CODE = (INV / "search.py").read_text(encoding="utf-8")
CHECK_OUT = rw(INV, "check", "add caching to find()").strip()
gf = WORK / "graph_inv.html"
rw(INV, "graph", "-o", str(gf))
gdata = json.loads(rw(INV, "graph", "--format", "json"))
because = [e for e in gdata["edges"] if e["rel"] == "because"]
DEC = next(n for n in gdata["nodes"] if n["type"] == "decision" and any(e["s"] == n["id"] for e in because))
GRAPH_FILE = gf

# ---------------------------------------------------------------- project 2: checkout-service (the live bug)
CK = setup_demo.build(WORK / "checkout-service")
CK_CODE0 = (CK / "api_client.py").read_text(encoding="utf-8")
S["c0"] = state(CK)
code1, out1 = runpy(CK, "app.py")
REC1 = notes(rw(CK, "record", "--command", "python app.py", "--exit", str(code1), "--id", "w1", stdin=out1))
S["c1"] = state(CK)
f = CK / "api_client.py"
f.write_text(f.read_text(encoding="utf-8").replace("timeout=30", "timeout=60"), encoding="utf-8", newline="\n")
rw(CK, "capture", "--file", str(f))
CK_CODE1 = f.read_text(encoding="utf-8")
code2, out2 = runpy(CK, "app.py")
REC2 = notes(rw(CK, "record", "--command", "python app.py", "--exit", str(code2), "--id", "w2", stdin=out2))
S["c2"] = state(CK)
text = f.read_text(encoding="utf-8")
f.write_text(text[:text.index("# TODO")] + setup_demo.FIX, encoding="utf-8", newline="\n")
rw(CK, "capture", "--file", str(f))
CK_CODE2 = f.read_text(encoding="utf-8")
commit = subprocess.run(setup_demo.COMMIT_CMD, cwd=CK, shell=True, capture_output=True, text=True, encoding="utf-8")
COMMIT_OUT = lines_of(commit.stdout, 1)
rw(CK, "capture")
code3, out3 = runpy(CK, "app.py")
REC3 = notes(rw(CK, "record", "--command", "python app.py", "--exit", str(code3), "--id", "w3", stdin=out3))
S["c3"] = state(CK)
HANDOFF = rw(CK, "handoff")
assert code1 != 0 and code2 != 0 and code3 == 0, (code1, code2, code3)
print("scenario ok |", REC1, REC2, REC3, "|", CHECK_OUT[:80])

# ------------------------------------------------------------------ rendering helpers
FR = WORK / "frames"
rmtree(FR)
FR.mkdir()
PANEL_SRC = (ROOT / "vscode-extension" / "panel.html").read_text(encoding="utf-8").replace("__NONCE__", "x")
PANEL_SRC = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', "", PANEL_SRC)
THEME = """<style>:root{--vscode-foreground:#cccccc;--vscode-editor-background:#1f1f1f;--vscode-editorWidget-background:#202020;
--vscode-widget-border:#2b2b2b;--vscode-descriptionForeground:#9d9d9d;--vscode-button-background:#0078d4;--vscode-button-foreground:#fff;
--vscode-button-hoverBackground:#026ec1;--vscode-font-family:'Segoe UI',sans-serif;--vscode-editor-font-family:Consolas,monospace;
--vscode-toolbar-hoverBackground:#ffffff14}html{background:#181818}body{margin:0}</style>"""
_panel_cache = {}


def panel_page(skey, opens, shift_h, ev_open, scroll, open_ev=(), scroll_to=""):
    key = (skey, json.dumps(opens, sort_keys=True), shift_h, ev_open, scroll, tuple(open_ev), scroll_to)
    if key not in _panel_cache:
        stub = ("<script>const _n=Date.now;Date.now=()=>_n()+%d;window.acquireVsCodeApi=()=>({postMessage(m){if(m.cmd==='ready')"
                "setTimeout(()=>window.postMessage({state:%s},'*'),20)},getState:()=>({open:%s}),setState(){}});"
                "setTimeout(()=>{const want=%s;document.querySelectorAll('details.ev').forEach((d,i)=>{const h=d.closest('.row,.card');"
                "if(i<%d||want.some(w=>h&&h.innerText.includes(w)))d.open=true});const st=%s;"
                "if(st){const el=[...document.querySelectorAll('summary')].find(e=>e.innerText.includes(st));if(el)el.scrollIntoView({block:'start'})}"
                "else window.scrollTo(0,%d)},250);</script>"
                % (int(shift_h * 3600 * 1000), json.dumps(S[skey]), json.dumps(opens), json.dumps(list(open_ev)), ev_open,
                   json.dumps(scroll_to), scroll))
        p = FR / f"panel_{len(_panel_cache)}.html"
        p.write_text(PANEL_SRC.replace("</head>", THEME + stub + "</head>"), encoding="utf-8")
        _panel_cache[key] = p
    return _panel_cache[key]


def url(p):
    return "file:///" + str(p).replace("\\", "/")


KW = {"import", "def", "for", "in", "try", "except", "return", "raise", "from", "if", "else", "range"}


def hl(line):
    out = []
    for m in re.finditer(r'(#.*$)|("[^"]*"|\'[^\']*\')|(\b\d+\b)|([A-Za-z_]\w*)|(\s+|.)', line):
        c, s, d, w, o = m.groups()
        t = html.escape(m.group(0))
        if c:
            out.append(f'<span class="c">{t}</span>')
        elif s:
            out.append(f'<span class="s">{t}</span>')
        elif d:
            out.append(f'<span class="d">{t}</span>')
        elif w and w in KW:
            out.append(f'<span class="k">{t}</span>')
        elif w and re.match(r"^\s*def\s", line[:m.start()] + "def ") and False:
            out.append(t)
        else:
            out.append(t)
    return "".join(out)


CSS = """*{box-sizing:border-box}html,body{margin:0;width:1280px;height:720px;overflow:hidden;background:#1f1f1f;font-family:'Segoe UI',system-ui,sans-serif;color:#ccc}
.win{width:1280px;height:720px;display:flex;flex-direction:column}
.title{height:30px;background:#181818;border-bottom:1px solid #2b2b2b;display:flex;align-items:center;justify-content:center;font-size:12px;color:#9d9d9d;position:relative}
.dots{position:absolute;left:12px;display:flex;gap:7px}.dots i{width:11px;height:11px;border-radius:50%;background:#444}
.body{flex:1;display:flex;min-height:0;position:relative}
.act{width:48px;background:#181818;border-right:1px solid #2b2b2b;display:flex;flex-direction:column;align-items:center;padding-top:10px;gap:10px}
.act b{width:26px;height:26px;border-radius:7px;background:#333;opacity:.6}.act b.on{background:#0078d4;opacity:1}
.side{width:322px;background:#181818;border-right:1px solid #2b2b2b;display:flex;flex-direction:column}
.side h5{margin:0;padding:10px 14px 2px;font-size:11px;letter-spacing:.08em;color:#9d9d9d;font-weight:500}
.side iframe{border:0;flex:1;width:100%}
.main{flex:1;display:flex;flex-direction:column;min-width:0}
.tabs{height:35px;background:#181818;border-bottom:1px solid #2b2b2b;display:flex}
.tab{padding:0 16px;display:flex;align-items:center;font-size:13px;background:#1f1f1f;border-right:1px solid #2b2b2b;border-top:1px solid #0078d4}
.code{flex:1;padding:62px 0 0;font:15px/24px Consolas,'Courier New',monospace;overflow:hidden}
.ln{display:flex;white-space:pre}.ln .n{width:56px;text-align:right;padding-right:22px;color:#6e7681;flex:none}.ln.cur{background:#ffffff10}
.k{color:#569cd6}.s{color:#ce9178}.c{color:#6a9955}.d{color:#b5cea8}
.term{height:200px;background:#181818;border-top:1px solid #2b2b2b;display:flex;flex-direction:column}
.term h6{margin:0;padding:6px 14px;font-size:11px;letter-spacing:.08em;color:#9d9d9d;font-weight:500;border-bottom:1px solid #222}
.tl{padding:6px 14px;font:13px/19px Consolas,monospace;overflow:hidden;flex:1;white-space:pre}.err{color:#f48771}.ok{color:#89d185}.pr{color:#cccccc}.cmd{color:#e5c07b}
.cap{position:absolute;top:44px;left:825px;transform:translateX(-50%);background:#0b0b0bdd;color:#fff;padding:9px 22px;border-radius:12px;font-size:21px;font-weight:600;max-width:880px;text-align:center;z-index:10;border:1px solid #ffffff2a;box-shadow:0 8px 24px #000a;white-space:nowrap}
.toast{position:absolute;right:16px;bottom:214px;width:430px;background:#252526;border:1px solid #454545;border-radius:6px;padding:12px 14px;font-size:13px;line-height:1.5;box-shadow:0 6px 22px #000b;z-index:9}
.toast .t{display:flex;gap:10px}.toast .ic{width:16px;height:16px;border-radius:50%;flex:none;margin-top:3px}
.toast button{margin-top:8px;background:#0078d4;color:#fff;border:0;border-radius:3px;padding:4px 12px;font-size:12px}
.card{width:1280px;height:720px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;background:radial-gradient(ellipse at 30% 20%,#12304f,#0e0f14 70%)}
.card h1{font-size:64px;margin:0 0 14px;color:#fff;letter-spacing:-1px}.card p{font-size:26px;margin:6px 0;color:#c8d1dc;max-width:980px;line-height:1.4}
.card .pill{margin-top:26px;padding:12px 28px;border-radius:999px;background:#0078d4;color:#fff;font-size:24px;font-weight:600}
.capbar{height:52px;background:#0b0b0b;display:flex;align-items:center;justify-content:center;font-size:21px;font-weight:600;color:#fff;border-top:1px solid #2b2b2b}
.chat{flex:1;display:flex;flex-direction:column;align-items:center;padding:62px 70px 30px;background:#161719}
.chat .box{width:1060px;flex:1;background:#202225;border:1px solid #3a3d41;border-radius:14px;padding:18px 22px;font:13.5px/19px Consolas,monospace;color:#d4d4d4;overflow:hidden;white-space:pre-wrap}
.chat .lbl{width:1060px;font-size:15px;color:#9aa0a6;margin-bottom:10px}
"""


def shell(body_html, caption, title="checkout-service - Visual Studio Code"):
    cap = f'<div class="cap">{html.escape(caption)}</div>' if caption else ""
    return (f"<!doctype html><meta charset=utf-8><style>{CSS}</style><div class=win><div class=title><div class=dots><i></i><i></i><i></i></div>"
            f"{html.escape(title)}</div><div class=body>{body_html}{cap}</div></div>")


def ide(kf):
    code = kf["code_text"].rstrip("\n").split("\n")
    cur = kf.get("cur")
    lines = "".join(f'<div class="ln {"cur" if i + 1 == cur else ""}"><span class=n>{i + 1}</span><span>{hl(l)}</span></div>' for i, l in enumerate(code))
    term = "".join(f'<div class="{c}">{html.escape(t) or "&nbsp;"}</div>' for t, c in kf.get("term", []))
    toast = ""
    if kf.get("toast"):
        icon, texts = kf["toast"]
        col = {"warn": "#cca700", "info": "#3794ff", "ok": "#89d185"}[icon]
        toast = (f'<div class=toast><div class=t><span class=ic style="background:{col}"></span><div>'
                 + "<br>".join(html.escape(t) for t in texts) + '</div></div><button>Open Rewind</button></div>')
    pp = panel_page(kf["state"], kf.get("open", {}), kf.get("shift", 0), kf.get("ev", 1), kf.get("scroll", 0),
                    kf.get("open_ev", ()), kf.get("scroll_to", ""))
    body = (f'<div class=act><b></b><b></b><b></b><b></b><b class=on></b></div><div class=side><h5>INSTANT REWIND</h5><iframe src="{url(pp)}"></iframe></div>'
            f'<div class=main><div class=tabs><div class=tab>{kf["file"]}</div></div><div class=code>{lines}</div>'
            f'<div class=term><h6>TERMINAL</h6><div class=tl>{term}</div></div></div>{toast}')
    return shell(body, kf["cap"], kf["title"] + " - Visual Studio Code")


def graph(kf):
    sel = f"#select={DEC['id']}" if kf.get("select") else ""
    body = (f'<div style="display:flex;flex-direction:column;width:1280px"><iframe src="{url(GRAPH_FILE)}{sel}" '
            f'style="border:0;width:1280px;height:638px"></iframe><div class=capbar>{html.escape(kf["cap"])}</div></div>')
    return shell(body, None, "Rewind: Context Graph - inventory-api")


def chat(kf):
    text = "\n".join(HANDOFF.splitlines()[:21])
    body = (f'<div class=chat><div class=lbl>Message to any AI assistant (pasted from Rewind: Copy for AI)</div>'
            f'<div class=box>{html.escape(text)}</div></div>')
    return shell(body, kf["cap"], "Any AI chat")


def card(kf):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style><div class=card>{kf['html']}</div>"



# ------------------------------------------------------------------ the storyboard
PINV = "PS C:\\RewindDemo\\inventory-api> "
PCK = "PS C:\\RewindDemo\\checkout-service> "
KF = []


def add(dur, kind="ide", **kw):
    KF.append({"dur": dur, "kind": kind, **kw})


def cmdline(prompt, cmd):
    return (prompt + cmd, "cmd")


def err(lines):
    return [(t, "err") for t in lines]


OPEN = {"tasks": True, "dec": True, "dead": True, "time": True}
INV_KW = dict(file="search.py", title="inventory-api", code_text=INV_CODE)


def CK_KW(code):
    return dict(file="api_client.py", title="checkout-service", code_text=code)


add(4.0, "card", html="<h1>Demo walkthrough</h1><p>Follow these steps tomorrow. Two projects, about 3 minutes.</p>"
    "<p>Before you start: close VS Code, double-click RESET.bat, open <b>inventory-api</b>, open the Rewind panel.</p>")
add(3.0, "card", html="<h1>Scene 1</h1><p>Back after a break</p><p>Project: <b>inventory-api</b> (a project you left mid-task)</p>")
add(6.0, cap="Open inventory-api. You typed nothing: Rewind already shows the task and the next step.", state="inv", open={"tasks": True}, ev=0, **INV_KW)
add(7.0, cap="Dead ends: a cache attempt that failed. Click 'Inferred' to show the evidence.", state="inv", open=OPEN, ev=0,
    open_ev=["Edited search"], scroll_to="Dead ends", **INV_KW)
add(6.0, cap="Decisions: 'Use a dict index', with the reason from the commit message.", state="inv", open=OPEN, ev=0,
    scroll_to="Decisions", **INV_KW)
add(4.0, "graph", cap="Click Graph, then click the decision: the chain back to the failed attempt and the error.")
add(7.0, "graph", cap="The decision walks back: because of the failed cache, which was for the failing test.", select=True)
add(7.0, cap="Bonus: Ctrl+Shift+P > Rewind > check approach > type: add caching to find()  ->  warning", state="inv", open=OPEN, ev=0,
    toast=("warn", [CHECK_OUT]), scroll_to="Dead ends", **INV_KW)
add(3.0, "card", html="<h1>Switch project</h1><p>File &gt; Open Recent &gt; <b>checkout-service</b></p><p>Each project has its own memory.</p>")
add(3.0, "card", html="<h1>Scene 2</h1><p>The failed fix returns</p><p>Project: <b>checkout-service</b> (a live bug)</p>")
add(5.5, cap="Open checkout-service. Mission from the branch name, next step from the TODO.", state="c0", cur=11, open={"tasks": True}, ev=0, **CK_KW(CK_CODE0))
t1 = [cmdline(PCK, "python app.py")] + err(lines_of(out1, 3))
add(1.0, cap="Terminal: run python app.py", state="c0", term=[cmdline(PCK, "python app.py")], **CK_KW(CK_CODE0))
add(6.0, cap="The error is captured automatically (popup + panel: blocked by 1 open error).", state="c1", term=t1, toast=("warn", REC1[:2]),
    open={"tasks": True}, ev=0, **CK_KW(CK_CODE0))
t2 = t1 + [("", "pr"), cmdline(PCK, "python app.py")] + err(lines_of(out2, 3))
add(7.0, cap="Change timeout=30 to timeout=60, save, run again. Same error. Rewind notices.", state="c2", term=t2, toast=("warn", REC2[:3]),
    open=OPEN, ev=0, scroll_to="Dead ends", **CK_KW(CK_CODE1))
add(7.0, cap="Open Dead ends > 'Inferred': the evidence and confidence. Buttons: Correct / Wrong, hide it.", state="c2", term=t2, open=OPEN, ev=0,
    open_ev=["Edited api_client"], scroll_to="Dead ends", **CK_KW(CK_CODE1))
add(3.0, "card", html="<h1>Scene 3</h1><p>A fresh AI chat</p><p>The real fix, then hand it to an AI</p>")
add(6.0, cap="Click the # TODO line, press Ctrl+Shift+End, paste FIX_TO_PASTE.txt, save.", state="c2", term=t2, open=OPEN, ev=0, scroll_to="Dead ends",
    cur=11, **CK_KW(CK_CODE2))
cm = ["git commit -am \"Use retry with backoff\" \\", "  -m \"Raising the timeout did not help because the gateway drops idle connections\""]
t3 = [("PS C:\\RewindDemo\\checkout-service> " + cm[0], "cmd"), ("   " + cm[1], "cmd")] + [(l, "pr") for l in COMMIT_OUT] + \
     [cmdline(PCK, "python app.py"), ("Charged order 1042: OK", "ok")]
add(7.0, cap="Paste COMMIT_COMMAND.txt, press Enter, then run python app.py: it passes.", state="c3", term=t3, toast=("ok", REC3[:2]), open=OPEN,
    ev=0, scroll_to="Decisions", cur=11, **CK_KW(CK_CODE2))
add(6.0, cap="The panel now shows the decision 'Use retry with backoff' and the reason you wrote.", state="c3", term=t3, open=OPEN, ev=0,
    open_ev=["Use retry"], scroll_to="Decisions", **CK_KW(CK_CODE2))
add(7.0, "chat", cap="Click Copy for AI, paste into any AI chat: task, what failed, decision. No code, no secrets.")
add(5.0, "card", html="<h1>Project Rewind</h1><p>Never start from zero again.</p>"
    "<p>After practising: close VS Code and double-click RESET.bat.</p>")

# ------------------------------------------------------------------ render + encode
jobs = []
for i, kf in enumerate(KF):
    page = {"ide": ide, "graph": graph, "chat": chat, "card": card}[kf["kind"]](kf)
    hp = FR / f"f{i:03d}.html"
    hp.write_text(page, encoding="utf-8")
    jobs.append((hp, FR / f"f{i:03d}.png", i))


def shoot(job):
    hp, png, i = job
    prof = FR / f"prof{i}"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={prof}",
                    "--window-size=1280,720", "--force-device-scale-factor=1", "--virtual-time-budget=4500",
                    f"--screenshot={png}", url(hp) + (f"#select={dec['id']}" if False else "")],
                   capture_output=True, timeout=120)
    shutil.rmtree(prof, ignore_errors=True)
    return png.exists()


with ThreadPoolExecutor(4) as ex:
    ok = list(ex.map(shoot, jobs))
print("frames:", sum(ok), "/", len(jobs))
if not all(ok):
    sys.exit("some frames failed")

MP4.parent.mkdir(parents=True, exist_ok=True)
lst = FR / "list.txt"
lst.write_text("".join(f"file '{p.name}'\nduration {kf['dur']}\n" for (h, p, i), kf in zip(jobs, KF)) +
               f"file '{jobs[-1][1].name}'\n", encoding="utf-8")
mp4 = MP4
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf",
                "fps=12,format=yuv420p", "-c:v", "libx264", "-crf", "24", "-preset", "medium", "-movflags", "+faststart", str(mp4)],
               check=True)
print("video:", mp4, round(mp4.stat().st_size / 1024), "KB,", round(sum(k["dur"] for k in KF), 1), "s")
