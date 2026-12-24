# Working in Reflex

Read TARGET.md and docs/PROGRESS.md first. Keep the Windows prototype small.
Use one generic action pipeline. Never branch on app names, labels, window titles or fixed coordinates.
Keep credentials in .env and recordings and raw logs in runs/. Never print secrets.
Keep real input opt-in. Test with fake input first. Do not run live microphone or desktop tests without consent.
Run python -m unittest discover -s tests after changes. Report offline and live checks separately.
Update docs/PROGRESS.md each session and docs/BUGS.md for defects, causes, fixes and regression tests.
Keep docs/FLOW.md and ARCHITECTURE.md aligned with code. Record actual measurements and failures in BENCHMARKS.md.
Avoid unrelated dependencies and UI work until the basic demo passes.
Commit each meaningful milestone locally. Review staged paths for secrets and private data before committing. Push only when requested.
