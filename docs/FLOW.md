# From speech to one action

```mermaid
flowchart TD
    S[Deepgram transcript] --> V[Cancel superseded work]
    V --> L{Explicit installed app launch?}
    L -->|Unique match| A[Wait for final speech and verify focus]
    L -->|Other input| C[Read foreground controls]
    C -->|Exact unique match, no correction/compound| A
    C -->|Otherwise usable list| M[Ask planner for a control ID or direct input]
    C -->|Unavailable| I[Use latest screenshot immediately]
    M -->|Needs visual context| I
    M -->|One action| A
    I --> A
    A --> G{Current and valid target?}
    G -->|Yes| D[Preview or send once]
    G -->|No| R[Reject this command]
```

In hybrid mode, “Click seven” can start a draft while the user speaks. If controls are missing or insufficient, screenshot inference can also start on partial speech. The first word starts context collection. One correction can start a replacement draft. Further changes cancel it and wait for final speech. Before clicking, Reflex checks the selected control again. A changed target cancels that instruction. The next instruction starts independently.

For keyboard commands the focused control must stay the same. For scrolling keep the pointer over the intended area. An unrelated animation does not block either check.

See [architecture](../ARCHITECTURE.md) for mode differences and [benchmarks](../BENCHMARKS.md) for the Sequential baseline vs. latest run.

## Optional Cerebras planner

Set PLANNER_PROVIDER=cerebras, CEREBRAS_API_KEY in .env and CEREBRAS_MODEL=qwen-3.8-27b. The selected provider handles both labels and screenshots through the existing HTTP client, prompt and action validator. Reasoning is disabled and responses are limited to 256 tokens. Gemini remains the default. No live provider test was run.

## OpenRouter

Set PLANNER_PROVIDER=openrouter, OPENROUTER_API_KEY and OPENROUTER_MODEL=qwen/qwen3.8-27b in .env. OpenRouter shares the Cerebras chat completion adapter, existing HTTP client and action validation. Requests disable reasoning and cap output at 256 tokens.
