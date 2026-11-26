"""Create (or reset) the Project Rewind live-demo projects.

    python setup_demo.py                      -> C:\\RewindDemo\\checkout-service  and  C:\\RewindDemo\\inventory-api
    python setup_demo.py --only-checkout      -> only the checkout project

Run it again at any time to put everything back exactly as it was, including Rewind's memory of the demo
projects. Close VS Code first if it has a demo folder open (Windows cannot delete files in use).

checkout-service : the live project. A payment gateway times out; you fix it on stage.
inventory-api    : "the project you left earlier". It already has real history (an error, a failed attempt,
                   a decision, an unfinished TODO), recorded by running the real engine, so you can show what
                   Rewind tells you when you switch back to it.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # the rewind project
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from rewind_core.project import Project  # noqa: E402

API_CLIENT = '''"""Payment client for the checkout service."""
import time


_calls = {"n": 0}


def _gateway(order, timeout):
    """Simulated payment gateway. It drops the first two requests of every run (an idle connection)."""
    _calls["n"] += 1
    if _calls["n"] <= 2:
        raise TimeoutError(f"gateway timed out after {timeout}s")
    return {"status": "ok", "order": order["id"]}


def charge(order):
    return _gateway(order, timeout=30)
'''

TODO_LINE = "# TODO: add retry when the gateway times out\n"

APP = '''from api_client import charge

order = {"id": 1042, "amount": 499}
result = charge(order)
print(f"Charged order {result['order']}: OK")
'''

FIX = '''def charge(order, attempts=4):
    for i in range(attempts):
        try:
            return _gateway(order, timeout=30)
        except TimeoutError:
            time.sleep(0.5 * 2 ** i)  # back off before retrying
    raise RuntimeError("gateway unavailable")
'''

COMMIT_CMD = ('git commit -am "Use retry with backoff" '
              '-m "Raising the timeout did not help because the gateway drops idle connections"')


def rmtree(path):
    def fix(func, p, _exc):  # git marks its object files read-only
        os.chmod(p, 0o700)
        func(p)
    if Path(path).exists():
        shutil.rmtree(path, onexc=fix)


def git(project, *args):
    subprocess.run(["git", "-C", str(project), *args], check=True, capture_output=True)


def wipe(project):
    """Remove the project folder AND what Rewind remembered about it."""
    project = Path(project).resolve()
    if project.exists():
        if (project / ".git").exists():  # forget what Rewind learned about the previous run
            try:
                p = Project(str(project))
                memory = p.dir
                p.db.close()
                rmtree(memory)
            except Exception:
                pass
        try:
            rmtree(project)
        except PermissionError:
            sys.exit("Could not reset: a file is in use. Close VS Code (File > Exit) and run this again.")
    return project


def build(project):
    project = wipe(project)
    project.mkdir(parents=True)
    (project / "api_client.py").write_text(API_CLIENT, encoding="utf-8", newline="\n")
    (project / "app.py").write_text(APP, encoding="utf-8", newline="\n")
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.name", "Demo Developer")
    git(project, "config", "user.email", "demo@example.com")
    git(project, "config", "core.autocrlf", "false")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "Add payment client")
    git(project, "checkout", "-q", "-b", "feature/payment-timeout")
    # an uncommitted TODO, so Rewind has something to notice the moment the folder is opened
    code = (project / "api_client.py").read_text(encoding="utf-8")
    code = code.replace("def charge(order):", TODO_LINE + "def charge(order):")
    (project / "api_client.py").write_text(code, encoding="utf-8", newline="\n")
    # helper files live NEXT to the project, not inside it, so they never show up as changes
    (project.parent / "FIX_TO_PASTE.txt").write_text(FIX, encoding="utf-8", newline="\n")
    (project.parent / "COMMIT_COMMAND.txt").write_text(COMMIT_CMD + "\n", encoding="utf-8", newline="\n")
    script = HERE / "DEMO-SCRIPT.md"
    if script.exists():
        shutil.copy(script, project.parent / "DEMO-SCRIPT.md")
    return project


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=r"C:\RewindDemo\checkout-service")
    ap.add_argument("--inventory", default=r"C:\RewindDemo\inventory-api")
    ap.add_argument("--only-checkout", action="store_true")
    a = ap.parse_args()
    if not a.only_checkout:
        import seed_inventory
        inv = seed_inventory.build_inventory(a.inventory, wipe, git)  # built first, so it is the "older" project
        print(f"Second project ready: {inv}  (branch feature/search-speed, history already recorded)")
    proj = build(a.path)
    print(f"Demo project ready: {proj}")
    print("  branch  : feature/payment-timeout (with one uncommitted TODO)")
    print(f"  helpers : {proj.parent / 'FIX_TO_PASTE.txt'}, {proj.parent / 'COMMIT_COMMAND.txt'}")
    print("Next: open the folder in VS Code and follow DEMO-SCRIPT.md")
