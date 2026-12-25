# Reflex architecture

The panel and CLI create the same Agent. Each new transcript revision cancels pending work. Each final instruction can send at most one action. F8, Pause and spoken stop end listening.

## Timing

| Mode | When planning starts | Context |
|---|---|---|
| Hybrid (default) | Stable partial or final | Windows controls first, screenshot after final speech if needed |
| Concurrent | Stable partial or final | Latest screenshot |
| Sequential | Final speech | On-demand screenshot |

Speech streams to Deepgram Nova-3. An interim transcript of at least two words can start a draft after 150 ms. A changed transcript discards the draft. At most one speculative Gemini request starts per turn. Final speech gates every dispatch. Concurrent and hybrid capture at a target of 30 FPS and replace the previous frame. Idle capture makes no Gemini calls.

## Decision

Explicit app launches wait for final speech and use a unique Windows Start menu entry. The panel preloads the inventory. Normal input requires another foreground window.

Hybrid reads a cached Windows UI Automation list on a dedicated worker. It excludes disabled, offscreen and password controls. A timeout of 250 ms or over 100 candidates leads to screenshot fallback. Gemini sees numbered labels. Windows retains runtime IDs and bounds. If labels are insufficient, Gemini can request a screenshot. The panel masks itself. Each model request has an eight-second deadline.

The planner validates a single JSON action. A model-selected application name must appear in the user's request. There is no task loop or automatic retry. Preview never sends input.

## Dispatch

The agent checks command version, stop state and foreground window. Clicks require a stable 64 by 48 pixel patch and window ownership. Mapped clicks also require the same unique control, identity and bounds. Typing, hotkeys and keys require the same enabled, non-password UI Automation focus identity. Scrolling requires the same underlying window and pointer position within eight pixels. Neither requires a pixel-perfect display.

The published trials measured an older revision. New harness runs restrict dispatch to fixture clicks and use separate output files. See [benchmarks](BENCHMARKS.md).
