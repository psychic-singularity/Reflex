# Reflex architecture

The panel and CLI create the same Agent. Each new transcript revision cancels pending work. Each final instruction can send at most one action. F8, Pause and spoken stop end listening.

## Timing

| Mode | When planning starts | Context |
|---|---|---|
| Hybrid (default) | Two-word partial or final | Windows controls first, early screenshot if needed |
| Concurrent | Two-word partial or final | Latest screenshot |
| Sequential | Final speech | On-demand screenshot |

Speech streams to Deepgram Nova-3 (`blocksize=320`, 20 ms chunks; configurable `DEEPGRAM_HOST` and `DEEPGRAM_ENDPOINTING`) or optionally Deepgram Flux v2 (`DEEPGRAM_MODEL=flux-general-en`) with confidence-gated early drafting. An interim transcript of at least two words can start a draft immediately. A changed normalized transcript discards the draft and passes the discarded text on revision; matching punctuation/casing updates reuse the in-flight draft (re-planning only for literal `type` text). One draft can include a control query followed by a screenshot request. The first interim starts context collection for the original window. One revised interim can replace an active draft. Further revisions cancel stale work and wait for final speech. Click validation overlaps the control recheck and fresh capture. Final speech gates every dispatch. Concurrent and hybrid capture at a target of 30 FPS using a persistent thread-local `mss` instance and replace the previous frame. Idle capture makes no Gemini calls.

## Decision

Explicit app launches wait for final speech and use a unique Windows Start menu entry. The panel preloads the inventory. Normal input requires another foreground window.

A dedicated worker prepares the Windows UI Automation query at startup. Hybrid reuses its filters and reads fresh controls on each scan. It excludes disabled, offscreen and password controls. A timeout of 250 ms or over 100 candidates leads to screenshot fallback. If an earlier COM scan is still running, skip queuing another scan. A missing recheck rejects a mapped click.

When `local_fast=True` (default in CLI, panel and `voice_e2e.py`; off in pure-model baselines), `agent.py` checks a generic exact-match single action (`click <unique foreground UIA label>`, `scroll`, `key`, `hotkey`) before calling the planner. Phrases containing compound, negation or correction words, duplicates, typing and visual descriptions always fall through to the model. Every local action still waits for final speech and runs full pre-dispatch revalidation.

Otherwise Gemini sees numbered labels with `responseJsonSchema`. Windows retains runtime IDs and bounds. If labels are insufficient, Gemini can request a screenshot (`MEDIA_RESOLUTION_LOW`). The panel masks itself. Both CLI and panel pre-warm an HTTP keep-alive connection (`keepalive_expiry=120`, 8 s timeout) when a session starts. Each model request has an eight-second deadline.

The planner validates a single JSON action. A model-selected application name must appear in the user's request. There is no task loop or automatic retry. Preview never sends input.

## Dispatch

The agent checks command version, stop state and foreground window. Clicks require a stable 64 by 48 pixel patch and window ownership. Mapped clicks also require the same unique control, identity and bounds. Typing, hotkeys and keys require the same enabled, non-password UI Automation focus identity. Scrolling requires the same underlying window and pointer position within eight pixels. Neither requires a pixel-perfect display. Live desktop dispatch calls Win32 `SendInput` directly via `ctypes` with F8 and foreground checks.

The published trials measured an older revision. New harness runs restrict dispatch to fixture clicks and use separate output files. See [benchmarks](BENCHMARKS.md).

## Optional Cerebras planner

Set PLANNER_PROVIDER=cerebras, CEREBRAS_API_KEY in .env and CEREBRAS_MODEL=qwen-3.8-27b. The selected provider handles both labels and screenshots through the existing HTTP client, prompt and action validator. Reasoning is disabled and responses are limited to 256 tokens. Gemini remains the default. No live provider test was run.

## OpenRouter

Set PLANNER_PROVIDER=openrouter, OPENROUTER_API_KEY and OPENROUTER_MODEL=qwen/qwen3.8-27b in .env. OpenRouter shares the Cerebras chat completion adapter, existing HTTP client and action validation. Requests disable reasoning, sort providers by latency (`provider: {"sort": "latency"}`) and cap output at 256 tokens.
