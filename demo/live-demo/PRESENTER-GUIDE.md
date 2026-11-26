# Presenter guide: Technical approach + Demo (word for word, plus how the code really works)

Every technical statement below was checked against the code (file and line in brackets) or by running it.
Say "about" for numbers. If you do not know, say "we have not measured that".

---------------------------------------------------------------------------------------------------
## PART 1. Script for the TECHNICAL APPROACH slide (about 55 seconds)

Point left, then middle, then right, then bottom.

LEFT (methodology, 15 s)
"Rewind works as a loop of four steps. Capture: it records what you do. Understand: it works out the task, the failed
attempts and the decisions. Remember: it stores them in a local graph. Resume: it shows you, or any AI, where you stopped.
It is event-driven, so it only does work when something happens, and everything stays on your machine."

MIDDLE (pyramid, 20 s)
"At the bottom is your normal work: saving files, running commands, the Problems panel and Git. You do not type
anything into Rewind. Above that is the engine, written in Python 3 with only the standard library, so there is nothing to
install. It turns events into meaning. Above that is SQLite, a single local file that holds the context graph. At the top
is what you see and what AI tools use: the panel, the graph, the AI handoff, and an MCP server."

RIGHT (technologies, 10 s)
"The extension is JavaScript on the VS Code API. The interface is plain HTML and SVG. The engine is Python. Storage is
SQLite in WAL mode. Integration is Git and MCP. And the handoff gives any AI a short, ranked, secret-free brief."

BOTTOM (10 s)
"71 automated tests, about 2,200 lines of Python, zero third-party dependencies, MIT open source. On a 143-file project the
AI handoff was about 450 tokens, against roughly 123,000 estimated to paste the code."

Transition: "Now let me show it working, live."

---------------------------------------------------------------------------------------------------
## PART 2. How the app detects things automatically (the question you asked)

There is NO background program. VS Code starts a short Python process for each event:
`python rewind.py --project <folder> <command>`  [extension.js:24-36].
The process does its work, writes to SQLite, and exits. Many of them can run at once because SQLite uses WAL mode with
an 8 second busy timeout [storage.py:34-36]. The panel just runs `state`, which returns JSON, and draws it [extension.js:208-219].

Where memory is stored: one folder per project under `~/.rewind` (or the folder named in the REWIND_HOME setting)
[storage.py:27].

### The 9 automatic signals

1. File saves.
   VS Code event `onDidSaveTextDocument`. The extension waits 1.5 seconds (debounce), then runs
   `capture --file <saved files>` [extension.js:257-268]. The engine compares each file's modified time to the last time it
   looked; if different, it records an "edit" event [project.py:355-392]. It never reads every file: only the saved ones.
   For a folder with no Git it does a stat-only walk (modified times, no file reads) [project.py:339-353].

2. The current task (mission), with no typing.
   `ensure_task` reads the Git branch name: `feature/payment-timeout` becomes "Work on payment timeout" (it removes
   feature/, fix/, hotfix/ etc., then turns dashes into spaces). The evidence shown is "current branch is
   'feature/payment-timeout'" [project.py:227-251]. If the branch is main, it guesses from the files you are editing.

3. TODO and NOTE comments.
   On each saved file the engine scans the lines. `# TODO: ...`, `// FIXME ...` become open tasks (marked done when the
   comment disappears). `NOTE`, `HACK`, `WORKAROUND`, `WHY`, `IMPORTANT` comments become decisions
   [project.py:256-290]. It only scans changed files, at most 10 at a time, and skips files over 100 KB.

4. Terminal commands and their errors.
   VS Code has a "shell integration" API. The extension listens to `onDidEndTerminalShellExecution`, which gives the
   command line, the exit code, and the output. It sends them with `record --command --exit --id`; the id makes sure the
   same run is never counted twice [extension.js:270-295, memory.py:88-95]. This needs shell integration (on by default in
   recent VS Code, shown by the small circle in the terminal).

5. What counts as an error, and how repeats are recognised.
   If the exit code is not 0, the engine takes the LAST line of the output that contains error, exception, fail,
   traceback or panic. It lowercases it, replaces file paths with PATH and every number with N. That is the error's
   "signature" [util.py:80-88]. So "timed out after 30s" and "after 60s" are the SAME error. Same signature again means
   count + 1 and the popup "seen this error 2x before".

6. Failed attempts, detected automatically.
   When the same error comes back, the engine asks: were files edited between the two occurrences? It checks by event
   order, not by clock time, so the system time does not matter [memory.py:108-125]. If yes, it records a failed attempt:
   "Edited api_client.py but same error persisted", with evidence and a confidence of 0.8 if 1-2 files changed, 0.6 for
   3-5, 0.45 for more. It links the attempt to the error.

7. Fixes.
   When the same command that failed now exits 0, the error is marked solved. The solution is the list of files you
   edited in between, and a "fix" milestone is saved [memory.py:133-144].

8. Decisions, from your commit messages.
   On each new commit the engine reads the message. If the commit has a body (a "why" paragraph), it records a decision
   with confidence 0.85. If only the subject has words like because, instead of, switch to, replace, migrate, workaround,
   rather than, no longer, confidence is 0.55. A commit starting with "Revert" is recorded as a failed approach
   [project.py:407-428, util.py:44]. This is why the demo commit message has a second `-m` explaining the reason.

9. Problems panel, window focus and leaving.
   - Problems panel: `onDidChangeDiagnostics`, after 8 seconds of quiet (so half-typed code is ignored); only errors, at
     most 5 per file and 40 files [extension.js:222-310].
   - Window gets focus: runs `capture`, which picks up branch switches and commits made outside VS Code.
   - Window loses focus: after 10 minutes it saves an inferred "auto-pause".
   - VS Code closes: a last `autopause` runs (4 second limit) [extension.js:312-346].
   - Opening a project: if you were away, a "Welcome back" popup appears.

### Where it is NOT magic (say this if asked)
- Confidence is rule-based (counts of files, regexes). It is not machine-learned.
- Detection is only as good as the signals: an error that prints nothing, or a command that fails with exit code 0, is
  not seen.
- Terminal capture needs shell integration. Without it, saves, Git and the Problems panel still work.
- The first scan of a project only sets a baseline; it does not guess from old history.

### Resume, Handoff, Graph, MCP in one line each
- Resume: every milestone stores `git diff HEAD` plus small untracked files; Resume stashes your work first, then restores
  [project.py:310-336, extension.js:180-188].
- Handoff / Copy for AI: `handoff` builds a short document: current task, where work stopped, failed approaches,
  decisions. It is ranked by relevance, secrets are redacted, there is no code, and it is cut to a token budget
  [handoff.py:42-].
- Graph: an HTML page with a force layout, time slider and "reasoning walk" (decision -> because -> failed attempt ->
  error -> fix), shown in a VS Code webview [extension.js:145-160].
- MCP server: `rewind.py mcp` speaks JSON-RPC over stdio and offers 6 tools: rewind_context, rewind_check_approach,
  rewind_record_failed, rewind_record_decision, rewind_trace, rewind_ask [mcp_server.py]. We tested all of these over a real
  stdio session.

---------------------------------------------------------------------------------------------------
## PART 3. The demo (about 3 minutes), word for word

There are TWO demo projects. Both are in `C:\RewindDemo\`.
- `inventory-api`  = "a project I left mid-task". It already has real history (recorded by the real engine, not typed in).
- `checkout-service` = the live bug you fix on stage.

### Setup (once, before the event; close VS Code first)
1. Run `python rewind\demo\live-demo\setup_demo.py` (or double-click `RESET.bat`). It rebuilds BOTH projects and
   forgets old memory.
2. Open VS Code on `C:\RewindDemo\inventory-api`. Rewind panel (clock icon) open. Terminal open with the small circle.
3. Have `C:\RewindDemo\FIX_TO_PASTE.txt` and `COMMIT_COMMAND.txt` open in Notepad. Have a blank AI chat or Notepad ready.

### Opening line (5 s)
"A developer on Hacker News wrote: 'I often come back to projects with no idea what I was last doing.' Here is what
happens when you open a project with Rewind."

### SCENE 1. Back after a break (60 s) - in inventory-api
You see in the panel: the mission, the TODO as the next step, TWO dead ends, one decision.
Say:
"I opened this project. I have not typed one word into Rewind. It already shows the task, from the branch name. It shows
the next step, from a TODO comment I left in the code. And look at the dead ends: I tried a cache, and it did not work.
Rewind caught that on its own, with evidence. Then I made a decision: use an index. And the reason is saved, because I wrote
it in my commit message."
Do: click the small "Inferred" line under a dead end to show the evidence. Then click **Graph** and click the decision
"Use a dict index for stock search": the drawer shows the reasoning chain.
Do NOT say "a week ago". The timeline will show "just now" because it was prepared today. Say "a project I left
mid-task".

### Bonus (20 s, safe, no AI tool needed) - "AI check before trying"
Press Ctrl+Shift+P, type "Rewind", choose the command that checks an approach, and type `add caching to find()`.
You see a warning: "already attempted ... and failed: Add an in-memory cache to find()". (Tested against the engine.)
Say: "Before you, or an AI, repeats a dead end, Rewind warns you. AI agents get the same check through our MCP server."

### SWITCH (5 s)
File > Open Recent > `checkout-service`. Say: "Now a different project, a live bug."
(This is the "project switching" in our problem statement. Each project has its own memory.)

### SCENE 2. The failed fix returns (60 s) - in checkout-service
1. Run `python app.py`. Traceback: `TimeoutError: gateway timed out after 30s`. Popup "new error logged".
   Say: "The payment gateway times out."
2. In api_client.py change `timeout=30` to `timeout=60`. Save. Run `python app.py` again.
   Popup: "seen this error 2x before" and "auto-recorded failed attempt".
   Say: "The obvious fix is to wait longer. It does not work. Rewind noticed: I edited a file, ran it again, and got the
   same error."
3. Open **Dead ends** and the small "Inferred" line.
   Say: "It records the failed attempt with evidence and a confidence score. I can mark it Correct, or Wrong to hide it."

### SCENE 3. A fresh AI chat (50 s)
1. Click on the `# TODO` line, press Ctrl+Shift+End, paste `FIX_TO_PASTE.txt`. Save.
   Say: "The real fix: retry with a short wait between tries."
2. In the terminal paste the commit command, press Enter, then `python app.py`. Output: `Charged order 1042: OK`.
   Popup: "previously failing command now passes".
   Say: "I commit with a message that says WHY. Rewind saves that reason as a decision."
3. Click **Copy for AI** and paste into the blank chat.
   Say: "Now any AI can continue from here. It gets the task, what failed, and the decision. No code, no secrets, a few
   hundred tokens."

### Closing line (5 s)
"That is Project Rewind: it remembers what you tried, what failed, and why, so you never start from zero again."

---------------------------------------------------------------------------------------------------
## PART 4. Why the bug happens, in plain words
The payment gateway drops the first two requests, like a server that closed an idle connection. Waiting longer (30 to 60
seconds) does not help, because the request is already gone. Trying again does help, because the third request works.
"Backoff" means waiting a bit longer before each retry (0.5 s, 1 s, 2 s) so you do not flood the server.

The inventory-api story: a search that checks all 1,000 items one by one (1,000 lookups, the test allows 50). A cache did
not help because each search starts with an empty cache. A dictionary index makes every lookup one step.

---------------------------------------------------------------------------------------------------
## PART 5. If something breaks
- No popup: the panel still updates; click the refresh arrow, carry on.
- Panel empty or old: click the refresh arrow, or switch to another folder and back.
- Terminal output not captured: shell integration is off. Say "Rewind recorded this earlier" and show the panel.
- Scene 2 does not fail: you ran it a third time (the gateway fails only on the first two calls of each run).
- Anything else: do not debug on stage. Say "this is the same flow", describe the next step, move on.
- Do not type `setup_demo.py` in the demo terminal (that was the CommandNotFoundException you saw). Reset only with VS
  Code closed.

## PART 6. Hard questions about the demo
- "Is that history real or typed?" It was produced by running the real engine on a real project (edit, run, commit), not
  inserted into the database.
- "Is that a week of history?" No. It was prepared before the event. The time stamps say so.
- "Does the AI use it automatically?" Through MCP, an AI tool can call the memory; the server tells the agent to check
  first. We have tested the server end to end over stdio. We have not tested every AI product.
