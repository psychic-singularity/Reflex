# From speech to one action

The [architecture](../ARCHITECTURE.md) describes the implementation. This example follows **“Click seven”** through the benchmark Hybrid CLI without `--planner`.

```mermaid
flowchart TD
    S[Microphone] --> D[Deepgram transcript updates]
    D --> V[Version the instruction]
    V --> P[Plan after stable partial or final speech]
    P --> L{Local command?}
    L -->|Yes| G
    L -->|Click| U{Windows UI Automation}
    U -->|One usable match| C[Control centre and identity]
    U -->|Ambiguous or unsafe| X[Skip]
    U -->|Unavailable or no match| F{Gemini enabled?}
    F -->|No| X
    F -->|Yes| M[Ask Gemini for coordinates]
    O[Continuous capture] --> B[Latest frame only]
    B --> M
    B --> C
    C --> G[Wait for final speech]
    M --> G
    G --> R{Still current and valid?}
    R -->|No| X
    R -->|Yes| E[Preview or dispatch]
```

1. **Listen and observe.** The microphone streams to Deepgram. Capture replaces the last screen image independently. An idle screen generates no vision requests.
2. **Plan.** A stable partial can start work after 150 ms. An earlier final transcript ends the wait. A changed transcript invalidates the old plan, even if its HTTP request already started.
3. **Locate.** For “Click seven”, Windows can expose a control named “7”. One valid match supplies coordinates without a Gemini request. A missing label can lead to screenshot targeting. Duplicate matches stop the click.
4. **Validate.** Wait for final speech. Check instruction version, stop state, age, focus and a fresh patch around the point. For Windows targets, also confirm identity, bounds and window ownership. A moved button should fail this check.
5. **Act once.** Preview reports the plan. Live mode sends input. For launch or search workflows, the handler checks activation and cancellation between steps. After a rejection, speak a fresh command.
6. **Stop.** Pause, F8 or “stop” ends the panel session. Start creates a fresh agent.

## Other paths

- **Sequential** waits for final speech, captures on demand and reads a full vision response. **Concurrent** starts from the latest available image and can consume the first complete streamed answer. Both bypass the Hybrid control lookup.
- Browser parsing precedes generic app lookup. A recognized search uses the registered browser and checks the address field before submission. Optional text classification waits for final speech.
- The [benchmark](../BENCHMARKS.md) replaces microphone input with timed events and global dispatch with verified window-local clicks. Pacing adds waiting time between trials only.

## Generic multi-step requests

Press Preview or Start live in the panel, or use `python main.py --planner --command "write a greeting in the focused editor"` for a preview. Add `--live` only when ready to execute against disposable content.

The panel reads the foreground control list. A stable partial transcript can start one text-only request with numbered labels. A correction discards the draft. Final speech gates input. A direct result is checked and sent once, with a fresh identity and position check for mapped clicks. Duplicate labels stop the click.

For a missing map, visual target or compound task, the planner sends a fresh screenshot after final speech and observes again after each input. Changed focus, uncertainty, timeout, stop or the step limit ends execution. Preview stops before dispatch.

## Standalone app launches

An explicit standalone launch waits for final speech, matches the installed Start menu inventory and uses the guarded activation helper. A unique match avoids Gemini even when the panel is focused. Other input still requires a different foreground window.
