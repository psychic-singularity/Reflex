# Reflex Architecture

Reflex is a single-action, voice-controlled Windows agent built around one generic pipeline—no app-specific handlers, hardcoded UI labels, window titles, or fixed coordinates.

It decouples **perception**, **speech**, **inference**, and **execution** so screen capture, audio streaming, UI Automation scanning, and speculative planning overlap while the user speaks. Dispatch always waits for final speech and fresh target validation.

## High-Level Flow

```mermaid
flowchart LR
    subgraph Observe["1. Observe (30 FPS)"]
        O1["Thread-local mss capture"] --> O2["Replace single latest frame"]
    end

    subgraph Listen["2. Listen (Streaming)"]
        L1["20 ms PCM mic chunks"] --> L2["Deepgram Nova-3 / Flux v2"]
        L2 --> L3["Versioned transcript revisions"]
    end

    subgraph Infer["3. Infer (Concurrent)"]
        I0{"Explicit app launch?"}
        I1["Windows UI Automation scan"]
        I2{"Exact unique match?"}
        I3["Local fast-path (0 LLM calls)"]
        I4["Planner: control IDs"]
        I5["Planner: low-res screenshot"]
    end

    subgraph Execute["4. Execute (Guarded)"]
        E1["Wait for final speech"]
        E2{"Target & focus valid?"}
        E3["Win32 SendInput (once)"]
        E4["Reject stale intent"]
    end

    O2 -. "latest frame" .-> I1
    O2 -. "fallback frame" .-> I5
    L3 --> I0
    I0 -- "Yes (after final)" --> E2
    I0 -- "No" --> I1
    I1 --> I2
    I2 -- "Yes" --> I3 --> E1
    I2 -- "No / guard word" --> I4
    I4 -- "needs vision / empty map" --> I5
    I4 -- "action" --> E1
    I5 -- "action" --> E1
    E1 --> E2
    E2 -- "Yes" --> E3
    E2 -- "No" --> E4
```

## Four Decoupled Loops

| Stage | Responsibility | Key Mechanism |
|---|---|---|
| **Observe** | Keep current screen state available without stalling inference | Captures at a target of **30 FPS** using a persistent thread-local `mss` handle. Overwrites a single `latest` frame; never queues stale frames and never triggers a model call on pixel changes alone. |
| **Listen** | Stream speech with low buffering and instant revision detection | Sends **20 ms** (`blocksize=320`) PCM chunks over WebSocket to Deepgram Nova-3 (`interim_results=true`, `endpointing=250`, `open_timeout=20`), or optionally Flux v2 (`flux-general-en`) with confidence-gated turn-taking. |
| **Infer** | Produce at most one validated action while speech finishes | Reads foreground controls on the first interim. Runs either the generic exact-match local fast-path (zero LLM calls) or a single active speculative cloud call over numbered control labels (with screenshot fallback). |
| **Execute** | Prevent stale, wrong, or unsafe OS input | Blocks until `speech_final`, revalidates target and focus state, and sends one action via direct Win32 `SendInput` (`ctypes`). Preview mode skips dispatch entirely. |

## Decision & Routing Pipeline

Both the Tkinter panel (`panel.py`) and the CLI (`main.py`) instantiate the exact same `Agent`:

1. **Standalone app launch:** Finalized `"open / launch / start <app>"` commands resolve uniquely against the Windows Start menu inventory (`apps.py`). Launching enables `AllowSetForegroundWindow(ASFW_ANY)` and uses an `AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow` fallback so focus transfers cleanly off the Reflex panel.
2. **Foreground UI Automation map:** A dedicated COM worker thread (`accessibility.py`) initializes UI Automation filters once at startup and queries fresh visible, enabled, non-password controls per turn. A `250 ms` budget, over `100` candidates, or a still-running previous COM scan falls back to screenshot grounding without queuing stale work.
3. **Generic local fast-path (`local_fast=True`):** Before calling the cloud planner, `local_match()` resolves unambiguous exact single actions:
   - `click` / `tap` / `hit` / `press` matching exactly **one** foreground UIA label (with generic spoken-digit normalization for `zero`–`nine`).
   - `scroll up|down [1–8]`, allowed `key` presses, and allowed `hotkey` chords.
   - Any phrase containing compound, negation, or correction words (`and`, `then`, `wait`, `actually`, `no`, `not`, `don't`, `cancel`, etc.), duplicate labels, typing, or visual descriptions always falls through to the model.
4. **Cloud planner fallback:** Sends numbered control labels first (with `responseJsonSchema` on Gemini, `reasoning` disabled and `provider.sort="latency"` on OpenRouter, and `reasoning_effort="none"` on Cerebras). If labels lack visual context or are unavailable, Reflex escalates to a low-resolution screenshot (`MEDIA_RESOLUTION_LOW` on Gemini). Sessions pre-warm an HTTP keep-alive connection (`keepalive_expiry=120`, `8 s` deadline) at startup.
5. **Single-action validation:** `planner.validate()` enforces a strict JSON schema covering `click`, `type` (printable ASCII, ≤ 200 chars), `key` (11 allowed keys), `hotkey` (8 allowed chords), `scroll` (−8..8), `open` (spoken app name must appear in the request), and `blocked`. There is no multi-step autonomous loop or automatic retry.

## Concurrency & Safety Invariants

- **Backpressure:** At most one active frame slot (`latest`) and one active inference lock (`asyncio.Lock`). The frame used to plan stays pinned for post-inference validation while background capture continues replacing `latest`.
- **Mid-sentence corrections:** Every normalized transcript change increments `version`, cancels the active task, and records `discarded_draft` so the replacement planner call resolves to the speaker's last intended action. Capped at two speculative drafts per utterance; further revisions wait for final speech.
- **Punctuation-safe draft reuse:** Interim-to-final updates differing only by trailing punctuation or casing reuse the in-flight draft instead of restarting the request. Literal text re-planning runs only for `type` actions so casing stays exact.
- **Zero idle inference:** Screen motion alone never calls a model. Planning starts only on speech transcripts.
- **Final-speech gate:** Speculative drafts and local matches never send input until `speech_final` sets `finalized`.
- **Kill switch:** `F8`, **Pause**, or saying `"stop"` halts listening and cancels pending dispatch. `SendInput` rechecks `F8` and foreground ownership before every action (and before every character while typing).

### Pre-Dispatch Revalidation

| Action | Required checks immediately before `SendInput` |
|---|---|
| **Click (mapped UIA)** | Same `version`, not stopped, same foreground `HWND`, `owns_point`, unchanged `64×48` pixel patch, **and** identical unique UIA identity & bounds. |
| **Click (vision)** | Same `version`, not stopped, same foreground `HWND`, `owns_point`, **and** unchanged `64×48` pixel patch. |
| **Type / Key / Hotkey** | Same `version`, not stopped, same foreground `HWND`, **and** same enabled, non-password UIA focus `RuntimeId`. (Unrelated pixel motion does not block.) |
| **Scroll** | Same `version`, not stopped, same foreground `HWND`, same underlying window handle under the pointer, **and** pointer jitter ≤ `8 px`. |

## Scheduling Modes

| Mode | Planning starts | Context strategy | Local fast-path |
|---|---|---|---|
| **Hybrid** *(default)* | 2-word partial or final | Foreground UIA controls first; screenshot if needed | Enabled (`local_fast=True` in CLI/panel) |
| **Concurrent** | 2-word partial or final | Latest screenshot | Disabled |
| **Sequential** | Final speech only | On-demand screenshot | Disabled |

## Module Map

| File | Responsibility |
|---|---|
| `agent.py` | Orchestrates versioning, cancellation, draft reuse, `local_match()`, final-speech gating, and pre-dispatch revalidation |
| `speech.py` | Deepgram Nova-3 / Flux v2 WebSocket streaming, `20 ms` chunking, and confidence-gated Flux turn events |
| `accessibility.py` | Dedicated single-thread COM worker for Windows UI Automation scans, focus identity, and window ownership |
| `planner.py` | Provider-agnostic action prompt, strict JSON validator, TLS pre-warming, and Gemini / OpenRouter / Cerebras adapters |
| `brain.py` | Pure helpers for command normalization, coordinate bounds, `64×48` pixel-patch comparison, and JPEG encoding |
| `apps.py` | Start menu app resolution, `AllowSetForegroundWindow`, 64-bit Win32 `HWND` lookup, and `AttachThreadInput` focus transfer |
| `main.py` | Persistent thread-local `mss` screen capture, direct Win32 `SendInput` dispatch, `F8` monitor, and CLI runner |
| `panel.py` | Always-on-top Tkinter controller (starts paused; masks itself out of screenshots; explicit **Preview** / **Start live**) |
