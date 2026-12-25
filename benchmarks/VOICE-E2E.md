# Recorded voice to real click test

The current single-action agent at 7ae85fc used real-time replay of the existing seven and correction WAV recordings into Deepgram, live Gemini decisions, global PyAutoGUI clicks and native checkbox-state verification. No new microphone recording was made. The desktop adapter limited global clicks to disposable native buttons and masked unrelated pixels. This is a diagnostic run, not a direct repeat of the original window-local benchmark.

Nine repeat trials completed. Four produced correct verified clicks and five sent no click. No wrong click was verified. Rejections were two target changes, one focus change, one blocked action and one fixture-only RuntimeError. No provider timeout was recorded in this run. The fixture RuntimeError occurred because the global input wrapper rejected a foreground window other than its fixture. Those fixture and focus failures limit interpretation of the success rate as agent accuracy.

Successful speech-end-to-dispatch times were 2690, 2295, 3325 and 1706 ms. Median 2492.5 ms, range 1706–3325 ms. Median Deepgram finalization delay on successful trials was 710.5 ms. Median final-transcript-to-dispatch was 1772 ms. These latter times include remaining model work, screenshot upload, target validation and dispatch. They do not isolate Gemini inference.

The earlier three-trial diagnostic rerun succeeded at 2110, 2755 and 2602 ms. A preceding interrupted attempt failed three times. None of these attempts is substituted into the nine-trial run. Raw per-attempt rows remain in ignored runs/voice-e2e.jsonl.

The session continued between rejected commands. Intermittent non-execution remains reproducible. The current implementation cannot be described as consistently sub-second or fully reliable. No broad API outage can be inferred from these measurements.

## User interaction during the run

After the run, the user reported typing during testing. This is a known confound for focus, control and screenshot validation, and may explain some or all of the rejected trials. The rows are retained. Four successful latencies remain observed measurements, while 4/9 must not be presented as an isolated reliability score or proof of random failures. A clean hands-off rerun is needed to estimate interruption frequency.

## Hands-off rerun after replay fixes

Run 1026683125 used the same existing recordings and three repeats of labelled clicks, animated-scene clicks and spoken corrections. Eight of nine attempts sent correct verified clicks. No wrong click or Gemini timeout was observed. Trial nine reported no usable foreground before a model call or final transcript, so it is a pre-dispatch focus failure and has no latency sample.

Successful speech-end-to-action times were 1820, 2289, 1783, 1570, 1775, 2121, 1870 and 2743 ms. The median is 1845 ms and range 1570–2743 ms. Median STT finalization is 716.5 ms. Median final-transcript-to-action is 1110.5 ms. These medians describe the successful eight trials only.

All eight successes used screenshot fallback and one model call each. The session recovered between commands, but a foreground failure remains. This does not prove general desktop reliability. No keyboard or scroll action was exercised in this live run.

An intervening aborted rerun lost initial window focus and later received Deepgram NET0001 because the recording feeder stopped sending samples after EOF. The harness now maps the Tk window before selecting native fixture focus and continues sending silence until cancellation. These were test-harness changes, not production fixes. The Windows adapter is now restricted to exposing the fixture as a usable foreground. Raw diagnostic attempts remain preserved.

## Early inference and separate native control process

Run 1027057888 replayed the same nine recorded commands with live Deepgram, Gemini and global clicks constrained to disposable buttons. The earlier harness hosted the buttons on the Tk event loop. An isolated diagnostic took 1262–1624 ms to return three controls there, exceeding the 250 ms lookup budget. This run uses the existing separate native fixture process to service Windows messages. The agent also starts drafting immediately on two words. Both changes affect the comparison.

| Trial | Scene | STT final (ms) | After final (ms) | Total (ms) | Gemini requests (ms) |
|---|---|---:|---:|---:|---|
| 1 | label | 723 | 379 | 1101 | 564 |
| 2 | motion | 717 | 228 | 945 | 472 |
| 3 | correction | 711 | 442 | 1153 | 466, 381 |
| 4 | label | 727 | 506 | 1233 | 711 |
| 5 | motion | 729 | 311 | 1040 | 586 |
| 6 | correction | 725 | 492 | 1217 | 816, 444 |
| 7 | label | 759 | 208 | 968 | 449 |
| 8 | motion | 705 | 241 | 947 | 455 |
| 9 | correction | 729 | 555 | 1283 | 808, 480 |

All nine attempts activated the intended button, including all three corrections. Three of nine took under a second. Median 1101 ms, range 945–1283 ms. All first requests started on partial transcripts. Each correction required a replacement request. Every lookup returned three controls. The live run exercised no screenshot fallback. Early image inference and cancellation were checked offline with fake input. Speech end uses Deepgram's word timestamp and dispatch is timed after input returns. The test adapter skips keyboard and pointer context lookup and masks unrelated windows. These timings cannot establish normal panel performance or rule out intermittent failures elsewhere.

## Generic local fast-path + OpenRouter `sort=latency` (run `1060050094`)

Same recordings and separate native fixture process, with `20 ms` Nova-3 chunks (`endpointing=250`), persistent thread-local `mss` capture, direct Win32 `SendInput`, OpenRouter `qwen/qwen3.8-27b` (`provider.sort="latency"`), and generic exact-match `local_fast=True`.

| Trial | Scene | Route | LLM calls | STT final (ms) | After final (ms) | Total (ms) | Outcome |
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

**Summary:** 9/9 correct, 0 wrong clicks, 0 timeouts, **6/9 under 1 second**, **median 784 ms** (range 721–2,087 ms), 3 total LLM calls. On all six local clicks, Deepgram `speech_final` accounts for 694–780 ms (~94%) and Reflex validation + dispatch accounts for 27–47 ms (~6%). All three corrections bypassed `local_match()` and resolved via OpenRouter with 1 call each.

**Pure model-routed comparison runs (same session, `local_fast=False`):**
- `1059356086` (Nova-3 250 ms, Gemini): 8/9 correct, 0 wrong, 1 timeout (7,986 ms), 0/9 < 1 s, median 1,376.5 ms (1,145–3,422 ms).
- `1059493411` (Nova-3 250 ms, OpenRouter default): 9/9 correct, 0 wrong, 0 timeout, 1/9 < 1 s (`985 ms`), median 1,134 ms (985–1,707 ms).
- `1059571065` (Flux v2 `eot=0.5`, OpenRouter default, 3 trials): 3/3 correct, 0 wrong, 0 timeout, 0/3 < 1 s, median 1,128 ms (1,112–1,139 ms; `post_final` 45–54 ms on label/motion, `stt_ms` 286 ms on correction).
- `1059605401` (Nova-3 150 ms, OpenRouter default, 3 trials): 3/3 correct, 0 wrong, 0 timeout, 1/3 < 1 s (`987 ms`), median 1,715 ms (987–2,234 ms; `stt_ms` median 610 ms).
- `1059668849` (Nova-3 250 ms, OpenRouter `sort=latency`): 9/9 correct, 0 wrong, 0 timeout, 3/9 < 1 s (`750, 750, 998 ms`), median 1,299 ms (750–1,858 ms).
