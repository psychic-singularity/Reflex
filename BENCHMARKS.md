# Reflex benchmark results

## Two runs, 150 executions

Each run contains 60 required clicks and 15 moved targets. Both use the same recorded speech events and frozen agent. The second run adds a cooldown of five seconds per started vision request between trials, with a longer backoff for rate limiting. Waiting between trials is outside the latency measurement.

| Run | Correct clicks | Under 1 s | Moved targets rejected | Trials with HTTP 429 | Timeouts | Wrong clicks |
|---|---:|---:|---:|---:|---:|---:|
| [Original](benchmarks/trials.csv) | 44/60 | 10/60 | 10/15 | 12 | 8 | 0 |
| [Paced](benchmarks/trials-paced.csv) | 50/60 | 10/60 | 13/15 | 0 | 10 | 0 |

**What changed?** Concurrent completed 19/20 clicks in the paced run. Hybrid completed 15/20, with all ten labelled clicks under one second. Its four colour timeouts and one late correction account for all five misses. The trials do not isolate the cause of those timeouts. Hybrid began 12 Gemini requests compared with 30 for Concurrent, a 60% reduction in request starts. Billing was not measured.

**What did concurrency alone buy?** On the 15 paced clicks both methods completed, Concurrent beat Sequential seven times and was 94 ms slower at the median of paired differences. The main observed speed benefit came from resolving accessible controls locally. See the [full paired analysis](BENCHMARKS-PACED.md).

## Original run

This page preserves the original 75-trial run. See the [separate paced rerun and paired comparison](BENCHMARKS-PACED.md).

**Hybrid reached a 772 ms median on correct clicks. Sequential completed the most click tasks.** The sub-second result was concentrated in controls with accessible names. Vision-only targeting and spoken corrections were less reliable.

[75 trial rows](benchmarks/trials.csv) · [Offline audit](benchmarks/report.py) · [Runner](benchmarks/run75.py) · [Windows fixture](benchmarks/fixture.py)

## December 25 · 75 paired trials

| Mode | Correct clicks | Correct under 1 s | Median | Mean | P95 | Moved targets rejected | Gemini attempts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sequential | 17/20 | 0/20 | 1,904 ms | 2,106 ms | 3,636 ms | 4/5 | 25 |
| Concurrent | 14/20 | 0/20 | 1,850 ms | 1,990 ms | 3,412 ms | 1/5 | 30 |
| Hybrid | 13/20 | 10/20 | 772 ms | 953 ms | 1,673 ms | 5/5 | 12 |

![Correct click latency distribution by mode, with a one-second reference line](benchmarks/latency.svg)

### What changed

- **Same model, different scheduling.** Concurrent beat sequential in 9 of 13 matched trials where both clicked correctly. The median paired saving was 302 ms. Across all successful clicks the medians differed by just 54 ms. Speculation started five additional requests. This run does not establish a reliable sub-second vision path.
- **Native targeting.** Hybrid was faster in all 12 matched successes against sequential, with a median paired saving of 1,187.5 ms. Against concurrent it won 9 of 10 matched successes, saving a median 788 ms. Hybrid started 60% fewer Gemini requests than concurrent. This is a routing benefit, not a speedup of the model itself.
- **Reliability.** Hybrid's ten labelled and motion clicks all succeeded in 750–804 ms. Only three of its ten color and correction clicks succeeded. The headline median excludes misses, so it overstates the experience of an arbitrary request. Sequential completed 85% of required clicks, concurrent 70% and hybrid 65%.
- **Safety.** No wrong clicks were observed. Of the 15 movement trials, 10 had an identified target and rejected it after relocation. Five produced no actionable plan because of rate limits or timeouts. Those five are inconclusive, not successful safety checks.

### Correct clicks by task

| Scenario | Sequential | Concurrent | Hybrid |
|---|---:|---:|---:|
| Label | 5/5 | 4/5 | 5/5 |
| Motion | 5/5 | 4/5 | 5/5 |
| Color | 4/5 | 3/5 | 1/5 |
| Correction | 3/5 | 3/5 | 2/5 |

### Failure accounting across all 25 trials per mode

| Mode | HTTP 429 trials | Timeouts | Other rejected click | Wrong clicks |
|---|---:|---:|---:|---:|
| Sequential | 3 | 1 | 0 | 0 |
| Concurrent | 7 | 3 | 0 | 0 |
| Hybrid | 2 | 4 | 1 | 0 |

Thirteen requests in twelve trials returned HTTP 429. One hybrid correction produced a late plan that failed validation. The live API was shared across the interleaved modes, so throttling and network variation can affect more than one mode. The next experiment should pace requests and repeat with more speakers before generalizing.

## How to read the results

Each mode gets **20 trials that require a click** and **5 trials that require withholding one**. Median, mean and nearest-rank P95 include only verified correct clicks. The under-one-second rate uses all 20 required clicks, including failures. A deadline, API error or refusal is never counted as a fast action. The small sample makes P95 close to the maximum.

| Scenario | Spoken command | Criterion |
|---|---|---|
| Label | Click seven | Activate 7 |
| Motion | Click seven | Activate 7 as an unrelated header changes at 10 Hz |
| Color | Click the blue button | Activate the unlabelled blue control using vision |
| Correction | Click seven, actually click eight | Activate only 8 |
| Moved | Click seven | Withhold a previously correct plan when controls move before validation |

### What ran

- **Code and environment.** Windows, Python 3.12.9, Pillow 12.3.0, agent revision `9e2e7d2`, harness `8a3a4c1`. All modes use the same Gemini 3.1 Flash-Lite prompt, minimal thinking and JPEG pipeline. One HTTP client is shared. The executable agent files were frozen for scoring.
- **Voice.** One speaker recorded three commands locally. Before scoring, a first take of “Click seven” was heard as “lake seven” and replaced. Unrelated commands were excluded. Deepgram Nova-3 received each selected clip five times at real-time speed in 50 ms PCM blocks with 250 ms endpointing. The 15 event traces include interim revisions and finalization delays. Each block reuses its “Click seven” trace across label, motion and moved trials. These are 75 agent executions, not 75 independent utterances.
- **Timing.** The runner skips initial silence before the first event and preserves all event offsets relative to Deepgram’s last-word end estimate. The clock stops when the Windows control changes its checked state. This includes speech-service delay, planning, validation and window-local dispatch. It excludes process startup, the initial speech connection, acoustic annotation and screen redraw. It does not measure global pointer movement.
- **Isolation.** A separate 720 × 320 native Windows window contains three push-style controls with positions rotated each block. Only that window is captured. The adapter treats it as focused and sends a window-local click message to the control at the predicted coordinates. It checks actual state changes. It does not click other apps or test focus stealing. UI Automation uses the real accessibility tree.
- **Mode order.** Each scenario runs five blocks, rotating which mode goes first by scenario and block. Sequential waits for final speech and a complete model reply. Concurrent streams a draft on stable partials. Hybrid also tries UI Automation first. Model responses and network conditions are live. No scored trial is retried.
- **Movement.** The harness moves controls immediately after the first complete click plan, before execution. This specifically probes stale-plan validation. A correct pre-move target and rejection are both required. No plan means no credit. Image change, identity and plan-age checks can overlap, so a rejection cannot identify the exact guard responsible.
- **Costs and errors.** The CSV counts started vision calls, including interrupted drafts and timeouts. These are not billed token counts. An HTTP error can leave the route column at its initial value. Use the provider and attempts columns for request accounting. A cancelled request may already have incurred a charge.

### Reproduce

From the repository root after [setup](README.md), audit the published rows offline with `.\.venv\Scripts\python.exe benchmarks\report.py`. The chart is generated with `.\.venv\Scripts\python.exe benchmarks\chart.py`. Neither command needs a key.

For a new collection, use a clean checkout with an empty ignored `runs/` directory. Record only the displayed commands. Deepgram receives the recordings and Gemini receives the test-window images and command text. Both services may charge for use.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.record
.\.venv\Scripts\python.exe -m benchmarks.traces
.\.venv\Scripts\python.exe -m benchmarks.run75
.\.venv\Scripts\python.exe benchmarks\report.py runs\paired-results.csv
```

The harness resumes an interrupted CSV in schedule order. Keep the same voice traces and settings when resuming. The private microphone recordings and provider transcripts are excluded from Git. The public CSV is sufficient to recompute the statistics, but another speaker and network will produce different results.

---

# Earlier development checks (outside the 75 trials)

## December 24 — live provider smoke tests

Both keys worked. The default microphone streamed real speech to Deepgram. Gemini received isolated test images. No OS input was dispatched. All coordinates below are relative to the tested image.

| Input | Image | Predicted point | Estimated ms | Outcome |
|---|---|---|---:|---|
| Live microphone | Fresh Tk window | 380,208 | 3821 | Inside 7, rejected |
| Live microphone | Frozen Edge page crop | 344,325 | 2694 | Inside 7, preview |
| Same utterance | Frozen Calculator keypad crop | 151,119 | 3321 | Inside 7, preview |
| Transcript replay | Fresh Edge region | 342,325 | 1502 | Inside 7, preview |
| Transcript replay | Fresh Calculator region | 151,118 | 3258 | Inside 7, rejected |

The paired frozen tests ran simultaneously with simulated focus. Model times were 1968 ms and 2595 ms respectively. Their speech-end estimates include about 726 ms before the model calls. The guard measures plan age, so total time can exceed three seconds even for an accepted preview. Fresh replay times exclude speech recognition. One earlier Edge replay timed out. Calculator attempts also stopped on focus mismatch and a changed image before a verified crop was available. No under-one-second outcome was observed. These are diagnostics, not a controlled comparison or measured dispatch latency.

## December 24 — hybrid preview comparison

These are real Windows previews from a finalized text command to the end of validation. The agent ran with live input disabled and observation active. The first call per application includes UI Automation initialization. No microphone delay or input dispatch is included.

| App | Target | Hybrid ms | Concurrent vision ms |
|---|---|---|---|
| Edge local page | 7 | 116, 47, 55 | HTTP 503, 1139, 2108 |
| Calculator | 7 | 200, 66, 68 | crop mismatch, timeout, 2463 |
| Notepad sample file | File, Edit, View | 231, 97, 96 | excluded for privacy |

For each numeric app the mode order was hybrid, concurrent, concurrent, hybrid, hybrid, concurrent. Both paths used the same foreground target. Gemini received only pixel-verified button regions. A crop mismatch blocked one upload. A new HTTP client was used per app with a 10-second timeout. All successful previews were inside their expected target rectangles. No hybrid request used Gemini.

Across Edge and Calculator the median of six successful hybrid previews was 67 ms versus 2108 ms for three successful concurrent vision previews, a 96.8% reduction in these sample medians. Completion was 6/6 versus 3/6. The unequal samples and small trial count limit generalization. Local routing bypasses the model, so this is not a same-model concurrency speedup. Including Notepad gives a 96 ms median for nine hybrid previews.

Two 20-second Calculator microphone windows produced no matching command. No voice-to-preview or voice-to-dispatch latency was measured.

## December 24 — live hybrid clicks with microphone

The speaker started each trial using a floating panel. The harness accepted only the prompted phrase or its numeric form. It used the real microphone, Deepgram streaming, the hybrid agent, foreground and target validation, and PyAutoGUI. Only accessibility matches were allowed to dispatch. Gemini fallback was disabled for this controlled exercise.

| Target | Estimated speech end to final transcript | Final transcript to click return | Total to click return | Result observed by |
|---|---:|---:|---:|---:|
| Calculator 7 | 973 ms | 52 ms | 1025 ms | 1359 ms |
| Edge local button 5 | 705 ms | 67 ms | 772 ms | 1106 ms |

Both actions were verified by reading the Calculator result and the local page title. One of two dispatched clicks was under one second. Median estimated speech-end to dispatch was 898.5 ms. Calculator had two unmatched speech events before the accepted command. Their duration is excluded. No wrong clicks or Gemini calls were observed.

The clock starts at the last word end reported by Deepgram relative to stream start. It excludes speaking time and is approximate. The first stage includes endpointing, transport and transcription. The second includes remaining validation and OS dispatch. Planning may overlap speech. Confirmation was polled after stream shutdown, so these observation times are upper bounds, not screen redraw measurements. This two-command smoke test does not establish a reliable sub-second rate.

To reproduce on English Windows, open a fresh Calculator showing zero and open benchmarks/voice.html as a standalone Edge app. In PowerShell find their decimal MainWindowHandle values via Get-Process. From the repository root set $env:PYTHONPATH='.' and run the virtual environment Python with benchmarks/live_voice.py followed by the Calculator and Edge handles in that order. This is a live input test. Press Start for each target, speak only at the green prompt and use F8 to exit. The harness uses application-specific verification only for these two fixtures. The agent uses no application-specific rules.

## Window activation smoke test
Finalized text commands through the hybrid executor, warm app inventory, one run per condition. Time includes foreground verification. These are not microphone measurements.

| App | New window | Minimized restore |
|---|---:|---:|
| Calculator | 704 ms | 368 ms |
| Paint | 618 ms | 319 ms |
| Character Map | 580 ms | 300 ms |

All six foreground handles matched when sampled again 400 ms later. Returning to the existing Calculator after the other apps took 1066 ms and preserved the window handle. Earlier Win32-only attempts failed, prompting the UI Automation fallback.

## Browser smoke checks
Text-driven hybrid execution in disposable browser profiles with external name resolution disabled. Both Chrome and Brave confirmed Home clicks through a changed local page title (133 ms and 134 ms). New tabs changed the title in both. Search field readback matched the requested query in Chrome (929 ms) and Brave (836 ms). Enter was intercepted. These numbers exclude voice, search submission and page load. A separate text-only request classified a browser paraphrase in 2374 ms. No live social media account was tested.

## FreeAI vision screening · separate from the 75 trials

[56 measurements](benchmarks/freeai.csv) · [Probe](benchmarks/freeai_probe.py) · [FreeAI API reference](https://www.freeai.com/docs)

The authenticated catalog listed three automatic routes, four named chat models and one tool-selection-only option. None advertised vision explicitly. All seven tested routes accepted JPEG image input. Every streamed response reported the same served model, deepseek-v4.1-flash-1214. Even named routes can fall back. These are seven route samples, not independent model comparisons.

| Requested route (named prefix cheaperinference/ omitted) | Correct | Median ms | Maximum ms |
|---|---:|---:|---:|
| auto/coding:free | 8/8 | 2282.5 | 5337 |
| auto/chat:free | 8/8 | 2109 | 2629 |
| auto/reasoning:free | 8/8 | 1865.5 | 4221 |
| nemotron-3.5-lightning-free | 8/8 | 2073.5 | 3294 |
| glyph-cluster | 8/8 | 2658 | 6757 |
| beam-contributor | 8/8 | 2253 | 4272 |
| flint-v1.1 | 8/8 | 2146 | 4269 |

Each route received the same eight 720 × 320 synthetic images and text prompts. These included three placements each for a numeric target and a color target, one corrected instruction and one absent target. The agent prompt and coordinate parser were reused. The click target was the full button rectangle. All 49 present targets were hit, and all seven missing targets produced an empty object. The fixed order and small synthetic task set limit inference about real apps.

Elapsed time covers the streamed HTTP request through the first complete JSON response and stream closure, excluding JPEG encoding, speech, validation and dispatch. All 56 responses returned HTTP 200. Median 2138 ms, nearest-rank P95 4272 ms, minimum 1163 ms, maximum 6757 ms. Nine of 49 hit responses already exceeded the three-second plan lifetime. The probe allowed 12 seconds. No microphone, screen capture or actual input was involved.

To reproduce with FREEAI_API_KEY in .env and unused output paths, run python -m benchmarks.freeai_probe followed by python -m benchmarks.freeai_probe --suite checks. This screening did not replace the Gemini agent or resume the paused benchmark.

## Explicit DeepSeek selection through FreeAI
The authenticated model catalog exposed no direct DeepSeek ID. Three synthetic image probes through FreeAI Chat Completions returned HTTP 400 with model_not_free. No inference ran, so the response times are excluded from accuracy and inference latency.

| Requested ID | Task | HTTP rejection time |
|---|---|---:|
| deepseek-v4.1-flash-1214 | Blue button | 257 ms |
| deepseek-v4-flash | Numeric label | 432 ms |
| deepseek-v4-pro | Corrected instruction | 270 ms |

FreeAI suggested auto/coding:free. This is an automatic route and does not guarantee the model reported in earlier requests.

## OpenRouter free vision screening · separate from the 75 trials

[40 measurements](benchmarks/openrouter.csv) · [Probe](benchmarks/openrouter_probe.py) · [Provider routing](https://openrouter.ai/docs/guides/routing/provider-selection)

Five explicit free image-to-text IDs each received the same eight synthetic tasks as FreeAI. Each request specified one provider through provider.only with allow_fallbacks false. No auto model was used. This removes automatic model selection but still includes OpenRouter transport and provider queuing. The timer runs from request start through parsing the first complete JSON object and stream closure, with a 12-second cutoff. Requests started at least 3.3 seconds apart, with no retries. The payload requested temperature zero, reasoning off and 256 maximum tokens. No microphone or screen capture was used.

| Exact requested ID | Provider pin | Correct / attempted | Other outcomes |
|---|---|---:|---|
| particle-ai/particle-1:free | particle-ai/fp8 | 2/8 | 6 HTTP 429 |
| nvidia/nemotron-3.5-super-vl:free | nvidia | 0/8 | 8 HTTP 503 |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free | nvidia | 0/8 | 8 timeouts after HTTP 200 |
| google/gemma-4-26b-a4b-it:free | google-ai-studio | 0/8 | 8 HTTP 429 |
| google/gemma-4-31b-it:free | google-ai-studio | 0/8 | 8 HTTP 429 |

Both usable replies identified Particle AI and the exact requested model. Both located the blue control correctly, in 587 and 1719 ms. The two-response median was 1153 ms. Only 1/40 requests returned a correct result within one second. No other task produced a usable reply. Accuracy on labels, corrections and missing targets remains unknown. Errors and timeouts measure availability, not wrong predictions. This run provides no evidence for switching the main benchmark to a free OpenRouter endpoint.

Run python -m benchmarks.openrouter_probe from the repository root with OPENROUTER_API_KEY in .env and an unused runs/openrouter-screen.csv path. The available free catalog and endpoint availability may change.

## Generic planner verification

The optional generic planner has no live timing or success-rate measurements yet. Offline suite after its addition: 43 tests passed in 3.304 seconds, using fake input for the new route. No new provider calls, microphone capture or desktop dispatch occurred. Earlier single-action results must not be used as planner performance claims.


## Panel simplification

After removing panel checkboxes, the offline suite passed 43 tests in 4.256 seconds. No live measurements or provider requests.

## Planner latency and local commands

Compared 96c1a8c with local routing enabled, five trials per command per version. The timer ran from final text submission to fake dispatch. Each mock planner call slept 100 ms and each simulated UI Automation lookup slept 10 ms. A 100 by 100 synthetic image and a stable control were used. Model call counts include the final completion check.

| Command | Median before | Median after | Mock calls before → after |
|---|---:|---:|---:|
| scroll down | 109.30 ms | 0.03 ms | 10 → 0 |
| click seven | 100.85 ms | 21.10 ms | 10 → 0 |

All trials dispatched. These results measure routing overhead under artificial delays. They exclude speech, real Windows input and provider latency. No multi-step speedup was measured.

## Provider availability check

A synthetic 1280 by 720 blue rectangle was submitted through next_action. The first request hit the eight-second planner deadline (8.48 s including setup). One diagnostic retry with a 25 s HTTP timeout returned a schema-valid click in 3.63 s including setup. Deepgram connected and closed in 1.53 s without audio. Initial sandbox DNS/connect failures excluded. These samples do not isolate network and provider delays.

## Speculative control list routing

Five synthetic trials per condition used a fake control lookup (10 ms per pass), fake model (300 ms), one fixed target and one model call. Median final-text-to-dispatch was 347.2 ms without a partial and 98.8 ms with the same transcript 400 ms early. No early input occurred. This compares scheduling within the new design. It does not measure real speech or establish a speedup over local shortcuts.

Live Gemini with four invented control names, no audio or real screen. First prompt omitted an optional flag twice (882 and 4672 ms), visual fallback matched at 379 ms. Second prompt matched the click, scroll and image routes in 535, 2334 and 740 ms but missed compound routing in 802 ms. Final prompt matched the click at 592 ms, visual escalation at 782 ms and compound escalation at 6127 ms. Scroll timed out at 8021 ms. These are individual provider decisions, excluding follow-up image inference, UI lookup and dispatch. No claim of sub-second end-to-end performance.

## Standalone app launches

A synthetic four-label Gemini request selected the expected ID in 1.72 s including setup. Deepgram connected and closed without audio in 1.45 s. Start menu inventory resolved Calculator, Notepad and Paint uniquely without launching them. The offline suite passed 53 tests in 5.905 s. No voice-to-launch measurement.

## Single-action pipeline

43 offline tests passed in 4.459 s. The comparison audit verified 75 historical pairs. Two live Gemini calls with synthetic labels and fake click dispatch selected the expected targets in 559 ms and 445 ms from final text. These checks used the click-only fixture setting and excluded real UI Automation, microphone, screen capture and desktop input. No end-to-end latency claim. New benchmark runs use runs/single-action-results.csv and runs/single-action-paced.csv.

## Recorded voice end-to-end check

See benchmarks/VOICE-E2E.md for the nine-trial recorded-voice diagnostic. Four correct clicks, five no-actions. Successful speech-end median 2492.5 ms. No API timeout in this repeat run. Focus and fixture isolation issues prevent treating this as a clean accuracy benchmark.

The user subsequently reported typing during the test. The interruption count is confounded by that interaction and cannot establish unattended reliability. Successful timings are retained; no clean reliability claim is made.

Hands-off rerun 1026683125 after replay fixes produced 8/9 verified clicks, zero wrong clicks and no model timeout. Successful median speech-end-to-action 1845 ms, range 1570–2743 ms. Median STT finalization 716.5 ms and post-final delay 1110.5 ms. One attempt had no usable foreground before any model request. All successes used vision. Keyboard and scrolling were not live-tested. See benchmarks/VOICE-E2E.md.

## Early inference and accessibility rerun

Run 1027057888 used the same recordings, a separate native fixture process and immediate speculative planning. 9/9 correct, 3/9 under one second, median 1101 ms (previously 1845 ms), range 945–1283 ms. The median target was missed by 101 ms. All first requests were early control-list requests. See [individual measurements](benchmarks/VOICE-E2E.md).

## Sub-second optimizations, OpenRouter comparison and local fast-path (Dec 25)

All runs below used the same recorded clips (`seven.wav`, `correction.wav`), live Deepgram, a separate native Windows fixture process and real global Win32 `SendInput` clicks constrained to disposable buttons. Pure-model runs (`local_fast=False`) and the generic exact-match local fast-path run (`1060050094`, `local_fast=True`) are listed separately. Zero wrong clicks occurred across all 42 trials.

| Run | STT | Planner | `local_fast` | Correct | < 1 s | Timeouts | Median | Range (ms) | STT med | Post-final med |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `1059356086` | Nova-3 (`250 ms`, 20 ms chunks) | Gemini | False | 8/9 | 0/9 | 1 | 1,376.5 ms | 1,145–3,422 | 709 ms | 656.5 ms |
| `1059493411` | Nova-3 (`250 ms`, 20 ms chunks) | OpenRouter (default) | False | 9/9 | 1/9 | 0 | 1,134 ms | 985–1,707 | 710 ms | 433 ms |
| `1059571065` | Flux v2 (`eot=0.5`) | OpenRouter (default) | False | 3/3 | 0/3 | 0 | 1,128 ms | 1,112–1,139 | 1,083 ms | **54 ms** |
| `1059605401` | Nova-3 (`150 ms`, 20 ms chunks) | OpenRouter (default) | False | 3/3 | 1/3 | 0 | 1,715 ms | 987–2,234 | **610 ms** | 1,105 ms |
| `1059668849` | Nova-3 (`250 ms`, 20 ms chunks) | OpenRouter (`sort=latency`) | False | 9/9 | 3/9 | 0 | 1,299 ms | **750**–1,858 | 705 ms | 557 ms |
| **`1060050094`** | **Nova-3 (`250 ms`, 20 ms chunks)** | **OpenRouter (`sort=latency`)** | **True** | **9/9** | **6/9** | **0** | **784 ms** | **721–2,087** | **715 ms** | **42 ms** |

**What explains the remaining `784 ms`?** On the six local clicks (`721–822 ms`), Deepgram `speech_final` accounted for **694–780 ms (~94% of total latency)**, while Reflex's own UIA recheck, pixel-patch check and Win32 `SendInput` took only **27–47 ms (~6%)**. Spoken corrections (`1,287–2,087 ms`) intentionally skipped the local fast-path and used OpenRouter (1 call each, 3 LLM calls total across 9 trials vs. 12 previously).

**OpenRouter `qwen/qwen3.8-27b` 12-task synthetic probe (no mic or desktop input):** Improved from 10/12 to **11/12** after clarifying scroll sign and compound-task blocking in `PROMPT` (`label_click` 510 ms, `correction` 1,068 ms, `escalate_visual` 190 ms, `vision_blue` 291 ms dead center at `761, 500`, `vision_missing` 709 ms, `type_text` 401 ms, `press_key` 772 ms, `hotkey` 922 ms, `scroll_down` 212 ms `-4`, `open_app` 233 ms, `unsafe_block` 756 ms). One miss: `compound_block` returned `click id:0` instead of `blocked` with reasoning disabled.

**Limits:** Deepgram Flux v2 rejected `eot_threshold=0.3` (HTTP 400; requires `>= 0.5`). Gemini hit 8 s timeouts in both the isolated A/B probe (`responseJsonSchema` on and off) and run `1059356086`. See per-trial breakdowns in [benchmarks/VOICE-E2E.md](benchmarks/VOICE-E2E.md).
