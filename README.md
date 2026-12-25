# Reflex

Reflex performs one spoken action at a time on Windows. It decouples screen capture (30 FPS latest-frame replacement), streaming speech (Deepgram Nova-3 or Flux v2), decision making (generic exact-match UI Automation fast-path plus Gemini/OpenRouter/Cerebras fallback), and validated Win32 `SendInput` dispatch. Both the panel and the CLI use the same agent.

[Walkthrough](docs/DEMO.md) · [Architecture](ARCHITECTURE.md) · [Benchmarks](BENCHMARKS.md) · [Recorded voice E2E](benchmarks/VOICE-E2E.md) · [Challenges and solutions (Word)](docs/CHALLENGES.docx)

## Latest recorded-voice result (`1060050094`)

Live Deepgram Nova-3 (`250 ms` endpointing, `20 ms` chunks) + OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`) + generic exact-match local fast-path (`local_fast=True`) with real global clicks constrained to disposable native buttons:

| Configuration | Correct | Under 1 second | Median | Range | Wrong clicks | Timeouts | LLM calls |
|---|---:|---:|---:|---|---:|---:|---:|
| **Hybrid + local fast-path (`1060050094`)** | **9/9** | **6/9** | **784 ms (< 1 s)** | **721–2,087 ms** | **0** | **0** | **3** |

- All 6 labelled and animated-motion clicks dispatched locally in **721–822 ms** (`27–47 ms` post-final, 0 LLM calls).
- All 3 spoken corrections (`"click seven, actually click eight"`) bypassed the fast-path and used OpenRouter (1 call each, clicking only `8`, `1,287–2,087 ms`).
- **Why is the median 784 ms instead of ~50 ms?** ~94% (`714–745 ms`) is waiting for Deepgram `speech_final`; Reflex's own UIA recheck, patch check and Win32 `SendInput` take only **`27–47 ms`**.

Pure model-routed runs (without `local_fast`) are reported separately in [BENCHMARKS.md](BENCHMARKS.md) (`1,101–1,299 ms` median; fastest single clicks `750 ms`, corrections `985–998 ms`).

## Historical benchmark (agent `9e2e7d2`, Gemini, 150 trials)

**These measurements predate the current single-action pipeline.** Hybrid activated labelled controls in 735–816 ms without a Gemini request. It missed five other clicks. Concurrent completed the most tasks overall.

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
| `DEEPGRAM_MODEL` | Defaults to `nova-3` (`20 ms` chunks); set `flux-general-en` for Deepgram Flux v2 turn-taking. |
| `DEEPGRAM_ENDPOINTING` | Trailing-silence ms for Nova-3 finalization (default `250`). |
| `DEEPGRAM_HOST` | Optional Deepgram host override (default `api.deepgram.com`). |
| `PLANNER_PROVIDER` | `gemini` (default), `openrouter`, or `cerebras`. |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | [Google AI Studio](https://aistudio.google.com/apikey) key; defaults to `gemini-3.1-flash-lite`. |
| `OPENROUTER_API_KEY` / `OPENROUTER_MODEL` | Optional OpenRouter key; defaults to `qwen/qwen3.8-27b` (`reasoning` disabled, `provider.sort="latency"`). |
| `CEREBRAS_API_KEY` / `CEREBRAS_MODEL` | Optional Cerebras key; defaults to `qwen-3.8-27b` (`reasoning_effort="none"`). |

**Privacy and input.** While listening, audio goes to Deepgram. With a cloud planner enabled, a request can include the full primary display and command text, even during preview or an unfinished sentence. Services may charge for usage. Close sensitive content first. Live actions can type, submit searches or close windows without a confirmation dialog.

1. Double-click **Start Reflex.cmd**. The panel opens paused.
2. Press **Preview**, focus a visible target and wait for **Listening**. Exact single-label commands, scrolls, keys and hotkeys can match locally after final speech without a cloud call. Other requests can send an interim transcript and visible control names — or a screenshot when labels are insufficient — before you finish speaking. Input always waits for the final transcript.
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

Set `PLANNER_PROVIDER=openrouter`, `OPENROUTER_API_KEY` and `OPENROUTER_MODEL=qwen/qwen3.8-27b` in `.env`. OpenRouter shares the Cerebras chat completion adapter, existing HTTP client and action validation. Requests disable reasoning, sort providers by latency (`provider.sort="latency"`) and cap output at 256 tokens. Tested on a 12-task synthetic probe (**11/12**, `compound_block` miss) and live recorded-voice runs (0 wrong clicks, 0 timeouts).
