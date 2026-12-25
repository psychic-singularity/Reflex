# Reflex architecture

Reflex separates **when to plan** from **how to find a control**. A slow network request can run while the microphone and screen capture keep updating. A newer instruction can replace the pending plan. Only the current, finalized instruction can reach dispatch.

The table below describes the benchmark CLI without `--planner`. The voice panel uses the generic planner described below.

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

## Generic planner in the panel and CLI

The panel and hybrid CLI with `--planner` pass the original transcript to Gemini. Stop is local. A stable partial of at least two words can start one draft after 150 ms. A changed transcript cancels the draft and waits for final speech. No input or screenshot upload occurs before final speech.

Windows UI Automation collects enabled, visible, non-password controls from the foreground window using a cached query. The worker has a 250 ms wait limit and falls back to vision for more than 100 results. Only numbered names go to Gemini. Identity, bounds and the screenshot remain local for this decision. Gemini either requests one validated input, blocks the request or asks for an image. A control click must still match one unique label, runtime ID, bounds, foreground window, ownership and local image patch.

If the map is unavailable or insufficient, the screenshot planner observes after each step. It stops on uncertainty, a changed foreground window, cancellation, a decision timeout of eight seconds, a 90-second budget or 20 loop iterations. A map decision can add one request before image planning. The panel masks its own rectangle during capture. Preview never sends input. Most panel requests depend on Gemini, with a local exception for installed-app launches. Other CLI modes retain their baseline behavior without the planner.

## Standalone app launches

The panel preloads the installed-app inventory. Explicit launch requests reuse the existing local parser and activation helper. A planner-proposed open action requires a name from the transcript and a unique installed match. Activation ends the task. The panel blocks ordinary input into itself.
