# Progress

## December 24 — Desktop prototype
- Initialized Git in Desktop/scogoAI_assignment. Created an isolated Python 3.12 environment. Git ignores local credentials and raw runs.
- Implemented sequential and concurrent modes, interim speech planning, screenshot grounding, local commands, focus checks and preview.
- Dependency check, CLI help and eight offline tests passed. Tests use fake input and a mocked model stream.
- Next verify live providers in preview, then try disposable content in three applications. Check DPI scaling, correction timing, target accuracy and capture rate before collecting benchmarks.
- Remaining deliverables include real benchmark data, walkthrough video, challenges DOCX, resume PDF and GitHub publication.

## December 24 — live preview
Deepgram recognized "click seven" and Gemini correctly grounded the request in a test window, browser and calculator crops. See BENCHMARKS.md for live versus replay distinctions. No real clicks. Notepad restored previous content and was excluded. Temporary broad screenshots removed. Next isolate time to first model response, compare warm requests and evaluate local accessibility grounding without changing the model baseline.

## December 24 — hybrid implementation, untested
Added Windows UI Automation via comtypes, foreground name matching, duplicate rejection and pre-dispatch revalidation. Hybrid is the default. Kept the sequential and concurrent modes for comparison. Final transcripts now release the speculative delay early. Added route and plan_ms to JSON output. Installed comtypes in the Desktop environment.

Testing deferred at user request. Previous results apply only to the earlier implementation. Next check preview routing, ambiguity, changed controls, timeouts, cancellation and vision fallback before enabling input.

## December 24 — hybrid preview results
Eight offline tests passed. All nine text-driven hybrid previews landed on the expected controls in Edge, Calculator and Notepad. No real input was sent. See BENCHMARKS.md for the timings and failed vision trials. Live speech timing remains unverified after two silent or unmatched listening windows. Next coordinate the microphone test with the speaker and measure end-to-end latency.

## Version control
Started local Git history on main with separate implementation and documentation checkpoints. Keep future milestones in focused commits.

## December 24 — confirmed live execution
Two user-spoken commands dispatched real clicks and produced the expected results. Calculator took 1025 ms and Edge 772 ms from estimated speech end. The final transcript accounted for most of both delays. See BENCHMARKS.md for exclusions and timing limits. The next measurement priority is repeated paired trials with the same audio.
Interactive testing — Added a paused Windows controller with explicit live input and Gemini switches, latency feedback and restartable listening. Eight offline tests passed. Verified the panel window opened. Interactive commands remain for user testing.

## App commands
Verified opening Windows Calculator, entering eight plus seven, reading 15 through UI Automation and closing the test window. These checks supplied text to the agent without the speech layer. All 12 offline tests passed. Restarted the panel paused with transcript feedback.

## Cross-app validation
14 offline tests passed. Text commands launched and closed Paint, Character Map and Calculator. Paint and Calculator required returning focus before closing. A disposable Notepad document accepted previews for “close note pad” and “click edit” and rejected “close paint”. Edge and Chrome resolved through the local Start menu. This run did not use microphone input.
Foreground activation verified with fresh and minimized Calculator, Paint and Character Map windows. Existing Calculator was reused. All 17 offline tests passed.
Added compound browser commands, optional constrained language classification and page-scoped targeting. Verified tabs and Home clicks in isolated Chrome and Brave profiles. Typed the expected query in both and intercepted Enter. A separate text-only Gemini paraphrase check succeeded. All 24 offline tests passed.

## December 25 — frozen agent evaluation
Agent frozen at 9e2e7d2. The separate benchmark adds a local microphone recorder, timed Deepgram event capture, a native control fixture, and a rotating 75-trial schedule. The fixture and 24 existing unit tests passed preflight. Three approved command clips were streamed five times each and all 15 traces were collected before scoring. Trial CSV is append-only during the run. Audio, speech events and raw console logs remain ignored.
Completed and audited 75 trials with the agent frozen. All 25 paired groups have matching speech times. Hybrid produced 10 correct sub-second clicks out of 20 required. Sequential had the most correct clicks at 17. Measured results and the earlier smoke tests are separated in BENCHMARKS.md.
FreeAI screening complete. Seven routes, 56 image requests, one reported backend. All 27 offline tests passed. The original benchmark and paused rerun are unchanged.
Checked three direct DeepSeek IDs through FreeAI. All were rejected before inference. No provider change or benchmark restart.
Pinned OpenRouter screening complete. Five free vision IDs, 40 attempts, two usable results. All 30 offline tests passed. No agent change or 75-trial rerun.
Paced rerun started after verifying the replacement Gemini key on an isolated image. All 75 scheduled rows matched the original model, order and speech offsets. Added an offline paired audit and a separate chart output. The original CSV and SVG remain unchanged.
Completed all 75 paced trials and verified all 75 pairs. Correct clicks rose from 44 to 50 of 60, rate-limited trials fell from 12 to zero, and timeouts rose from 8 to 10. Original files unchanged. See BENCHMARKS-PACED.md.

## Submission documentation

Updated the setup guide, mode comparison, runtime diagram and benchmark summary. Corrected the documented UI Automation wait to 450 ms per lookup. Prepared the two-minute recording script and one-page challenges document, rendered and inspected in Microsoft Word. All 34 offline tests passed, all 75 pairs matched and relative file links resolved. No live agent session or new provider calls. The video, repository publication and separate resume remain delivery items.

## Dialog wording

Removed the web-search and new-tab hint from the voice controller. The stop instruction remains visible. Browser commands remain available.

## Unsupported-command diagnosis
Read-only code review found that unmatched phrases return skip before screenshot grounding; the optional language interpreter only accepts browser searches and tabs. There is no general multi-step task planner. Unsupported phrase is distinct from missing or ambiguous targets. No runtime code changed. Offline tests and live checks were not run for this review.

## Generic planner implementation

Added planner.py and wired an optional Multi-step tasks panel setting and CLI --planner flag. All requests on this route use screenshot-grounded next actions rather than application handlers. Added restricted hotkey dispatch to the shared desktop adapter. Preview stops at the first action; live tasks reobserve between steps and stop on changed focus. No new dependencies.

Offline: python -m unittest discover -s tests passed 43 tests (3.304 seconds), including nine planner regressions with fake desktop/model input. Live: no microphone, desktop execution or provider requests performed. Semantic progress and completion depend on Gemini; foreground transitions require a fresh instruction. Existing benchmark results do not measure this route.


## Panel simplification

Removed all panel checkboxes at user request. Generic planning is always enabled in the panel. Preview and Start live buttons choose input behavior explicitly; Pause/F8/stop end listening. Removed unused app preloading and browser classification from the panel. Offline: 43 tests passed in 4.256 seconds; panel compiled. Live: not run; app was not launched or restarted.

## Planner timeout diagnosis
Reviewed current code after reported ReadTimeout and slow execution. Panel and CLI HTTP clients use a six-second read timeout, while the planner has an eight-second outer decision deadline. Every action and completion check makes a non-streaming screenshot request; the planner bypasses local/UIA fast paths and adds 250 ms after actions. No recent planner trace was available to attribute the reported incident to network versus provider latency. No code change, provider call or live check; tests not rerun for this read-only diagnosis.

## Planner latency and local commands

Restored direct commands and Windows accessibility lookup in planner sessions. Complex goals and unresolved clicks retain the generic feedback loop. Matched the HTTP timeout to the eight-second decision cap and enabled minimal thinking for the default model. Planner status now shows elapsed task milliseconds. All 47 offline tests passed. See BENCHMARKS.md for the simulated comparison. No live input, microphone or provider calls.

## Provider availability check

Checked provider connectivity with the configured credentials. Deepgram accepted a streaming connection without audio. Gemini exceeded the planner deadline once and succeeded on retry. No runtime changes, microphone, screen capture or desktop input.

## Architecture comparison
Compared the panel at 84f473b with benchmark agent 9e2e7d2. Planner sessions wait for final speech, route direct commands and UIA matches locally, and use a separate screenshot loop for unresolved goals. The paced hybrid median covers successful clicks on the frozen agent only. Documentation review only. No runtime changes or live checks.

## Speculative control list routing

Replaced planner phrase checks with speculative Gemini routing over a bounded UI Automation map. Preserved the CLI baseline. Masked the panel in screenshots and removed its unused executor task. Followed the installed RTK.md guidance. All 50 offline tests passed. Synthetic text-only Gemini probes and a simulated overlap comparison are recorded in BENCHMARKS.md. No live microphone, Windows UI or input checks.

## Standalone app launches

Restored direct installed-app launch for finalized requests through the shared Start menu resolver. The panel preloads the inventory and accepts explicit launches while focused. 53 offline tests passed. Provider and inventory checks are in BENCHMARKS.md. No live microphone, window input or app launch.

## Single-action pipeline

Consolidated the panel and CLI into a single cancellable action. Removed repeated screenshot planning, the separate browser handler, arithmetic scripts and old click parser. Kept the Windows launcher, speculative control map, visual fallback and preview. Updated the benchmark adapters and separated new run files. 43 current tests passed, including replacement tests for the removed paths. The historical 75 pairs still audit successfully.

## Recorded voice end-to-end check

At user request ran existing recordings through live Deepgram and Gemini with real global clicks on native disposable controls. Nine repeated trials produced four correct actions and five withheld actions. No wrong click verified. Median successful latency 2492.5 ms, STT finalization 710.5 ms and post-final delay 1772 ms. A three-trial diagnostic also succeeded. See benchmarks/VOICE-E2E.md for all exclusions. New live harness supports explicit Start or --recorded; it never auto-records audio in recorded mode. No production code changed.

The user subsequently reported typing during the test. The interruption count is confounded by that interaction and cannot establish unattended reliability. Successful timings are retained; no clean reliability claim is made.

Hands-off rerun 1026683125 after replay fixes produced 8/9 verified clicks, zero wrong clicks and no model timeout. Successful median speech-end-to-action 1845 ms, range 1570–2743 ms. Median STT finalization 716.5 ms and post-final delay 1110.5 ms. One attempt had no usable foreground before any model request. All successes used vision. Keyboard and scrolling were not live-tested. See benchmarks/VOICE-E2E.md.

## Early inference and accessibility rerun

Moved the recorded test to the existing separate Windows fixture process. Dropped the 150 ms draft delay and enabled early screenshot requests in hybrid mode. 43 offline tests passed. Nine live recorded trials all clicked correctly, three below one second. Median 1101 ms. See benchmarks/VOICE-E2E.md.

## Interim scheduling

Started context collection on the first interim and bounded planning to two speculative drafts per instruction. All 46 offline tests passed. No live runs.

## Local latency

Prepared Windows control filters on startup, reduced screenshot copying and skipped a redundant poll after successful app focus. Offline tests passed. No live speed measurement for this change.

## Optional Cerebras planner

Set PLANNER_PROVIDER=cerebras, CEREBRAS_API_KEY in .env and CEREBRAS_MODEL=qwen-3.8-27b. The selected provider handles both labels and screenshots through the existing HTTP client, prompt and action validator. Reasoning is disabled and responses are limited to 256 tokens. Gemini remains the default. No live provider test was run.

## OpenRouter support

Added OpenRouter Qwen selection through the existing planner and shared chat adapter. Offline transport tests cover labels, screenshots and incomplete replies. No live requests or latency claims.

## Sub-second latency optimizations (reference: Aji-25/scogoai_challenge)

Applied the key non-model-change wins observed in the reference repository while keeping the generic single-action pipeline and safety guards:
- Fixed a draft-cancellation bug in `agent.py` where trailing punctuation or casing differences between interim and final transcripts cancelled in-flight speculative drafts; literal re-planning now applies only to `type` actions.
- Passed `discarded_draft` context on spoken corrections so the planner resolves revisions to the last intended action.
- Added Gemini `responseJsonSchema`, `mediaResolution: "MEDIA_RESOLUTION_LOW"` on screenshots, a shorter prompt, HTTP keep-alive (`keepalive_expiry=120`, timeout 8 s) and non-blocking `warm_planner()` TLS preconnect.
- Reduced Nova-3 audio chunking from 50 ms to 20 ms (`blocksize=320`), exposed `DEEPGRAM_HOST` and `DEEPGRAM_ENDPOINTING`, and added optional Deepgram Flux v2 (`flux-general-en`) turn-taking with confidence-gated speculation.
- Reused a thread-local `mss` capture handle and replaced hot-path `pyautogui` dispatch with direct Win32 `SendInput` (`ctypes`) while keeping F8 and foreground checks before every action.
- Offline: `python -m unittest discover -s tests` passed 55 tests (6 new regressions) in 9.976 s; compile checks passed. Live: no microphone, desktop execution or provider requests were run (awaiting user consent).

## Recorded-voice live runs and OpenRouter latency sort

User approved live recorded-voice fixture runs (`benchmarks/voice_e2e.py --recorded`, disposable native buttons, 0 wrong clicks across all 33 trials):
- `1059356086` (Nova-3 250 ms, 20 ms chunks, Gemini): 8/9 correct, 0 wrong, 1 timeout (7,986 ms), 0/9 < 1 s, median 1,376.5 ms (1,145–3,422), STT median 709 ms, post-final median 656.5 ms.
- Isolated text-only A/B probe showed Gemini variance/timeouts with both `responseJsonSchema` (707–887 ms + 1 timeout) and plain JSON (683–1,874 ms + 1 timeout), while warm OpenRouter `qwen/qwen3.8-27b` returned 308/322 ms.
- `1059493411` (Nova-3 250 ms, OpenRouter default): 9/9 correct, 0 wrong, 0 timeouts, 1/9 < 1 s (985 ms correction), median 1,134 ms (985–1,707), STT median 710 ms, post-final median 433 ms.
- `1059571065` (Flux v2 `eot=0.5`, OpenRouter default, 3 trials): 3/3 correct, 0 wrong, 0 timeouts, median 1,128 ms (1,112–1,139), STT median 1,083 ms (286 ms on correction), post-final median 54 ms.
- `1059605401` (Nova-3 150 ms, OpenRouter default, 3 trials): 3/3 correct, 0 wrong, 0 timeouts, 1/3 < 1 s (987 ms), median 1,715 ms (987–2,234), STT median 610 ms.
- Added `provider: {"sort": "latency"}` to OpenRouter requests in `planner.py` after a probe improved warm responses from 208–765 ms to 205–271 ms.
- `1059668849` (Nova-3 250 ms, OpenRouter `sort=latency`): 9/9 correct, 0 wrong, 0 timeouts, 3/9 < 1 s (750, 750, 998 ms correction), median 1,299 ms (750–1,858), STT median 705 ms, post-final median 557 ms.
- Offline after `planner.py` edit: `python -m unittest discover -s tests` passed 55/55 tests in 9.862 s.
- Attempted `DEEPGRAM_EOT=0.3` with Flux v2: rejected HTTP 400 (Deepgram Flux requires `eot_threshold >= 0.5`).

## Generic local fast-path and sub-second recorded-voice median

- OpenRouter `qwen/qwen3.8-27b` 12-task synthetic probe initially scored 10/12 (`scroll_down` returned `+4` instead of `-4`; `compound_block` returned `click` instead of `blocked`). Clarified both rules in `planner.py` `PROMPT`. Re-run scored **11/12** (`scroll_down` fixed at 212 ms, `escalate_visual` 190 ms, `vision_blue` 291 ms dead center, `open_app` 233 ms, `type_text` 401 ms; `compound_block` remained a non-reasoning model limitation).
- Added a generic exact-match `local_match()` fast-path in `agent.py` (enabled via `local_fast=True` in `main.py`, `panel.py`, and `benchmarks/voice_e2e.py`; default `False` keeps pure-model tests/baselines isolated). Zero app names, hardcoded labels, window titles or fixed coordinates. Guards reject compounds, negations, corrections and duplicates; spoken digits zero–nine normalize generically; every click still waits for final speech and runs full UIA + 64×48 pixel + ownership revalidation.
- Offline: `python -m unittest discover -s tests` passed **58/58 tests** in 9.921 s (3 new fast-path test groups) and `py_compile` passed.
- Live recorded-voice run `1060050094` (Nova-3 250 ms, OpenRouter `sort=latency`, `local_fast=True`, disposable native buttons): **9/9 correct, 0 wrong clicks, 0 timeouts, 6/9 under 1 s, median 784 ms** (range 721–2,087 ms; all 6 label/motion clicks dispatched locally in **721–822 ms** with 27–47 ms post-final and 0 LLM calls; all 3 spoken corrections fell through cleanly to OpenRouter with 1 LLM call each in 1,287, 1,405 and 2,087 ms). Total LLM calls: **3** across 9 trials.

## Submission documentation refresh

Updated `README.md`, `BENCHMARKS.md`, `benchmarks/VOICE-E2E.md`, and `docs/CHALLENGES.docx` with run `1060050094` (**784 ms** median, 9/9 correct, 0 wrong, 0 timeouts, 3 LLM calls), all five pure-model comparison runs, the 11/12 OpenRouter synthetic probe, and the latency breakdown (~94% Deepgram `speech_final`, ~6% Reflex validation + Win32 `SendInput`). Kept historical 150-trial frozen benchmarks separated.

## Trim benchmarks to Sequential vs. latest run

Simplified `BENCHMARKS.md`, `benchmarks/VOICE-E2E.md`, and `README.md` to compare only the paced Sequential baseline (`1,646 ms` median, 0/20 < 1 s, 16/20 correct, 4 timeouts, 25 LLM calls) against the latest Reflex run `1060050094` (`784 ms` median, 6/9 < 1 s, 9/9 correct, 0 timeouts, 3 LLM calls), with a clear method note. Raw CSV files remain intact for auditability.
