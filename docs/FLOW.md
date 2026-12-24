# Runtime flow

1. Start in preview unless --live is explicitly selected. Hybrid is the default mode.
2. Observe the primary display in hybrid and concurrent modes. Accept speech or one typed command.
3. Replace obsolete plans on transcript revisions. Stop cancels dispatch. A stable partial may start planning after 150 ms. A final transcript releases the wait immediately.
4. Handle keyboard and scrolling requests locally. For labelled clicks in hybrid mode, ask Windows for a unique visible control in the foreground window. Reject ambiguous matches.
5. Use Gemini for visual requests without an accessibility match. Sequential mode waits for the final transcript and full response.
6. Wait for final speech before dispatch. Recheck accessibility identity and bounds in parallel with screen capture for UIA clicks. Check window ownership, pixels, focus, age and intent. Reject stale actions.
7. Preview or send one action. Log the route, planning duration, cumulative Gemini calls and estimated latency.
The optional panel starts paused. Start opens speech streaming. Pause, F8 or stop cancels the session. With Gemini disabled an unmatched visual target is skipped.
Open, close and arithmetic requests use the local apps route. Only finalized commands may launch or close windows or enter expressions. The panel displays the latest transcript locally.
Before closing, match the foreground app identity or use a bounded window-title fallback when the identity is unavailable. A close request never force-terminates a process.
Open and arithmetic requests reuse, restore or launch the app, then verify foreground focus. Cancellation or failed activation prevents follow-up input.
Browser requests take precedence over generic launch requests. Resolve the registered browser, activate it if specified, verify its process and open a tab. For searches, verify the focused search field before typing and again before submission.
The benchmark replays recorded speech events in rotating mode order. A separate Windows fixture verifies the selected control and can relocate it between planning and validation. Rejected plans and API failures remain in the output.
The optional paced runner checks original inputs, waits between trials according to prior request count, calls the unchanged trial routine and checkpoints the results separately.
