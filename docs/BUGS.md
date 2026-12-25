# Debugging log

## Setup — package host lookup failed
The initial restricted installation could not resolve the package host. Installed through approved network access in the Desktop virtual environment. pip check passed.

## One-shot CLI completion race
Code review found that clearing the pending event precedes the fresh screenshot check. A fixed wait could end the CLI before slow validation finished. Replaced the delay with a completion event set after validation and dispatch. The moved-target and preview tests await this event.

## Open risks
- Similar-looking controls can survive the patch comparison. Test with a moving window and a partially covered button.
- Endpointing can split a late correction into a separate instruction. Replay corrections at several pause lengths.
- Screen capture rate and model accuracy are unverified on the live desktop. Measure before tuning.

## Live preview findings
- Windows Calculator returned a black window image through ImageGrab window capture. Verified a bounded foreground keypad crop instead. The diagnostic runner refused upload on focus or pixel mismatch. Generic window capture remains unresolved.
- Slow model responses triggered the three-second plan expiry twice. One Edge request timed out. Preserve the guard. Separate end-of-speech delay and inference time before optimizing.
- The standard agent captures the full primary display. These tests used isolated images and never sent existing Notepad content to Gemini.

## Planning delay found during code review
A final transcript identical to an interim draft could wait for the remaining 150 ms debounce. The planner now waits for the finalization event or the timeout, whichever comes first. Regression testing is pending user authorization. The slow remote model remains a separate issue.

## Hybrid preview observations
- The Edge accessibility tree initially had no matching digit while in the background. Foreground activation exposed the controls. Verify focus before measuring.
- One vision comparison returned HTTP 503 and one timed out. One crop failed the privacy check and was withheld. Keep failures in the denominator.
- No matching transcript arrived during two live microphone windows. This does not isolate a microphone or provider fault. Check speech availability with the user present before drawing conclusions.

## Live timing caveat
The live harness reads the resulting UI after closing the audio stream. That adds teardown delay to the observation timestamp. Record it as an upper bound only. Click dispatch is timestamped immediately after PyAutoGUI returns. Two unmatched speech events preceded the Calculator command and sent no input.

## Application instructions skipped
The original parser accepted click, keyboard and scroll commands but rejected launches, closing and arithmetic before targeting. The old panel only showed Skipped LOCAL. Added restricted command parsing, installed application resolution, focus checks, local transcript display and distinct failure reasons. Added four regression tests. Earlier focus failures blocked input as intended.

## Document titles and spoken names
Exact window titles excluded document windows such as Untitled - Paint. Check the foreground process app identity first and use the complete title or its final app-name segment only when identity is unavailable. Reject ambiguous aliases and mismatched foreground apps. Added regression cases for title boundaries, spacing and duplicate name endings. Title fallback cannot prove identity.

## UI Automation timing discrepancy in documentation

The architecture previously listed both 250 ms and 450 ms. The frozen accessibility lookup uses a 450 ms wait per call. Corrected the architecture against accessibility.py and checked the separate plan-age and vision deadlines in agent.py. No runtime or measurement changed.

## App flashed in the taskbar
Shell launch returned before the requested window became active. Plain SetForegroundWindow also failed during reproduction. Added window lookup, restore, UI Automation SetFocus fallback and bounded foreground verification. Regression tests cover reuse, refusal and cancellation. Windows may still deny activation.
New tab previously went through app lookup, and page qualifiers could become part of the accessible name. Parse browser intents first and search inside the web document for scoped clicks. The reported ReadTimeout could not be attributed to a specific request. Timeout tests confirm that no action is dispatched. The initial test mock suppressed all typing until narrowed to Enter.

## Benchmark preflight
The first Win32 fixture exposed two harness issues. Bitmap handles needed pointer-width ctypes conversion. Accessibility queries also timed out when the fixture thread did not service COM and window messages quickly enough. Moved controls to a separate process and used message-aware waiting. Smoke checks confirmed a real checkbox state change, an accessible labelled control, a visual-only color target, and rejection after relocation.

A first take of the labelled command was transcribed as “lake seven” in both preflight checks. The speaker supplied a replacement before scoring. The evaluation therefore measures known, recognized commands and cannot estimate recognition accuracy. The initial nonstandard tasks were also excluded and never dispatched.
Scoring recorded 12 HTTP 429 trials, eight timeouts and one late rejected action. No retries were substituted. Provider failure can leave the route field at its initial value. Use provider and attempts to identify failed calls. Agent unchanged during the feature freeze.
Provider selection caveat: the four named FreeAI model IDs and all automatic routes returned the same served model during image screening. Record the returned model separately. The probe tests backend reporting, missing targets and coordinate scoring.
FreeAI returned HTTP 400 model_not_free when explicitly requesting the previously served model ID. Treat served IDs and selectable catalog IDs as separate fields.
OpenRouter screening observed 22 HTTP 429s, eight 503s and eight streams that timed out after HTTP 200. The probe scores only complete JSON answers and preserves failures. Tests cover pinning, free endpoint discovery and rate-limit handling.
An earlier start of the paced run failed authentication. The seven diagnostic rows were archived outside both scored runs. The replacement key passed a vision preflight before a fresh 75-row run. Offline checks now flag changed ordering, missed cooldowns or insufficient backoff.
The paced run still had ten five-second timeouts and two rejected late plans. Four of the timeouts involved hybrid color-only targets. Zero HTTP 429s in this run does not establish a general fix for throttling.

## General tasks rejected as unsupported

Cause: the local grammar returned skip before vision for unfamiliar instructions, while the optional language classifier only accepted browser searches and tabs. There was no feedback loop for multi-step goals.

Fix: optional generic screenshot planner with one validated action per observation, fresh-screen guards, bounded execution, cancellation and a first-step-only preview. CLI and panel share this route; it bypasses application-specific handlers. Regression coverage in tests/test_planner.py checks feedback, preview, stop, correction, finalization, changed focus/targets, invalid responses, schema restrictions and step limits. Live execution remains unverified.


## Panel simplification

Panel exposed implementation toggles as checkboxes and could leave generic planning disabled. Removed the checkbox settings and enabled the planner for every panel session. Explicit Preview and Start live buttons preserve input opt-in. Existing 43 offline tests pass; no new tests for the reversible UI change.

## Planner latency and local commands

The panel sent simple instructions through the entire cloud feedback loop. A six-second HTTP read timeout could also interrupt the eight-second planner budget. Reused direct parsing and revalidated UI Automation clicks, preserving the planner for compound goals and missing labels. Set the planner HTTP timeout to eight seconds. The original provider delay is unknown. Tests cover call counts, changed and ambiguous controls, preview and compound fallback.

## Provider availability check

Reproduced an eight-second Gemini planner timeout with synthetic input. A retry succeeded in 3.63 s. A missed deadline stops the task. Cause of the intermittent delay remains unresolved. No runtime change or new regression test.

## Speculative control list routing

The former fast path depended on literal phrasing and could consume compound requests as typing. The panel now uses a Gemini decision over Windows control labels. Early tests showed an optional single-action flag was unreliable and the next-step prompt sometimes truncated a sequence. Separate whole-request classification from screenshot step planning. Tests cover early confirmation, correction, duplicate and moved controls, malformed IDs, missing maps, visual fallback and compound feedback. A live scroll request still timed out. No root cause for the network variability was established.

## Standalone app launches

The panel rejected commands while focused and the planner had no launch action. Navigating Start could invalidate foreground checks. Explicit app requests now resolve locally, and the model may propose a spoken app name for a standalone launch from another focused window. Tests verify final speech, preview, panel focus and rejection of invented names. Separately, a simulated one-pixel screen change rejected a scroll. The strict non-click guard remains in place.

## Single-action pipeline

Whole-screen byte equality rejected keyboard and scroll actions on harmless changes such as a blinking caret. Validate keyboard control identity or the underlying scroll window and pointer instead. Regression tests cover unrelated pixels, missing and changed focus, pointer jitter, changed scroll destination, moved controls, correction, timeout recovery and single dispatch. UI Automation can still fail to expose focus. In that case keyboard input is withheld.

## Recorded voice end-to-end check

End-to-end replay reproduced non-execution. The nine-trial repeat recorded two target rejections, one focus rejection, one blocked action and one harness RuntimeError. The last occurred because input was rejected outside the fixture. Follow-up hardening makes the fixture adapter report no usable foreground when another app is focused. That hardening has compiled but was not live-rerun. These results do not establish an API outage, and remaining agent interruptions are unresolved.

The user subsequently reported typing during the test. The interruption count is confounded by that interaction and cannot establish unattended reliability. Successful timings are retained; no clean reliability claim is made.

Hands-off rerun 1026683125 after replay fixes produced 8/9 verified clicks, zero wrong clicks and no model timeout. Successful median speech-end-to-action 1845 ms, range 1570–2743 ms. Median STT finalization 716.5 ms and post-final delay 1110.5 ms. One attempt had no usable foreground before any model request. All successes used vision. Keyboard and scrolling were not live-tested. See benchmarks/VOICE-E2E.md.

## Early inference and accessibility rerun

A shared Tk and native fixture message loop delayed accessibility lookups to 1262–1624 ms and forced vision fallback. Reuse the independent native fixture process. The production worker now avoids queuing another map scan behind an unfinished scan. A missing map or image request starts speculative vision immediately. Offline tests verify early image requests, final gating and correction cancellation. Live lookups returned all three controls on every scan.

## Interim scheduling

The replacement counter did not gate inference and the input snapshot persisted across commands. Count actual speculative drafts and scope context to one instruction. Offline regressions cover repeated revisions, fresh focus across turns and clicks with a pending keyboard lookup.

## Local latency

App activation slept for a retry interval even after Windows granted focus. It now begins the stability check immediately on success. The offline restore and denied focus tests cover both paths.

## Optional Cerebras planner

Set PLANNER_PROVIDER=cerebras, CEREBRAS_API_KEY in .env and CEREBRAS_MODEL=qwen-3.8-27b. The selected provider handles both labels and screenshots through the existing HTTP client, prompt and action validator. Reasoning is disabled and responses are limited to 256 tokens. Gemini remains the default. No live provider test was run.

## OpenRouter support

OpenRouter previously could not be selected. Added its endpoint, key, model and reasoning options. Offline checks cover configuration, payloads and rejecting truncated responses.

## Speculative draft cancelled on punctuation or casing

Cause: `agent.py` compared raw strings (`self.text != text`) and always incremented `version` when `final` arrived, cancelling in-flight drafts whenever Deepgram added trailing punctuation or capitalization.

Fix: compare normalized text while waiting on a draft so matching finals reuse the in-flight plan, and re-plan only when a `type` action's literal text differs beyond trailing punctuation. Also track `discarded_draft` across revisions within the same utterance. Regression tests in `tests/test_planner.py` cover click draft reuse, literal typing re-plan and discarded-draft recording.

## OpenRouter scroll sign and compound-block probe

Cause: the shortened `PROMPT` caused OpenRouter `qwen/qwen3.8-27b` (reasoning disabled) to return `{"action":"scroll","amount":4}` for `"scroll down"` and `{"action":"click","id":0}` for `"click seven then type hello"`.

Fix: restored explicit examples in `planner.py` (`positive=up (e.g. 4), negative=down (e.g. -4)` and explicit compound blocking). Re-probing moved the synthetic 12-task suite from 10/12 to 11/12 (`scroll_down` fixed at 212 ms); `compound_block` still returned the first click on `qwen/qwen3.8-27b` with reasoning disabled and remains a documented open limit. The generic `local_match()` fast-path rejects compound/correction/negation words and never executes them locally.
