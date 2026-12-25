
https://github.com/user-attachments/assets/435e56fc-971b-447c-82d8-8d7f24948380
<div align="center">

# Reflex

**Sub-second, voice-controlled computer use for Windows.**  
Decoupled 30 FPS screen observation, streaming speech, generic UI Automation fast-path, and guarded Win32 `SendInput` dispatch — with zero app-specific rules.

![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![Median Latency](https://img.shields.io/badge/median%20latency-784%20ms-38e8b5?style=flat-square)
![Tests](https://img.shields.io/badge/offline%20tests-60%2F60%20passing-2ea043?style=flat-square)

<br/>



https://github.com/user-attachments/assets/f2e890e8-16a4-4c41-934c-5724a75a513d


**[Play Demo Video (`docs/reflex-demo.mp4`)](https://github.com/psychic-singularity/Reflex/blob/main/docs/reflex-demo.mp4)** · **[Direct Download](https://github.com/psychic-singularity/Reflex/raw/main/docs/reflex-demo.mp4)**

<br/>

[Architecture](ARCHITECTURE.md) · [Runtime Flow](docs/FLOW.md) · [Benchmarks](BENCHMARKS.md) · [Recorded Voice E2E](benchmarks/VOICE-E2E.md) · [Challenges (Word)](docs/CHALLENGES.docx)

</div>

---

## Highlights

- **Decoupled 4-loop pipeline** — `Observe` (30 FPS single replaceable frame), `Listen` (20 ms Deepgram Nova-3 chunks; optional Flux v2), `Infer` (UI Automation fast-path + cloud fallback), and `Execute` (validated Win32 `SendInput`).
- **Generic, zero per-app rules** — no hardcoded app names, UI labels, window titles, or fixed coordinates.
- **Safety first** — final speech gates every dispatch; clicks recheck foreground ownership, a `64×48` pixel patch, and unique UIA identity/bounds. Say **“stop”** or press **`F8`** anytime.
- **Zero idle cost** — screen changes alone never call a model; exact local commands cut cloud calls from **1.0 → 0.33 per trial**.

---

## Benchmark: Sequential Baseline vs. Latest Reflex

| Version | Correct | Under 1 s | Median | Mean | Timeouts | Wrong clicks | LLM calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Sequential baseline** (`9e2e7d2`, Gemini) | 16/20 | 0/20 (0%) | **1,646 ms** | 1,709 ms | 4 | 0 | 25 (1.0/trial) |
| **Latest Reflex** (`1060050094`, `local_fast=True`) | **9/9** | **6/9 (66.7%)** | **784 ms (< 1 s)** | **1,043 ms** | **0** | **0** | **3 (0.33/trial)** |

- **−52.4% median latency** (`1,646 ms → 784 ms`), **0 wrong clicks**, and **0 timeouts**.
- All **6 labelled and animated-motion clicks** completed locally in **`721–822 ms`** (`27–47 ms` post-final, 0 LLM calls). All **3 spoken corrections** bypassed the fast-path and resolved via OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`, 1 call each).
- **Why `784 ms`?** ~94% (`694–780 ms`) is Deepgram `speech_final`; Reflex itself takes only **`27–47 ms`**.
- Tests ran **generic, app-agnostic tasks** in an isolated native fixture (separate harnesses/routing stacks; see [BENCHMARKS.md](BENCHMARKS.md) and [benchmarks/VOICE-E2E.md](benchmarks/VOICE-E2E.md)).

---

## Setup Instructions

### Prerequisites
- Windows 10/11 with a primary display and microphone
- **Python 3.12** with Tkinter (included with the standard Windows installer)
- API keys for [Deepgram](https://console.deepgram.com/) and [OpenRouter](https://openrouter.ai/keys)

### 1. Clone and install

```powershell
git clone https://github.com/psychic-singularity/Reflex.git
cd Reflex
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Configure `.env`

Open `.env` and fill in your keys (keep `.env` private — it is git-ignored):

```env
DEEPGRAM_API_KEY=your_deepgram_key
PLANNER_PROVIDER=openrouter
OPENROUTER_API_KEY=your_openrouter_key
OPENROUTER_MODEL=qwen/qwen3.8-27b

# Speech defaults (match benchmark run 1060050094)
DEEPGRAM_HOST=api.deepgram.com
DEEPGRAM_MODEL=nova-3
DEEPGRAM_ENDPOINTING=250
```

| Setting | Description |
|---|---|
| `DEEPGRAM_API_KEY` | Streams microphone audio to Deepgram. Allow microphone access for desktop apps in Windows Settings. |
| `PLANNER_PROVIDER` | `openrouter` (benchmarked default), or optionally `gemini` / `cerebras` (supported in `planner.py`). |
| `OPENROUTER_API_KEY` | Used for corrections, paraphrases, typing, and visual-only screenshot fallback. |
| `OPENROUTER_MODEL` | Defaults to `qwen/qwen3.8-27b` (`reasoning` disabled, `provider.sort="latency"`). |
| `DEEPGRAM_MODEL` | Defaults to `nova-3` (`20 ms` chunks); `flux-general-en` enables optional Flux v2 turn-taking. |
| `DEEPGRAM_ENDPOINTING` | Trailing-silence ms for Nova-3 finalization (default `250`). |
| `DEEPGRAM_HOST` | Optional Deepgram host override (default `api.deepgram.com`). |

### 3. Run offline tests (no API keys or input needed)

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

### 4. Launch Reflex

- **Interactive panel:** Double-click **`Start Reflex.cmd`** (starts paused). Click **Preview** to test safely with zero input, or **Start live** to enable real clicks/typing.
- **CLI preview:** `.\.venv\Scripts\python.exe main.py --command "click seven"` (add `--live` only when you want real input).

> **Privacy note:** While listening, audio streams to Deepgram. For commands that fall back to the cloud planner, control labels or a screenshot of the primary display can be sent—even during preview or an unfinished utterance. Close sensitive windows first.

---

## Example Commands

Speak one command at a time and wait for the result:

| Say | What happens |
|---|---|
| **“Open Calculator”** | Launches/focuses a unique installed Start menu match locally |
| **“Click seven”** | Selects a uniquely labelled foreground control via UI Automation |
| **“Click the blue button”** | Escalates to a low-res screenshot when labels aren't enough |
| **“Type hello world”** | Types into the verified, enabled, non-password focused field |
| **“Press Tab”** / **“Scroll down”** | Dispatches allowed keys or pointer-scoped scrolling |
| **“Stop”** *(or press `F8`)* | Immediately halts listening and cancels pending dispatch |

---

## Documentation

| Doc | Contents |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Decoupled 4-loop design, Mermaid diagram, safety invariants, module map |
| [docs/FLOW.md](docs/FLOW.md) | Speech-to-action routing diagram |
| [BENCHMARKS.md](BENCHMARKS.md) | Sequential vs. latest comparison, latency breakdown, paid-API estimates |
| [benchmarks/VOICE-E2E.md](benchmarks/VOICE-E2E.md) | Per-trial breakdown for run `1060050094` |
| [docs/CHALLENGES.docx](docs/CHALLENGES.docx) | Key engineering challenges and solutions (Word) |
