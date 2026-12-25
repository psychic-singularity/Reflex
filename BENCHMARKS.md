# Reflex benchmark results

## Sequential baseline vs. latest Reflex run

| Version | Correct | Under 1 s | Median | Mean | P95 / Max | Timeouts | Wrong clicks | Cloud LLM calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Sequential baseline** ([paced CSV](benchmarks/trials-paced.csv), agent `9e2e7d2`) | 16/20 | 0/20 (0%) | **1,646 ms** | 1,709 ms | 2,133 ms | 4 | 0 | 25 (1.0/trial) |
| **Latest Reflex** (run `1060050094`, `local_fast=True`) | **9/9** | **6/9 (66.7%)** | **784 ms** | **1,043 ms** | **2,087 ms** | **0** | **0** | **3 (0.33/trial)** |

**Headline improvement:** Median speech-end-to-click latency fell from **`1,646 ms` to `784 ms` (−52.4%)**, under-1-second completions rose from **0% to 66.7%** (100% of labelled and animated-motion clicks, `721–822 ms`), timeouts fell from **4 to 0**, and cloud LLM calls dropped from **1.0 to 0.33 per trial**.

> **Method note:** All tests ran **generic, app-agnostic tasks** in an isolated native Windows fixture—not tuned to any particular application (no per-app rules, window titles, hardcoded labels, or fixed coordinates). The two rows come from different test harnesses and routing stacks. Sequential (`9e2e7d2`) replayed timed Deepgram events across 20 required clicks (label, motion, color, correction) plus 5 moved-target checks (4/5 rejected, 1 timed out) using window-local dispatch and Gemini 3.1 Flash-Lite. Run `1060050094` replayed recorded audio live through Deepgram Nova-3 (`250 ms` endpointing, `20 ms` chunks) into the current single-action agent with generic exact-match UI Automation fast-path (`local_fast=True`), OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`), and real global Win32 `SendInput` clicks constrained to disposable native buttons (3 label, 3 motion, 3 spoken corrections).

## Latest run breakdown (`1060050094`)

| Trial | Scene | Route | LLM calls | STT final (ms) | Post-final (ms) | Total (ms) | Outcome |
|---|---|---|---:|---:|---:|---:|---|
| 1 | label | `local` | 0 | 694 | 27 | **721** | correct |
| 2 | motion | `local` | 0 | 708 | 47 | **754** | correct |
| 3 | correction | `controls` | 1 | 746 | 541 | 1,287 | correct |
| 4 | label | `local` | 0 | 780 | 42 | **822** | correct |
| 5 | motion | `local` | 0 | 745 | 39 | **784** | correct |
| 6 | correction | `controls` | 1 | 715 | 691 | 1,405 | correct |
| 7 | label | `local` | 0 | 714 | 40 | **754** | correct |
| 8 | motion | `local` | 0 | 730 | 41 | **771** | correct |
| 9 | correction | `controls` | 1 | 702 | 1,386 | 2,087 | correct |

### Why is the median `784 ms`?

On all six local clicks (`721–822 ms`):
- **Deepgram `speech_final` (`endpointing=250`):** `694–780 ms` (**~94% of total latency**)
- **Reflex itself (UIA recheck + patch check + Win32 `SendInput`):** `27–47 ms` (**~6% of total latency**)

Spoken corrections (`1,287–2,087 ms`) intentionally bypass the local fast-path and use the cloud planner (1 call each, clicking only `8`, 0 wrong clicks).

## Sequential baseline breakdown (`benchmarks/trials-paced.csv`)

| Scenario | Correct | Median | Under 1 s | Other outcomes |
|---|---:|---:|---:|---|
| Label | 5/5 | 1,655 ms | 0/5 | — |
| Motion | 3/5 | 1,947 ms | 0/5 | 2 timeouts |
| Color | 4/5 | 1,633.5 ms | 0/5 | 1 rejected |
| Correction | 4/5 | 1,575.5 ms | 0/5 | 1 timeout |
| Moved | — | — | — | 4/5 stale rejected, 1 timeout |

*(The raw CSV files `benchmarks/trials-paced.csv` and `benchmarks/trials.csv` remain in the repository for auditability.)*

## OpenRouter synthetic all-tasks caveat

In a separate 12-task synthetic probe (no microphone or desktop input), `qwen/qwen3.8-27b` (`provider.sort="latency"`, reasoning disabled) passed **11/12**: label click, correction, visual escalation (`190 ms`), blue-button screenshot grounding (`291 ms`), missing target, typing, key, hotkey, scroll down (`212 ms`, `-4`), app launch, and unsafe block. One miss: `"click seven then type hello"` returned `click id:0` instead of `blocked` with reasoning disabled.

## Reproduce

```powershell
# Audit the sequential baseline offline (no API keys required)
.\.venv\Scripts\python.exe benchmarks\report.py benchmarks\trials-paced.csv

# Re-run the latest recorded-voice fixture check (live APIs + disposable fixture clicks)
$env:PLANNER_PROVIDER="openrouter"
.\.venv\Scripts\python.exe -m benchmarks.voice_e2e --recorded
```

## Future improvements with paid APIs (non-local commands)

**Estimated gain from steady fast inference:** **`425 ms` at the median** (`283–1,116 ms` across the three corrections in run `1060050094`). Subtracting the observed warm median of the fastest OpenRouter backend (`222 ms` across `205 / 222 / 271 ms`) from the correction model calls (`505 / 647 / 1,338 ms`) gives **`1,405 − (647 − 222) = 980 ms`** projected median (range **`971–1,004 ms`**) if latency stayed steady at that backend instead of hitting slower hops.

The generic local fast-path already executes exact single-label clicks, scrolls, keys, and hotkeys with zero LLM calls (`27–47 ms` post-final; `721–822 ms` total). The estimates below apply to **non-local** commands (spoken corrections currently **`1,287–2,087 ms`**, median **`1,405 ms`** in run `1060050094`: ~`715 ms` Deepgram `speech_final` + `505–1,338 ms` OpenRouter + ~`40 ms` Reflex). These are engineering estimates anchored to observed component timings, **not** measured results.

| Change | Measured anchor | Estimated saving | Projected non-local total |
|---|---|---:|---:|
| **Direct fast inference host** (e.g., paid Cerebras / dedicated backend) | OpenRouter fast backend already hit **`181–291 ms`** vs. `505–1,338 ms` spikes | **~250–1,050 ms** *(~350–400 ms at median)* | **~900–1,050 ms** |
| **Paid quotas + hedged fallback** (race two backends) | Eliminates 8 s timeouts (`1059356086`) and clips `1,338 ms` tail spikes | **~400–800 ms on tail** *(~0 ms on fast trials)* | **~950–1,300 ms P95** |
| **Persistent multimodal realtime session** (WebRTC / WebSocket) | Removes separate Deepgram `speech_final` (`~715 ms`) → HTTP hop | **~650–1,100 ms** *(depends on turn detection)* | **~400–750 ms** |
| **Foreground vision crop + prompt caching** | Synthetic `720×320` blue button hit **`291 ms`** (fast) / `768 ms` (slow) | **~50–150 ms** on full `1280×800` screenshots | **~1,000–1,250 ms** *(vision + STT)* |
| **Nearest regional STT endpoint** | Transport RTT portion of `~715 ms` `speech_final` | **~20–80 ms** *(does not cut `250 ms` silence wait)* | **~1,325–1,385 ms** |

*(Note: paid STT tiers alone do not remove the trailing-silence endpointing window needed to keep zero wrong clicks on spoken corrections. A realtime WebRTC session would need fresh live correction testing before claiming zero wrong clicks.)*
