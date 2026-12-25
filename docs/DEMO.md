# Reflex walkthrough

Allow about two minutes. Use the actual panel and a clean primary display. Keep the panel transcript, status and target visible together. Pause listening during narration so the agent only hears commands.

## Before recording

- Run the [setup and preview](../README.md#run-a-preview-in-powershell). Check the microphone and screen recorder together. Hide notifications, private tabs, bookmarks and the terminal containing credentials.
- Prepare an empty editor, a calculator in standard view and a blank browser tab. Use a disposable profile. Check the accessible name of a visible key in preview. A localized keypad may expose a different name.
- Keep F8 within reach. Start in Preview. Rehearse once with the exact screen layout you plan to record.

## Suggested takes

| Time | Show | Say or explain |
|---|---|---|
| 0:00–0:15 | Panel paused beside the keypad | “Reflex listens for voice commands while it keeps the latest screen available. I’ll show when it can act without a vision request.” |
| 0:15–0:35 | Start in preview, focus the keypad, wait for Listening | **“Click seven.”** Show the transcript and reported route. The number should stay unchanged. Pause. |
| 0:35–0:55 | Press Start live and refocus | **“Click seven.”** Wait for the display to change. Pause. If the controls route succeeded, explain that Gemini selected the ID and Windows supplied the button location. Audio still went to Deepgram. |
| 0:55–1:15 | Focus a blank editor with a visible caret after restarting | **“Type hello world.”** Wait. **“Press enter.”** Wait. **“Stop.”** Show the text and the paused panel. |
| 1:15–1:35 | Restart and focus a browser | **“Open a new tab.”** Wait for the result, then press F8. Show the new tab and explain the keyboard shortcut. |
| 1:35–2:00 | Show the [paced results](../BENCHMARKS-PACED.md) with listening off | “On the earlier benchmark build we ran the same tasks in three modes. Hybrid finished ten of twenty required clicks in under a second and used twelve Gemini requests against Concurrent’s thirty. Concurrent completed nineteen clicks. Four Hybrid colour requests timed out.” |

## Optional vision example

On an isolated screen with one clearly coloured control, start **Preview** and say “Click the blue button.” Check the route before describing it. Only a vision result demonstrates screenshot targeting. A timeout is a failed attempt. Never describe a preview as a completed click. The controlled fixture results also show how the agent handled moving targets and spoken corrections.

## Before sharing

Watch the exported video with audio. Check that the viewer can read the panel, see which actions actually happened and distinguish demo timing from benchmark results. Verify the repository and video links in a signed-out browser. Attach the [challenges document](CHALLENGES.docx) and send the updated résumé PDF separately.
