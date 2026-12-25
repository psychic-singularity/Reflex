# Recorded voice end-to-end check (`1060050094`)

Live Deepgram Nova-3 (`250 ms` endpointing, `20 ms` chunks), OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`), generic exact-match `local_fast=True`, persistent thread-local `mss` capture, and real global Win32 `SendInput` clicks constrained to disposable native buttons in a separate fixture process.

| Trial | Scene | Route | LLM calls | STT final (ms) | Post-final (ms) | Total (ms) | Outcome |
|---|---|---|---:|---:|---:|---:|---|
| 1 | label | `local` | 0 | 694 | 27 | 721 | correct |
| 2 | motion | `local` | 0 | 708 | 47 | 754 | correct |
| 3 | correction | `controls` | 1 | 746 | 541 | 1287 | correct |
| 4 | label | `local` | 0 | 780 | 42 | 822 | correct |
| 5 | motion | `local` | 0 | 745 | 39 | 784 | correct |
| 6 | correction | `controls` | 1 | 715 | 691 | 1405 | correct |
| 7 | label | `local` | 0 | 714 | 40 | 754 | correct |
| 8 | motion | `local` | 0 | 730 | 41 | 771 | correct |
| 9 | correction | `controls` | 1 | 702 | 1386 | 2087 | correct |

- **Result:** 9/9 correct, 0 wrong clicks, 0 timeouts, **6/9 under 1 second**
- **Latency:** median **784 ms**, mean **1,043 ms**, range **721–2,087 ms**
- **LLM calls:** **3** total (0 on all six local clicks; 1 on each of the three spoken corrections)
- **Latency split on local clicks:** Deepgram `speech_final` took `694–780 ms` (~94%); Reflex validation and `SendInput` took `27–47 ms` (~6%).
- **Scope:** Uses recorded commands (`seven.wav`, `correction.wav`) and disposable buttons with unrelated windows masked. See [BENCHMARKS.md](../BENCHMARKS.md) for the comparison against the sequential baseline.
