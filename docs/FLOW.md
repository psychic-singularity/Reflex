# From speech to one action

The [architecture](../ARCHITECTURE.md) describes the implementation. This example follows **“Click seven”** through Hybrid with the panel listening.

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

After final speech, simple typing, keys and scrolling run locally. Hybrid clicks use a unique revalidated Windows control when available. Ambiguous matches stop. Missing matches and compound requests follow the loop below.

Fresh screenshot → Gemini next-action decision → schema validation → stop/version/focus and fresh-screen checks → input → observe again → next decision. Completion, uncertainty, changed focus, cancellation, timeout or a step limit ends the loop. Preview stops before the first input. All actions use the same desktop adapter without per-app rules. A foreground change requires another instruction.
