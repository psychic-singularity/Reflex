# Reflex delivery target

Submit by December 25 at 18:00 IST. Freeze features by 11:30 and reserve the last hour for delivery.

## Acceptance criteria
- [ ] A Windows user starts one process, focuses a visible app on the primary display and speaks one action at a time.
- [ ] Demonstrate clicking a visually described control, typing, scrolling, pressing keys and stopping across Calculator, a browser and Notepad. Use no per-app rules.
- [ ] Capture at a target of 30 FPS with a single latest frame. Keep one active inference, reject old intents and check the target again before clicking.
- [ ] Show a spoken correction and a moving target. Require zero wrong clicks on these tests. Idle observation should make zero Gemini calls.
- [ ] Compare sequential and concurrent modes using identical audio, model, prompt and screen conditions. Aim for median speech-end to correct dispatch below 1 second. Report actual misses.
- [ ] Publish clean source, setup, architecture, benchmark evidence, walkthrough video and challenges DOCX. Deliver updated resume PDF separately.

## Build order
1. Exercise the shared parser, screenshot grounding and input guard with synthetic data.
2. Connect Deepgram and Gemini. Verify dry runs, then try real input on disposable content.
3. Measure paired trials. Tune only observed bottlenecks. Consider accessibility lookup only if visual grounding falls short.
4. Recheck setup in a fresh environment, record the demo and finalize the submission. Never publish keys, private screens or raw voice without review.

## Hybrid implementation milestone
The vision smoke tests exceeded the latency target. Windows UI Automation is now implemented for labelled targets. Measure correct sub-second actions separately for UIA and visual fallback. Keep acceptance boxes open until verified.

## Delivery checklist

- [x] Document setup, runtime decisions, known limits and both controlled runs.
- [x] Verify the offline test suite, audit paired data and review the challenges DOCX.
- [ ] Record the [walkthrough](docs/DEMO.md), upload it and link it from the README.
- [ ] Publish the reviewed repository to GitHub without local credentials or raw recordings.
- [ ] Check both links as a reviewer, attach the challenges DOCX and updated resume PDF, and submit by 18:00 IST.
