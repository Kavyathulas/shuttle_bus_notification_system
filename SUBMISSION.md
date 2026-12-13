# Team submission · Will Mira catch her bus?

**Team** __________   **Members** __________

## How to reproduce the result

- **Language:** Python 3.9 or later, standard library only. No setup, install, model, network or key. Run and measured on Python 3.12.10; the source was also syntax-checked against 3.9 but not run on it.
- **One command** for any folder holding the same `.jsonl` files:

  ```sh
  python solver.py <folder> > answers.jsonl
  ```

  In **Windows PowerShell 5.1**, `>` saves UTF-16, which `check.py` cannot read. There, use `python solver.py <folder> --out answers.jsonl` (or run the command above from `cmd`).
- **Outputs and checker results:**

  ```sh
  python solver.py data/1000/shuttle > pilot.jsonl
  python check.py shuttle 1000 pilot.jsonl      # 1113/1113 complete, 4452/4452 groups, PASS
  python solver.py data/10000/shuttle > rollout.jsonl
  python check.py shuttle 10000 rollout.jsonl   # 11125/11125 complete, 44500/44500 groups, PASS
  ```

- **External model or service:** none for answers. The web page has an optional "AI wording" box, off by default, which needs your own `GEMINI_API_KEY` in `.env` (see `.env.example`). It sends only the instruction, reason, route and departure time of a confirmed answer, and discards any reply that changes or adds to them. It has not been run against the live service.
- **Demo:** `python demo.py` (terminal) or `python app.py`, then http://localhost:8000. Preview only: nothing is sent, booked or created. `python bench.py` repeats the measurements.

## One decision in plain English

**Question** `xadddaea77f48`, 14 December, 9:00 am (1,000-person data): Mira asks, "I'm at Gate 4. Where should I go?"

**Answer:** Go to Gate 7. Route R017 leaves at 9:10 am.

| Claim | Record IDs |
| --- | --- |
| The login is one active employee | staff `U00803`, alias `xbe4f3cfa73f6` |
| Her bus is trip `trip26344870def3` | pass email `x8856150b7694`, recipient alias `xbe4f3cfa73f6` |
| The approved sheet says Gate 7 | sheet `xbc3fdffec541`, posted 8:52 |
| Boarding staff confirm Gate 7 | confirmation `x05a9ea6c97a7`, posted 8:53 |

**Rejected:** the Gate 4 written in her own pass email `x8856150b7694`. The email proves which bus is hers. It was sent at 8:40, before the move, and an email's gate cannot authorise walking anywhere. Also rejected: a forwarded email, a quoted reply, a look-alike sender, a pass sent to a badge address before she held it, and another Mira Sen's pass.

**Duplicate:** without the confirmation the answer is "We're still checking your gate. Please ask the transport desk." When it arrives the answer becomes "Go to Gate 7". Delivering the identical record twice more changes nothing: `ingest` reports no change.

**Update:** replacing that confirmation with one for a different gate makes the two records disagree, so the gate becomes null. Restoring it brings Gate 7 back.

**Over the morning:** 8:43 Stay at Gate 4 · 8:52 still checking (new sheet, not yet confirmed) · 8:53 Go to Gate 7 · 8:54 a personal note she asked Chief to forget leaves the answer · 9:00 and 9:03 Go to Gate 7. At 9:00 in the large company, Mira (R017) goes to Gate 7 and Robin (R070) stays at Gate 4.

## Performance

**Machine:** Intel Core i3-1115G4 @ 3.00 GHz (4 logical CPUs), 8 GB RAM, Windows 10, Python 3.12.10.

**Baseline:** the same rules as the entry, but it re-reads the folder and rebuilds every index for every question. The entry reads and indexes once.

**How measured:** each run is a separate process. Total seconds is wall-clock time including Python startup, input loading and writing the output (entry: median of 5 runs). Peak memory is the process's peak working set, reported by Windows. "Time after one update" is, for the entry, the median of 2,000 rounds of `ingest` one changed record and answer the same question; for the baseline, the median time to rebuild and answer one question.

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 133 | 40 | 0.11 s | 20.00/20 |
| 1,000 | Entry | 0.29 | 40 | 0.045 ms | 20.00/20 |
| 10,000 | Baseline | 16,798 **(estimate)** | 236 | 1.59 s | not measured |
| 10,000 | Entry | 1.98 | 237 | 0.046 ms | 20.00/20 |

**Estimate:** the full large baseline was not run. Its total is the mean time of 25 evenly spaced questions multiplied by 11,125 (about 4.7 hours). Those 25 answers match the entry's. Its peak memory and per-question time are measured on the sample.

**Memory** is almost the same for both approaches, because each holds one full copy of the data. The saving is time.

**Which records were read again after a change?** For Mira's question at both sizes: 6 alias rows, 11 emails, 7 dispatch rows and 1 note, plus her staff record. Nothing else is re-read, so the time does not grow with company size. No answer is cached, so a note's `forgot` time is applied on every request.

## What still fails or needs human judgement

- **For the transport desk:** a missing or disagreeing confirmation, an unreadable transport record, a shared address and a cancellation all end without a gate. Chief does not guess.
- **Out-of-order updates:** records carry no version, so `ingest` lets the last delivered record with an ID replace the earlier one. An old copy arriving late, with different content, would overwrite a newer one. Two different records with one ID *in the files* are both kept, so a disagreement becomes null.
- **Note field names:** GUIDE.md asks for "source ID and exact text" but shows no example. We output `{"source": ..., "text": ...}`; the checker accepts it.
- **"Stay" or "Go"** depends on the rider saying where they are ("I'm at Gate 4"). Otherwise Chief says "Go to Gate N".
- **The web page is a local preview.** The login is typed into a box to demonstrate matching. A real deployment must take it from sign-in.
- Everything is held in memory, and `ingest` is not safe to call from several threads at once.
