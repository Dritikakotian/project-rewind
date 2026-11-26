"""Rehearsal check: plays the whole stage demo against the real Rewind engine and reports PASS / FAIL.

    python rehearse.py

It works in a temporary folder with a temporary Rewind memory, so it never touches your real demo project.
It simulates what the VS Code extension does (save events, terminal results) by calling the same commands.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import setup_demo  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="rewind-rehearsal-"))
os.environ["REWIND_HOME"] = str(tmp / "memory")  # everything below, including the seeding, uses the temporary memory
env = {**os.environ}
project = setup_demo.build(tmp / "checkout-service")
results = []


def rw(*args, stdin=None):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "rewind.py"), "--project", str(project), *args], input=stdin,
                       capture_output=True, text=True, encoding="utf-8", env=env)
    return r.stdout


def state():
    return json.loads(rw("state").strip().splitlines()[-1])


def run_app():
    r = subprocess.run([sys.executable, "app.py"], cwd=project, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr


def record(code, out, n):
    return rw("record", "--command", "python app.py", "--exit", str(code), "--id", f"rehearsal-{n}", stdin=out)


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if detail and not ok else ""))


# 0. open the folder (the extension reads the state)
st = state()
check("opening the folder infers the task from the branch", bool(st["mission"] and "payment timeout" in st["mission"]["title"].lower()),
      str(st["mission"]))
check("the TODO comment became a task", any("TODO" in t["label"] for t in st["tasks"]))

# 1. first run: the error
code, out, err = run_app()
check("app.py fails with a TimeoutError", code != 0 and "TimeoutError: gateway timed out after 30s" in err, err[-120:])
o = record(code, err, 1)
check("the error is captured (new error logged)", "new error logged" in o, o)
check("mission shows Blocked", state()["mission"]["status"] == "blocked")

# 2. raise the timeout, save, run again
f = project / "api_client.py"
f.write_text(f.read_text(encoding="utf-8").replace("timeout=30", "timeout=60"), encoding="utf-8", newline="\n")
rw("capture", "--file", str(f))
code, out, err = run_app()
check("raising the timeout does not help", code != 0 and "after 60s" in err, err[-120:])
o = record(code, err, 2)
check("same error recognised (seen 2x)", "seen this error 2x" in o, o)
check("failed attempt recorded automatically", "auto-recorded failed attempt" in o, o)
dead = [d for d in state()["deadends"] if d["auto"]]
check("the dead end carries evidence and a confidence score", bool(dead and dead[0]["evidence"] and dead[0]["confidence"] >= 0.6),
      str(dead))

# 3. the real fix: paste, save, commit with a message that explains why, run
text = f.read_text(encoding="utf-8")
head = text[:text.index("# TODO")]
f.write_text(head + setup_demo.FIX, encoding="utf-8", newline="\n")
rw("capture", "--file", str(f))
commit = subprocess.run(setup_demo.COMMIT_CMD, cwd=project, shell=True, capture_output=True, text=True)
check("the commit with an explanatory message succeeds", commit.returncode == 0, commit.stderr)
rw("capture")
code, out, err = run_app()
check("app.py now succeeds", code == 0 and "Charged order 1042: OK" in out, err[-160:])
o = record(code, out, 3)
check("the fix is recognised (command passes again)", "now passes" in o, o)

# 4. the graph walk and the handoff
g = json.loads(rw("graph", "--format", "json"))
because = [e for e in g["edges"] if e["rel"] == "because"]
dec = next((n for n in g["nodes"] if n["type"] == "decision" and "backoff" in n["label"].lower()), None)
check("the decision exists and was inferred from the commit message", dec is not None and "message body" in dec["info"], str(dec))
check("the decision is linked to the error that caused it", bool(dec and any(e["s"] == dec["id"] for e in because)))
handoff = rw("handoff")
check("the AI handoff mentions the decision and is short", "Use retry with backoff" in handoff and len(handoff) / 4 < 1500,
      f"{len(handoff) // 4} tokens")
check("the AI handoff contains no secrets or file contents", "gateway = " not in handoff.lower() and "REDACTED" not in handoff)
final = state()
check("no open errors remain and a fix milestone exists", not final["errors"] and any(m["kind"] == "fix" for m in final["milestones"]))


# 5. the second project ("the one I left mid-task") must open with real history
import seed_inventory  # noqa: E402
inv = seed_inventory.build_inventory(tmp / "inventory-api", setup_demo.wipe, setup_demo.git)
st2 = json.loads(subprocess.run([sys.executable, "-I", str(ROOT / "rewind.py"), "--project", str(inv), "state"], capture_output=True,
                                text=True, encoding="utf-8", env=env).stdout.strip().splitlines()[-1])
check("inventory-api: the task is inferred from the branch", any("search speed" in t["label"].lower() for t in st2["tasks"]))
check("inventory-api: the TODO is the next step", any("TODO" in t["label"] for t in st2["tasks"]))
check("inventory-api: two dead ends, one found automatically", len(st2["deadends"]) >= 2 and any(d["auto"] for d in st2["deadends"]))
check("inventory-api: the decision is there", any("index" in d.get("label", "").lower() for d in st2.get("decisions", [])))
chk = subprocess.run([sys.executable, "-I", str(ROOT / "rewind.py"), "--project", str(inv), "check", "add caching to find()"],
                     capture_output=True, text=True, encoding="utf-8", env=env).stdout
check("the approach check warns about the known dead end", "already attempted" in chk and "cache" in chk.lower(), chk)

ok = all(results)
print("\n" + ("ALL %d CHECKS PASSED. The demo flow works end to end." % len(results) if ok else
              "%d of %d checks FAILED. Do not rely on the demo until this is fixed." % (results.count(False), len(results))))
sys.exit(0 if ok else 1)
