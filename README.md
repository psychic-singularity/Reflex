# Reflex

Reflex performs one spoken action at a time on Windows. It decouples screen capture (30 FPS latest-frame replacement), streaming speech (Deepgram Nova-3 or Flux v2), decision making (generic exact-match UI Automation fast-path plus Gemini/OpenRouter/Cerebras fallback), and validated Win32 `SendInput` dispatch. Both the panel and the CLI use the same agent.

[Walkthrough](docs/DEMO.md) · [Architecture](ARCHITECTURE.md) · [Benchmarks](BENCHMARKS.md) · [Recorded voice E2E](benchmarks/VOICE-E2E.md) · [Challenges and solutions (Word)](docs/CHALLENGES.docx)

## Benchmark: sequential baseline vs. latest Reflex

| Version | Correct | Under 1 second | Median | Mean | Timeouts | Wrong clicks | LLM calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Sequential baseline** (`9e2e7d2`, Gemini) | 16/20 | 0/20 (0%) | **1,646 ms** | 1,709 ms | 4 | 0 | 25 (1.0/trial) |
| **Latest Reflex** (`1060050094`, `local_fast=True`) | **9/9** | **6/9 (66.7%)** | **784 ms (< 1 s)** | **1,043 ms** | **0** | **0** | **3 (0.33/trial)** |

- **−52.4% median latency** (`1,646 ms → 784 ms`) with **0 wrong clicks** and **0 timeouts**.
- All 6 labelled and animated-motion clicks dispatched locally in **721–822 ms** (`27–47 ms` post-final, 0 LLM calls). All 3 spoken corrections bypassed the fast-path and used OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`, 1 call each, clicking only `8`).
- **Why 784 ms?** ~94% (`694–780 ms`) is waiting for Deepgram `speech_final`; Reflex's own UIA recheck, patch check, and Win32 `SendInput` take only **`27–47 ms`**.
- The two rows come from separate runs (Sequential: paced `benchmarks/trials-paced.csv`, 20 required clicks + 5 moved-target checks, 4/5 rejected; Latest: `1060050094`, 9 live recorded-voice fixture trials). See [BENCHMARKS.md](BENCHMARKS.md) and [benchmarks/VOICE-E2E.md](benchmarks/VOICE-E2E.md).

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
