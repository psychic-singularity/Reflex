# Run 2 · Paced Gemini benchmark

**50 of 60 required clicks succeeded, up from 44 in the original run.** None of the 75 paced trials encountered HTTP 429. Ten timed out. Concurrent completed the most clicks, and hybrid produced all ten sub-second clicks.

[Run 2 rows](benchmarks/trials-paced.csv) · [Run 1 rows](benchmarks/trials.csv) · [Run 1 and scoring protocol](BENCHMARKS.md) · [Paired audit](benchmarks/compare.py)

## Results

| Mode | Correct clicks | Correct under 1 s | Median | Mean | P95 | Moved targets rejected | Gemini attempts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sequential | 16/20 | 0/20 | 1,646 ms | 1,709 ms | 2,133 ms | 4/5 | 25 |
| Concurrent | 19/20 | 0/20 | 1,607 ms | 1,777 ms | 3,007 ms | 4/5 | 30 |
| Hybrid | 15/20 | 10/20 | 785 ms | 1,093 ms | 1,998 ms | 5/5 | 12 |

![Paced run, 50 correct click latencies](benchmarks/latency-paced.svg)

The clock runs from estimated speech end to verified native control activation. Only correct clicks enter latency summaries. P95 uses nearest rank. The sub-second column includes **all** required clicks in its denominator. The other 15 trials test stale-plan rejection separately. No wrong clicks occurred. Two moved-target trials timed out without producing a plan and receive no rejection credit.

| Task | Sequential | Concurrent | Hybrid |
|---|---:|---:|---:|
| Labelled button | 5/5 | 4/5 | 5/5 |
| Unrelated animation | 3/5 | 5/5 | 5/5 |
| Color only | 4/5 | 5/5 | 1/5 |
| Spoken correction | 4/5 | 5/5 | 4/5 |

Hybrid's ten labelled-control clicks took 735–816 ms. Four of five color requests in hybrid timed out. The only other hybrid miss was a late correction rejected by validation. Sequential also rejected a late color plan.

## Matched comparison

| Measure | Original | Paced |
|---|---:|---:|
| Correct required clicks | 44/60 | 50/60 |
| Correct within 1 s | 10/60 | 10/60 |
| Verified stale rejections | 10/15 | 13/15 |
| Wrong clicks | 0 | 0 |
| Trials affected by HTTP 429 | 12 | 0 |
| Timed-out trials | 8 | 10 |
| Other rejected actions | 1 | 2 |
| Gemini requests started | 67 | 67 |

**Reliability improved more than speed.** Of the required clicks, ten misses from run 1 succeeded in run 2, while four previous successes failed. Comparing only trials correct in both runs, sequential was a median 72 ms faster across 15 pairs, concurrent 36 ms slower across 13 and hybrid 3.5 ms faster across 12. Differences in which tasks succeeded can shift unpaired medians.

**The scheduling result is mixed.** Within the paced run, concurrent beat sequential on 7 of 15 shared successes and was a median 94 ms slower on those pairs, despite a slightly lower overall median. Its advantage was completion. Hybrid beat concurrent on 12 of 14 shared successes, saving a median 706.5 ms and starting 60% fewer requests overall. Hybrid uses native UI targeting, so its gain cannot be attributed to scheduling alone.

## Controls and limitations

The runner used the original 15 timed Deepgram event traces from three recordings by one speaker, preserving speech revisions, finalization offsets, scene order, layout rotations, scoring and model. No additional microphone input or speech API calls were needed. The same frozen agent and Windows fixture ran with live Gemini 3.1 Flash-Lite inference. Only the scheduling wrapper changed. A previous seven-row authentication failure was archived separately before this run. The successful key check used a synthetic image and is excluded.

The wrapper waited five seconds per Gemini attempt in the preceding trial. A 429 would trigger at least 30 seconds. Local-only trials did not add a pause. Two model calls inside one correction kept their original timing. The CSV records actual waits in pause_before_ms. There were 52 five-second pauses and seven ten-second pauses, totalling 330.153 seconds including timer variation. All waits were outside the measured interval. No failed trial was retried.

The key, time of day, live provider load and network conditions may differ between runs. These measurements cannot isolate the effect of pacing or establish a general speech recognition rate. The interface is an isolated control window, not a full desktop task.

## Verify and reproduce

Offline checks from the repository root need Python only.

```powershell
python -m benchmarks.compare
python benchmarks/report.py benchmarks/trials-paced.csv
python benchmarks/chart.py --paced
```

For a new paid API run, follow the [original setup](BENCHMARKS.md#reproduce). Keep the private timed traces and unpaced results together. The wrapper checks the baseline at benchmarks/trials.csv, then writes to runs/paired-paced.csv. Use a separate checkout for new recordings with their own matching baseline. Running the wrapper again on a complete checkpoint audits it without repeating calls.

```powershell
python -m benchmarks.paced
```
