# Reflex

Reflex performs one spoken action at a time on Windows. It sends Gemini numbered Windows control names first and uses a screenshot if needed. A direct launch can use the Start menu locally. Both the panel and the CLI use the same agent.

[Walkthrough](docs/DEMO.md) · [Architecture](ARCHITECTURE.md) · [Benchmarks](BENCHMARKS.md) · [Challenges and solutions (Word)](docs/CHALLENGES.docx)

## Historical benchmark (agent 9e2e7d2)

**These measurements predate the current single-action pipeline.** Hybrid activated them in 735–816 ms without a Gemini request. It missed five other clicks. Concurrent completed the most tasks overall.

| Mode | Correct clicks | Under 1 second | Median on correct clicks | Gemini requests | Moved targets rejected |
|---|---:|---:|---:|---:|---:|
| Sequential | 16/20 | 0/20 | 1,646 ms | 25 | 4/5 |
| Concurrent | **19/20** | 0/20 | 1,607 ms | 30 | 4/5 |
| Hybrid | 15/20 | **10/20** | **785 ms** | **12** | **5/5** |

Each mode faced the same five scenarios five times. The clock ran from estimated speech end to verified activation in a controlled Windows window. Both runs replayed timed Deepgram events from three recordings and used live Gemini requests. These results describe one speaker and one test window. They do not predict arbitrary desktop performance.

[Original 75 trials](BENCHMARKS.md) · [Paced 75 trials and paired analysis](BENCHMARKS-PACED.md) · [Paced CSV](benchmarks/trials-paced.csv)

![Paced results showing latency for successful control activations](benchmarks/latency-paced.svg)

## Run a preview in PowerShell

Use Windows with Python 3.12, Tkinter and a primary display. Open PowerShell in the repository root. The offline tests need no keys, microphone or desktop input.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

### Configure the providers

Edit the local `.env` file and restart Reflex after changes. Keep this file private.

| Setting | Purpose |
|---|---|
| `DEEPGRAM_API_KEY` | [Deepgram](https://console.deepgram.com/) streams speech from the default microphone. Allow microphone access for desktop apps. |
| `GEMINI_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) key required for the panel and planner. |
| `GEMINI_MODEL` | Defaults to `gemini-3.1-flash-lite`, the model used in both runs. |

**Privacy and input.** While listening, audio goes to Deepgram. With Gemini enabled, a request can include the full primary display and command text, even during preview or an unfinished sentence. Services may charge for usage. Close sensitive content first. Live actions can type, submit searches or close windows without a confirmation dialog.

1. Double-click **Start Reflex.cmd**. The panel opens paused.
2. Press **Preview**, focus a visible target and wait for **Listening**. Gemini can receive an interim transcript and visible control names. When labels are insufficient, a screenshot can also go to Gemini before you finish speaking. Input waits for the final transcript.
3. Pause and choose **Start live** to enable input. Refocus your target and keep the panel clear of the controls.
4. Speak one instruction at a time. Wait for the result before continuing. Press **F8**, click **Pause** or say **“stop”** to end listening.

## Commands

Speak one instruction, wait for its result, then give the next one.

- “Open Calculator” activates a unique installed match locally. Explicit launches also work while the panel has focus.
- “Click seven” selects a numbered control. “Click the blue button” can require a screenshot.
- “Type hello world” and “Press Tab” use the focused control. Typing supports printable ASCII up to 200 characters.
- “Scroll down” targets the pointer inside the foreground window.

For a CLI preview, run `python main.py --command "click seven"` from the activated virtual environment. Focus the target during the three-second countdown. Omit `--command` for voice. Only `--live` enables real input. The default mode is hybrid. See [architecture](ARCHITECTURE.md) for the timing options.

## Troubleshooting

If keyboard focus cannot be verified, focus an enabled, non-password field. A changed target or window cancels the current action. A timeout ends the command and leaves the voice session listening. Check the result before repeating it.

[Runtime flow](docs/FLOW.md) · [Known issues](docs/BUGS.md) · [Progress](docs/PROGRESS.md) · [Project goals](TARGET.md)

## Optional Cerebras planner

Set PLANNER_PROVIDER=cerebras, CEREBRAS_API_KEY in .env and CEREBRAS_MODEL=qwen-3.8-27b. The selected provider handles both labels and screenshots through the existing HTTP client, prompt and action validator. Reasoning is disabled and responses are limited to 256 tokens. Gemini remains the default. No live provider test was run.

## OpenRouter

Set PLANNER_PROVIDER=openrouter, OPENROUTER_API_KEY and OPENROUTER_MODEL=qwen/qwen3.8-27b in .env. OpenRouter shares the Cerebras chat completion adapter, existing HTTP client and action validation. Requests disable reasoning and cap output at 256 tokens.
