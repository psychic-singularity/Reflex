# Reflex

A Windows voice agent that listens while it watches the primary display. Say **“Click seven”** and Reflex can ask Windows for the button’s location. Say **“Click the blue button”** and, if no accessible name matches, it can ask Gemini to locate the target in a screenshot. The same pipeline works across apps without stored coordinates.

[Walkthrough](docs/DEMO.md) · [Architecture](ARCHITECTURE.md) · [Benchmarks](BENCHMARKS.md) · [Challenges and solutions (Word)](docs/CHALLENGES.docx)

## Did it beat one second?

**Yes for all ten labelled controls in the paced run.** Hybrid activated them in 735–816 ms without a Gemini request. It missed five other clicks. Concurrent completed the most tasks overall.

| Mode | Correct clicks | Under 1 second | Median on correct clicks | Gemini requests | Moved targets rejected |
|---|---:|---:|---:|---:|---:|
| Sequential | 16/20 | 0/20 | 1,646 ms | 25 | 4/5 |
| Concurrent | **19/20** | 0/20 | 1,607 ms | 30 | 4/5 |
| Hybrid | 15/20 | **10/20** | **785 ms** | **12** | **5/5** |

Each mode faced the same five scenarios five times. The clock ran from estimated speech end to verified activation in a controlled Windows window. Both runs replayed timed Deepgram events from three recordings and used live Gemini requests. These results describe one speaker and one test window. They do not predict arbitrary desktop performance.

[Original 75 trials](BENCHMARKS.md) · [Paced 75 trials and paired analysis](BENCHMARKS-PACED.md) · [Paced CSV](benchmarks/trials-paced.csv)

![Paced results showing latency for successful control activations](benchmarks/latency-paced.svg)

## Run a preview in PowerShell

Use Windows with Python 3.12, Tkinter and a primary display. Open PowerShell in the repository root. This first check needs no key or microphone and sends no input.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe main.py --command "scroll down"
```

During the three-second delay, focus a normal window. Look for `"status": "preview"` and `"route": "local"` in the console.

### Add voice and optional vision

Edit the local `.env` file and restart Reflex after changes. Keep this file private.

| Setting | Purpose |
|---|---|
| `DEEPGRAM_API_KEY` | [Deepgram](https://console.deepgram.com/) streams speech from the default microphone. Allow microphone access for desktop apps. |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) key required for the panel and planner. |
| `GEMINI_MODEL` | Defaults to `gemini-3.1-flash-lite`, the model used in both runs. |

**Privacy and input.** While listening, audio goes to Deepgram. With Gemini enabled, a request can include the full primary display and command text, even during preview or an unfinished sentence. Services may charge for usage. Close sensitive content first. Live actions can type, submit searches or close windows without a confirmation dialog.

1. Double-click **Start Reflex.cmd**. The panel opens paused.
2. Press **Preview**, focus a visible target and wait for **Listening**. Gemini can receive an interim transcript and visible control names. Screenshots are sent only after final speech in the panel.
3. Pause and choose **Start live** to enable input. Refocus your target and keep the panel clear of the controls.
4. Speak one instruction at a time. Wait for the result before continuing. Press **F8**, click **Pause** or say **“stop”** to end listening.

## CLI examples without `--planner`

| Say | Expected behavior and limits |
|---|---|
| “Open Calculator” / “Close Calculator” | Looks up installed Start menu apps. Open restores or launches and checks focus. Close requires a matching foreground app. |
| “Find eight plus seven using Calculator” | Clears the current expression and sends a short arithmetic expression to a matching app with a numeric keypad. |
| “Type hello world” / “Press enter” | Focus a blank editor first. Typing accepts up to 200 printable ASCII characters with a US keyboard layout. |
| “Scroll down” / “Go back” | Place the pointer over the intended scroll area. Back sends a keyboard shortcut. |
| “Open a new tab” / “Open Chrome and search for engineering internships” | Use a registered browser. A live search opens a tab and submits through the configured search provider. |
| “Click on Home on Twitter” | Focus the intended page first. The site qualifier scopes the lookup to page content. It cannot verify a domain or switch tabs. |

The panel uses Gemini for command interpretation, including simple commands. It tries a compact Windows control list before screenshots. Windows, app language and accessibility support affect which names resolve.

## Compare modes

The console accepts `--mode sequential`, `--mode concurrent` or `--mode hybrid` (default). Add `--live` only to enable real input. The console uses configured Gemini credentials automatically.

```powershell
.\.venv\Scripts\python.exe main.py --mode sequential --command "click seven"
.\.venv\Scripts\python.exe main.py --mode concurrent --command "click seven"
.\.venv\Scripts\python.exe main.py --mode hybrid --command "click seven"
```

Omit `--command` for voice. Typed commands skip speech recognition. The console reports the route, cumulative call counter, planning time and estimated elapsed time. A preview cannot verify a click. For comparable measurements, audit the published trials offline.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.compare
.\.venv\Scripts\python.exe benchmarks/report.py benchmarks/trials-paced.csv
```

## If a command fails

- **Unsupported phrase** — Check what the panel heard and try a single command from the table.
- **No safe unique target** — Check the visible label and focus. Duplicate matches are rejected. For an unlabelled control, consider enabling vision on a clean screen.
- **Could not focus** — Windows may refuse activation. Bring the window forward and issue a fresh command.
- **Timed out** or **Target changed or expired** — Check connectivity, keep the target still and repeat only after verifying the current screen.

See [runtime flow](docs/FLOW.md), [known issues and fixes](docs/BUGS.md), [development history](docs/PROGRESS.md) and [project goals](TARGET.md).

### Generic multi-step tasks

The voice panel always uses the generic planner (requires GEMINI_API_KEY). Press **Preview** to inspect the next action or **Start live** to opt into execution, then focus the target app before speaking.

CLI preview: `python main.py --planner --command "write a greeting in the focused editor"`. Add `--live` to execute. Preview pauses before its first action. Tasks stop on foreground changes, uncertainty, timeout, or after 20 decisions. New instructions replace the current task; stop/F8 interrupts it. No application-specific rules are used by this route. Live reliability has not yet been measured.

## Standalone app launches

Press Start live and say “Open Calculator” after Listening appears. Explicit open, launch or start commands can run from the focused panel without a Gemini request when the installed name resolves uniquely. Preview resolves the name without launching. Speak the next instruction after the new window is focused.
