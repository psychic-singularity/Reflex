# Benchmark protocol

No live results yet. Offline tests verify behavior only.

Use the same primary display resolution, app state, microphone recording, model and prompt. Alternate sequential and concurrent order and reset the screen before each run. Record cold starts separately. Run five repetitions each of a calculator button, browser search field, editor text area, corrected click and moved target. Test local commands separately. Observe idle Gemini calls over 60 seconds.

Record speech end, first dispatch, expected and actual target, correctness, rejection, request count and failures. For replay use the annotated last voiced sample relative to playback start. The CLI estimated_ms uses Deepgram word offsets and includes dispatch overhead. Preview and one-shot timings are diagnostics only.

Report median and P95 for correct dispatches, correct under one second divided by all actionable trials, wrong clicks, timeouts and safe refusals separately. Show raw trial counts. Never score a rejection as a zero-latency click. Evaluate moved-target rejection separately. Keep audio and sensitive captures private.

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

## Hybrid comparison pending
Repeat paired trials with --mode sequential, --mode concurrent and --mode hybrid. Separate uia matches from vision fallbacks and local keyboard commands. Record route, plan_ms, estimated_ms, rejection status and change in cumulative calls. Earlier smoke results predate hybrid mode. No new latency measurements are available.

## December 24 — hybrid preview comparison

These are real Windows previews from a finalized text command to the end of validation. The agent ran with live input disabled and observation active. The first call per application includes UI Automation initialization. No microphone delay or input dispatch is included.

| App | Target | Hybrid ms | Concurrent vision ms |
|---|---|---|---|
| Edge local page | 7 | 116, 47, 55 | HTTP 503, 1139, 2108 |
| Calculator | 7 | 200, 66, 68 | crop mismatch, timeout, 2463 |
| Notepad sample file | File, Edit, View | 231, 97, 96 | excluded for privacy |

For each numeric app the mode order was hybrid, concurrent, concurrent, hybrid, hybrid, concurrent. Both paths used the same foreground target. Gemini received only pixel-verified button regions. A crop mismatch blocked one upload. A new HTTP client was used per app with a 10-second timeout. All successful previews were inside their expected target rectangles. No hybrid request used Gemini.

Across Edge and Calculator the median of six successful hybrid previews was 67 ms versus 2108 ms for three successful concurrent vision previews, a 96.8% reduction in these sample medians. Completion was 6/6 versus 3/6. The unequal samples and small trial count limit generalization. Local routing bypasses the model, so this is not a same-model concurrency speedup. Including Notepad gives a 96 ms median for nine hybrid previews.

Two 20-second Calculator microphone windows produced no matching command. No voice-to-preview or voice-to-dispatch latency was measured. The full sequential comparison remains outstanding.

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
