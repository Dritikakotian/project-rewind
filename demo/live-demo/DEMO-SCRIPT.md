# Live demo script (about 2 minutes 30 seconds)

The demo project is `C:\RewindDemo\checkout-service`. A payment gateway "times out" on the first two requests of
every run. Raising the timeout does not help; retrying with backoff does. That is the whole story.

## Before the event (do this twice, once the day before and once an hour before)

1. Check the extension: VS Code > Extensions > search "rewind" > it must say **0.7.1** (or newer).
   If it is missing, close ALL VS Code windows, then run `code --install-extension <path to the .vsix> --force`.
2. In a terminal, from the `rewind\demo\live-demo` folder, run `python rehearse.py`.
   It must end with **ALL 17 CHECKS PASSED**. If not, do not rely on the demo and tell me.
3. Close VS Code. Double-click `RESET.bat` (or run `python setup_demo.py`). This puts the project and Rewind's memory
   back to the starting state.
4. Open VS Code, File > Open Folder > `C:\RewindDemo\checkout-service`. Open the Rewind panel (clock icon).
   You should already see: **Current mission: Work on payment timeout** and a task "TODO: add retry when the gateway
   times out". You typed nothing.
5. Open the terminal (Ctrl+`). A small circle next to the prompt means shell integration is on. If not: Settings >
   search `terminal.integrated.shellIntegration.enabled` > tick it > open a new terminal.
6. Zoom the editor and terminal: Ctrl and + three times. Close the Chat panel and any other side panels.
7. Open `C:\RewindDemo\FIX_TO_PASTE.txt` and `COMMIT_COMMAND.txt` in Notepad, minimised, ready to copy from.
   Open any AI chat (or a blank Notepad window) to paste the handoff into at the end.
8. Do one full run-through in VS Code, then close VS Code and run `RESET.bat` again. Re-open the folder.
9. Turn on Do Not Disturb. Plug in power. Close WhatsApp, mail and everything else.

## On stage

| # | Say | Do | You should see |
|---|---|---|---|
| 0 | "I just opened this project. I have not typed anything." | Point at the Rewind panel. | **Current mission: Work on payment timeout**, inferred from the branch name, and the TODO as a task. Click the small "Inferred - High confidence" line to show the evidence. |
| 1 | "Let me run the app." | In the terminal: `python app.py` and press Enter. | A traceback ending `TimeoutError: gateway timed out after 30s`. A popup: "new error logged". Panel: **Blocked by 1 open error**. |
| 2 | "A normal fix: raise the timeout." | In `api_client.py` change `timeout=30` to `timeout=60`. Save (Ctrl+S). Run `python app.py` again. | Same error, now "after 60s". Popup: **seen this error 2x before** and **auto-recorded failed attempt**. |
| 3 | "Rewind recorded my failed fix, with its evidence." | In the panel open **Dead ends**, then the small "Inferred" line. | The dead end, "High confidence", and the bullets: 1 file edited after the error first appeared, same error again (2x). Mention the **Correct** and **Wrong, hide it** buttons. |
| 4 | "Now the real fix: retry with backoff." | Select from the `# TODO` line to the end of the file. Paste the contents of `FIX_TO_PASTE.txt`. Save. | The file now has a `charge` function with a retry loop. |
| 5 | "I commit with a message that explains why." | In the terminal paste the contents of `COMMIT_COMMAND.txt`, press Enter. Then run `python app.py`. | The app prints **Charged order 1042: OK**. Popup: **previously failing command now passes**. Panel: In progress, a Decision "Use retry with backoff". |
| 6 | "Rewind keeps the reasoning behind it." | Click **Graph**. Click the **Use retry with backoff** decision. | The drawer: **Why this exists: because of TimeoutError...**, and the amber path in the graph. |
| 7 | "And any AI can pick it up." | Close the graph tab. Click **Copy for AI**. Paste into the AI chat or Notepad. | A short handoff: current task, what was tried and failed, the decision. No code, no secrets. |

Total: about 2 minutes 30 seconds. If you are running long, skip step 6 and say it in one sentence.

## If something goes wrong

- **No popup appears:** the panel still updates. Click the refresh arrow at the top of the panel and carry on. Do not
  apologise, say "the panel shows it".
- **Terminal shows nothing in the panel:** shell integration is off. Skip live terminal capture and say "Rewind records
  the terminal; here is what it recorded before". Fix it after.
- **The app does not fail the way it should:** you ran it a third time. The gateway fails only on the first two calls of
  each run, so every run of `python app.py` fails until the fix is in. If it passes early, you pasted the fix already.
- **Anything else:** do not debug on stage. Say "this is the same flow" and describe it. Go back to slide 4.

## After the demo

Close VS Code and run `RESET.bat`. The project and Rewind's memory of it go back to the starting state.

## Three-scene version (matches the "Demo: Deja Dev to the rescue" slide)

Same demo, same steps, grouped into the three scenes on the slide. About 2 minutes in total.

| Scene | Say | Uses steps | Time |
|---|---|---|---|
| 1. Back after a break | "I just opened this project after a break. I have typed nothing." | 0 | 25 s |
| 2. The failed fix returns | "The obvious fix fails, and Rewind remembers it." | 1, 2, 3 | 55 s |
| 3. A fresh AI chat | "Now the real fix, and a new AI picks it up." | 4, 5, then 7 | 40 s |

Skip step 6 (graph) if you are over time. Say one sentence instead: "The graph links the error, the failed attempt, the decision and the fix."
MCP is not shown live. Say it: "AI agents can also read this directly through our MCP server."

## Newer, fuller version
`PRESENTER-GUIDE.md` has the word-for-word script for the Technical approach slide and the demo, the two-project demo
(inventory-api + checkout-service), and how every automatic detection works. `setup_demo.py` now builds both projects,
and `rehearse.py` checks both (22 checks).
