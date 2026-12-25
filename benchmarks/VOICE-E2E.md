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
