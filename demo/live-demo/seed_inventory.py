"""Builds the second demo project, 'inventory-api', with REAL history.

Nothing here writes to Rewind's database directly. It does what a developer would do (edit, run the test, commit)
and reports each result to the real engine through its command line, exactly like the VS Code extension does.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

SEARCH_V1 = '''"""Stock search for the inventory API."""

ITEMS = [{"sku": f"SKU-{i:04d}", "name": f"Item {i}"} for i in range(1000)]
_stats = {"lookups": 0}


def find(sku):
    for item in ITEMS:
        _stats["lookups"] += 1
        if item["sku"] == sku:
            return item
    return None
'''

SEARCH_CACHE = '''"""Stock search for the inventory API."""

ITEMS = [{"sku": f"SKU-{i:04d}", "name": f"Item {i}"} for i in range(1000)]
_stats = {"lookups": 0}
_cache = {}


def find(sku):
    if sku in _cache:
        return _cache[sku]
    for item in ITEMS:
        _stats["lookups"] += 1
        if item["sku"] == sku:
            _cache[sku] = item
            return item
    return None
'''

SEARCH_INDEX = '''"""Stock search for the inventory API."""

ITEMS = [{"sku": f"SKU-{i:04d}", "name": f"Item {i}"} for i in range(1000)]
INDEX = {item["sku"]: item for item in ITEMS}
_stats = {"lookups": 0}


def find(sku):
    _stats["lookups"] += 1
    return INDEX.get(sku)
'''

TEST_SEARCH = '''from search import find, _stats

find("SKU-0999")
assert _stats["lookups"] <= 50, f"search used {_stats['lookups']} lookups, budget is 50"
print("search within budget")
'''


def rw(project, *args, stdin=None):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "rewind.py"), "--project", str(project), *args], input=stdin,
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout


def run_test(project, n):
    r = subprocess.run([sys.executable, "test_search.py"], cwd=project, capture_output=True, text=True, encoding="utf-8")
    rw(project, "record", "--command", "python test_search.py", "--exit", str(r.returncode), "--id", f"seed-{n}",
       stdin=r.stdout + r.stderr)
    return r.returncode


def build_inventory(project, wipe, git):
    project = wipe(project)
    project.mkdir(parents=True)
    f = project / "search.py"
    (project / "test_search.py").write_text(TEST_SEARCH, encoding="utf-8", newline="\n")
    f.write_text(SEARCH_V1, encoding="utf-8", newline="\n")
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.name", "Demo Developer")
    git(project, "config", "user.email", "demo@example.com")
    git(project, "config", "core.autocrlf", "false")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "Add stock search")
    git(project, "checkout", "-q", "-b", "feature/search-speed")
    rw(project, "capture")
    assert run_test(project, 1) != 0, "the first run should fail"                  # search is too slow: the error
    f.write_text(SEARCH_CACHE, encoding="utf-8", newline="\n")                      # attempt 1: a cache
    rw(project, "capture", "--file", str(f))
    assert run_test(project, 2) != 0, "the cache should not fix it"                # same error: attempt recorded
    rw(project, "fail", "Add an in-memory cache to find()",
       "--why", "every search starts with an empty cache, so it still did 1000 lookups")
    f.write_text(SEARCH_INDEX, encoding="utf-8", newline="\n")                      # the real fix: an index
    rw(project, "capture", "--file", str(f))
    git(project, "commit", "-qam", "Use a dict index for stock search",
        "-m", "A cache did not help because each search starts cold; an index makes every lookup constant")
    rw(project, "capture")
    assert run_test(project, 3) == 0, "the index should fix it"                    # fixed
    code = f.read_text(encoding="utf-8").replace("def find(sku):", "# TODO: rebuild INDEX when stock changes\ndef find(sku):")
    f.write_text(code, encoding="utf-8", newline="\n")                              # unfinished next step, uncommitted
    rw(project, "capture", "--file", str(f))
    return project
