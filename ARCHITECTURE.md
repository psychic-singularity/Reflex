# Reflex architecture

Reflex separates **when to plan** from **how to find a control**. A slow network request can run while the microphone and screen capture keep updating. A newer instruction can replace the pending plan. Only the current, finalized instruction can reach dispatch.

| Decision | Sequential | Concurrent | Hybrid |
|---|---|---|---|
| Start planning | Final speech | Stable partial or final | Stable partial or final |
| Capture for clicks | On demand | Latest frame | Latest frame |
| Find a visual target | Gemini, full reply | Gemini, streamed reply | Windows UI Automation first, streamed Gemini if needed |
| Dispatch | Final and validated | Final and validated | Final and validated |

For example, a unique accessible “7” lets Hybrid plan “Click seven” locally. If the request instead describes a colour with no matching label, the agent can send the screenshot to Gemini. Starting both requests together would spend a vision request even on an immediate Windows match. Cancelling that request cannot guarantee a saving. The trade-off is that an unresolved lookup can delay vision.

[Command walkthrough](docs/FLOW.md) · [Paced comparison](BENCHMARKS-PACED.md)

## Scheduling and backpressure

main.py provides Windows focus, screen capture and OS input. The agent receives these as a desktop object so offline tests can substitute an in-memory screen.

- Observation takes a screenshot in a worker thread at a target interval of 33 ms. One reference holds the latest image. Inference retains its own reference for comparison. No screenshot FIFO.
- speech.py streams 16 kHz mono PCM in 50 ms blocks to Deepgram. A bounded queue fails closed on audio loss. Finalized segments are joined with interim text until speech_final.
- agent.py versions each changed instruction. Concurrent and hybrid modes wait up to 150 ms for a stable partial. Final speech releases the wait early. A revised transcript cancels the task and invalidates its result. Cancellation cannot recover provider charges. Final speech gates dispatch.
- brain.py handles a limited command grammar locally. For a visual request it sends a resized JPEG via a reused HTTP client to Gemini and consumes the first complete JSON object. Only normalized integer coordinates are accepted.
- Execution uses one pending action slot. After recapture it checks the version, foreground window, stop signal, plan age and mean absolute RGB change in a 64 by 48 pixel patch. Each channel must average less than 8. These thresholds are provisional. Similar-looking replacements and unrelated windows under the target can evade the heuristic.

Sequential mode waits for final speech before capture and waits for the entire model response. All modes share prompts, validation, input dispatch and local commands. Speech ingestion and stop detection remain responsive in all three modes.

## Windows accessibility

Hybrid mode uses comtypes to query Windows UI Automation on a dedicated worker. An exact case-insensitive name filter runs inside the foreground subtree. The only speech normalization beyond command prefixes is the Unicode mapping between single digits and their English names. No application profiles or fixed target coordinates are used.

A unique visible, enabled control yields its runtime ID and bounding rectangle. Ambiguous or invalid matches stop the action. No matching control, a provider error or a lookup exceeding 450 ms allows the normal visual path. The timeout bounds waiting, while an in-flight COM call can finish later.

Before dispatch the executor repeats the lookup in parallel with capture. It requires identical identity and bounds, a point belonging to the foreground window and the usual image and intent checks. A failed recheck rejects the action. UI Automation supplies coordinates only. It never invokes a control directly.

This path avoids model inference for matched labels but cannot determine whether an action is safe from its name alone. Preview remains the default. The 450 ms budget is provisional.

## Panel and application actions

The Windows panel runs the shared agent with the generic planner enabled. Both preview and live input report status through an in-memory callback. Each Start creates a new agent and speech session. The panel starts paused; Preview and Start live explicitly select whether to dispatch input.

apps.py resolves speech against a cached Windows Start menu inventory. Application commands run only after finalization. Arithmetic accepts a restricted grammar and checks foreground ownership and numeric keypad availability before sending keys. No transcript is passed to a shell.

The name resolver prefers an exact installed name before an unambiguous spacing variant or whole-word suffix. Foreground checks prefer the Windows application user model ID. Where unavailable, a title comparison also accepts the final app segment after a document separator.

Activation enumerates visible, uncloaked top-level windows in stacking order. The first matching window is restored if minimized. If the Win32 foreground request fails, the UI Automation worker asks the window to take focus. A second foreground identity check after 120 ms gates success. Launch happens at most once per command. Arithmetic uses the same activation path.

## Browser command planning
The local parser extracts an optional browser name and search text before general app lookup. The hybrid panel can ask Gemini to classify less familiar browser phrasing using text only. Model output is restricted to a browser action with a browser and query copied from the utterance. Windows StartMenuInternet registrations provide executable paths. The executor checks foreground ownership and cancellation between actions. It opens a tab, focuses search, verifies an editable UI Automation element outside the page, types the query and rechecks the field identity and value before Enter.

A scoped page click searches within the active document and separates UI labels from spoken qualifiers. The qualifier does not prove site identity. The optional browser classifier gets 2.8 seconds. The vision request has a five-second limit. Dispatch separately requires a plan younger than three seconds, measured from planning start for clicks. A complete response can therefore arrive too late to use.

## Measurement boundary

The separate benchmark adapter replays timed Deepgram events, captures a dedicated native controls window and checks the resulting state after a local click message. It substitutes window-local focus and input for global OS dispatch. See BENCHMARKS.md for the exact measurement boundary.
The paced benchmark wrapper schedules complete trials and leaves draft cancellation, speech timing and model execution within each trial unchanged. Its offline comparison checks trial identity and cooldowns.

## Generic task planner

`planner.py` adds an optional screen-grounded feedback loop shared by the CLI and panel. Use `--planner` in the CLI; the panel always enables the planner. Gemini credentials are required. The panel offers Preview and Start live buttons without checkboxes. This route handles all finalized requests without calling app or browser handlers. Existing modes remain available when the planner is disabled.

Each inference receives the goal, a fresh screenshot and bounded action history, then returns exactly one validated click, type, key, allowlisted hotkey, scroll, wait, done or blocked action. No application-name branches, title matching or fixed target coordinates are added. The executor recaptures before input, checks click patch stability and window ownership, and checks exact screen equality before keyboard input. It observes again after dispatch; completion and semantic progress are assessed by the model, not proven by pixel comparison.

New speech cancels the previous task. Final speech gates all planner requests. Stop and version are checked after asynchronous work. Foreground changes stop the task, including intentionally opened windows; issue a fresh instruction in the new window. Limits are 20 decisions, 90 seconds and eight seconds per inference. Preview shows only the next action and pauses because an unexecuted step cannot be verified. Failures report their type without logging goals, text or screenshots. Screenshots are sent to Gemini only on an active task.

The model is instructed to block consequential actions, terminal use and credentials. The action schema limits input syntax, but cannot prove the safety of arbitrary visible UI interactions. Live input stays opt-in. No live reliability measurements exist for this new route; earlier benchmarks describe the older route.

## Planner latency and local commands

After final speech, direct scroll, key and simple literal typing requests use the existing local executor. Hybrid clicks try Windows accessibility and repeat the lookup before dispatch. Ambiguity rejects the request. Missing matches and more complex instructions reach the screenshot loop. Common sequencing and targeting words keep typing requests on the planner. This heuristic cannot recognize every phrasing. The default model uses minimal thinking. Each planner POST has an eight-second HTTP timeout within the existing eight-second decision cap. The panel displays cumulative planner milliseconds from loop start.
