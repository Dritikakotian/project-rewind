# Showing different kinds of errors (optional, about 60 seconds)

Tested against the real engine: three different failures are logged as three separate errors, and repeating one
shows "seen this error 2x". Not yet tested inside VS Code, so rehearse it there once.

## What Rewind actually does with an error (say this, it is true)

- It watches terminal commands. A command that exits with a non-zero code and prints an error-like line
  (error, exception, fail, traceback, panic) becomes an error memory.
- It works for any language or tool, not only Python. It does not understand the language, it reads the output line.
- It treats numbers and paths as the same error, so "timed out after 30s" and "after 60s" are the same error.
- Same error again after you edited files = it records a failed attempt with evidence and a confidence score.
- Same command passes later = the error is marked solved, and the fix is saved with what you edited.
- Limit: an error that prints nothing, or a command that exits 0 while failing, is not captured.

## Time warning

Your slot is about 2 minutes for the live demo. Do the payment story first (DEMO-SCRIPT.md). Add this part only if
you are ahead. If not, do just the KeyError (step B) as "it is not only timeouts" and skip the rest.

## Files to create in `C:\RewindDemo\checkout-service` (do this before the event, not on stage)

`config_check.py`
```python
import os

def load_config():
    return {"db_url": os.environ["DATABASE_URL"]}

print(load_config())
```

`discount_check.py`
```python
def apply_discount(price, pct):
    return price - price * pct

assert apply_discount(200, 10) == 180, "discount should be 10 percent"
print("discount ok")
```

`import_check.py`
```python
import requests_pro
print("imported")
```

Run `RESET.bat` after practising so these files do not carry old memory into the real run.

## On stage (one error type per line; say the words, then run)

| Say | Run | Rewind shows | Fix to type |
|---|---|---|---|
| "A missing setting" | `python config_check.py` | KeyError: 'DATABASE_URL', "new error logged" | `os.environ.get("DATABASE_URL", "sqlite:///local.db")` |
| "A wrong calculation" | `python discount_check.py` | AssertionError: discount should be 10 percent | change to `price - price * pct / 100` |
| "A missing library" | `python import_check.py` | ModuleNotFoundError: No module named 'requests_pro' | change line 1 to `import json` |

After each fix run the same command again: the panel shows "previously failing command now passes", and the
error moves to solved with what you edited.

Then show "same error repeats": run `python config_check.py` once before fixing it, run it again, and say
"the second time it tells me I have seen this and that my last edit did not help".

## One sentence to link to the real cases

"Each of these is small. The cost in the cases is the same shape: someone returns, cannot see what failed,
what was tried, or why a decision was made."
