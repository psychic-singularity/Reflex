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

## Endpointing comparison on three repeated clips

Both runs used the same recorded seven, animated seven and spoken correction clips, live Deepgram and Gemini, and the same fixture controls.

| Endpointing | Correct | STT median | Total median | Total results (ms) | Gemini timeout |
|---|---:|---:|---:|---|---:|
| 150 ms | 2/3 | 627 ms | 1865 ms (successful only) | timeout, 1865, 3734 | 1 |
| 250 ms | 3/3 | 720 ms | 1371 ms | 1371, 1363, 1850 | 0 |

The 150 ms setting shortened speech finalization in these three samples. Gemini response times were 8013 ms, 1276 ms and 1088 plus 3021 ms for correction. At 250 ms Gemini took 653 ms, 807 ms and 470 plus 1032 ms. This tiny adjacent comparison is dominated by observed provider variance and cannot show endpointing caused the Gemini difference. It also gives no evidence that lowering endpointing improves total latency. Keep 250 ms until a larger paired run indicates otherwise. Both sets are in runs/voice-e2e.jsonl.
