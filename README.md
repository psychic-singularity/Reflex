# Reflex

Windows voice control for the primary display. One instruction per utterance. This prototype uses generic screen pixels, mouse and keyboard events. It has no application profiles.

## Measured performance

In the [paced rerun](BENCHMARKS-PACED.md), concurrent completed 19/20 required clicks, sequential 16/20 and hybrid 15/20. Hybrid achieved 10/20 under one second. Both runs used the same recorded speech events. [Paced data](benchmarks/trials-paced.csv) · [Compare both runs](benchmarks/compare.py)

In [75 controlled trials](BENCHMARKS.md), hybrid completed all ten labelled-control clicks in 750–804 ms. Across all 20 required clicks it completed 13, compared with 17 sequential and 14 concurrent. Its 772 ms median is for correct clicks only. The benchmark replays timed speech events and measures verified Windows control activation.

[Trial data](benchmarks/trials.csv) · [Recompute offline](benchmarks/report.py)

## Setup in PowerShell
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Use Python 3.12. Add GEMINI_API_KEY from [Google AI Studio](https://aistudio.google.com/apikey) and DEEPGRAM_API_KEY from [Deepgram](https://console.deepgram.com/) to .env. Restart after edits.

## Choosing a mode

Hybrid is the default. It looks up exact accessible names in the foreground window, ignoring case. A spoken digit can match the numeral or its English name. A unique match avoids a Gemini call for that plan. Duplicate controls are rejected. Missing names, slow providers and unsupported controls can still trigger screenshot uploads. Use only non-sensitive windows.

- --mode hybrid uses local controls, then vision if needed.
- --mode concurrent uses streaming vision for all visual requests.
- --mode sequential waits for final speech and a full model response.

The JSON output includes route (local, uia or vision), plan_ms and cumulative Gemini calls. Plan time can overlap speech and excludes execution. A preview is not a measured click.

## Preview before enabling input
```powershell
.\.venv\Scripts\python.exe main.py --mode sequential --command "scroll down"
.\.venv\Scripts\python.exe main.py --command "click the search field"
.\.venv\Scripts\python.exe main.py
```
Switch focus to your target during the three-second delay. Preview suppresses input only. Voice mode continuously sends microphone audio to Deepgram. Click, tap and select requests can send the entire primary display to Gemini, including on interim speech. Close private content. API usage can incur charges.

After checking preview coordinates, run `.\.venv\Scripts\python.exe main.py --live` on disposable content only. Hold F8 to exit or say "stop". Ctrl+C also works in the console.
Try "click the blank text area", "type hello world", "press enter", "scroll down" or "go back". Pause between instructions. Scrolling affects the area under the pointer. Typing supports printable ASCII on a US keyboard.

This is experimental. Wrong clicks, accidental submissions and recognition errors remain possible. There is no confirmation dialog. Keep the target foreground and unobstructed. A rejected action requires a fresh instruction.

See [target](TARGET.md), [flow](docs/FLOW.md), [architecture](ARCHITECTURE.md), [benchmarks](BENCHMARKS.md), [progress](docs/PROGRESS.md) and [bugs](docs/BUGS.md).

## Interactive cross-app testing
On Windows double-click Start Reflex.cmd after setup. The floating controller starts paused. Check Live clicks and typing for real input or leave it unchecked for preview. Press Start, focus the target on the primary monitor and wait for Listening. Speak one command at a time. F8, Pause or saying stop ends the session. Close the window to quit.

Audio goes to Deepgram while listening. The optional Gemini fallback can send full primary-display screenshots and speech text for unresolved visual commands, including speculative requests. Keep it off for local UI Automation targeting. Avoid sensitive content and destructive commands. Move the panel away from the target. The readout gives the action status, route and estimated milliseconds since the last spoken word.

## Application commands
Try “Open Calculator”, “Find eight plus seven using Calculator”, then “Close Calculator”. Wait for each action to finish. Enable live input for all three. No Gemini key is needed for these phrases. The panel shows the latest transcript locally.

Opening prefers exact Start menu names, then accepts unique spacing variants or whole-word endings such as “Edge” for “Microsoft Edge”. Close requires the named app in the foreground. Reflex checks its Windows app identity when available, otherwise the complete title or final app name in a document title. It sends a normal close request. Calculation supports short integer expressions with +, -, * and /, including spoken single digits. It requires a visible numeric keypad in a matching foreground app and uses US keyboard shortcuts. It clears the current expression first. Arbitrary multi-step instructions are unsupported.
Open reuses a matching window on the current desktop, restores it when minimized, or launches the app when none is found. Wait for Focused before speaking the next command. If Windows denies activation, Reflex reports Could not focus and stops that command.

## Browser commands
Use “Open a new tab” in a focused browser, “Open a new tab in Brave”, “Open Chrome and search for engineering internships”, or “Look up train schedules in Edge”. These examples use registered Windows browser clients. Search opens a new tab and uses the browser’s configured search provider. Live mode actually submits the query. Use preview first.

“Click on Home on Twitter” targets the visible Home control inside the active web document. Focus the intended site first. Page qualifiers are descriptive context only. Reflex does not locate a different tab or verify a domain from a spoken brand. If accessibility lookup fails, the optional Gemini fallback may receive the primary screen.

Common browser phrases work locally. Enabling Gemini fallback also permits sending unsupported browser-related phrases as text for classification after speech finalization. Only tab and search intents with transcript-derived arguments pass validation. Arbitrary sequences and general web browsing are outside this prototype.
