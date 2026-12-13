# Optional practice · The 9:10 shuttle

[Return to the main challenge](../README.md). These practice files have a separate timeline, rules and checker. Practice results are separate from the main score.

Start with **[Will Mira catch her bus?](START-HERE.md)** or the illustrated [two-page story](../WorkElate-Mira-and-the-910-shuttle.pdf). Mira and Robin are standing at Gate 4. One should walk to Gate 7. The other should stay. Can WorkElate’s assistant give each person the right answer in time?

Pick one of the four practice exercises below. The story follows the 10,000-person company. The smaller pilot also includes Mira’s route, R017. Each challenge has its own inputs. All names, events, policies and workloads are fictional. No company account, API key, AI model or deployment is needed. Simulate every action locally.

## First five minutes

1. Open `data/1000`. Find route `R017` in the files for your track. The examples below use this size only.
2. Build any interface or service. Export a UTF-8 JSON Lines file, one JSON object per line, with exactly the output fields below. Use JSON null for an absent value. Order of output rows does not matter.
3. Run the checker from this folder with Python 3.9 or later. Any language may produce the results. The checker uses only the standard library.

```sh
python3 check.py people 1000 my-answers.jsonl
python3 check.py memory 10000 my-answers.jsonl
python3 check.py context 1000 my-answers.jsonl
python3 check.py rush 10000 my-attempts.jsonl
```

Run just your track, once at each size, with the corresponding file. A partial file works for the first three tracks and reports what is missing. Rush requires the full attempt log. Exit code 0 means the supplied cases pass. The checker validates output. The judges will inspect how you produced it.

## The company

Tamarind Works (`TW`) organises staff shuttles. All times refer to a single fictional shift on Monday, 14 December 2026 in India. Each route has 50 member records, including one deactivated account. Only active members get a briefing. Another operator (`ZZ`) uses some of the same names and route codes. The files describe two independent versions of TW. Honour the size in the folder name on every run.

| Input | 1,000 members | 10,000 members |
| --- | ---: | ---: |
| Routes | 20 | 200 |
| Active members | 980 | 9,800 |
| Directory rows including other records | 1,060 | 10,600 |
| People queries | 100 | 1,000 |
| Facts / memory queries | 1,060 / 1,080 | 10,600 / 10,800 |
| Evidence blocks / decisions | 1,037 / 20 | 10,361 / 200 |
| Brief triggers / unique jobs | 1,274 / 980 | 12,740 / 9,800 |

Use only the input files named for your track. Files ending in `_checks.jsonl` contain answer fingerprints for the checker alone. The judges can swap in another dataset with the same schema. Never use fingerprints, record order, ID patterns or another track's results to infer an answer.

## 01 · people / Which Priya Rao?

**Files** — `directory.jsonl`, `people_queries.jsonl`.

Dev asks Chief for a handoff to Priya Rao on route R017. Two active people answer to that name. So do an inactive marshal, an invitee and someone at a different operator. Preview a recipient or ask one useful question. Never send anything.

- Show the counts for TW members, active members, deactivated members and invites in the demo. A member has `state=member`. An orphan has lost its underlying user. An invitation is still pending. Neither counts as a member.
- Each query supplies a trusted org, caller and route. Restrict to active members of that org and route. Apply the role if specified. A null role imposes no role restriction.
- Compare trimmed, case-insensitive full names. A partial name never qualifies. For `me`, match the caller ID within the same eligible set.
- Exactly one result gives `match` and its user ID. Two or more give `ask` and null. Zero gives `none` and null. In your interface give the user a useful distinction, such as role, without disclosing excluded people. Fuzzy suggestions may help a user refine a search but cannot select a recipient.
- Output one row per query. In the demo, measure candidate rows inspected per lookup and show the effect of deactivating a matched user after a preview.

```json
{"q":"qcd2edbbb2871","action":"ask","user":null}
{"q":"q03bf792a3d31","action":"match","user":"U00801"}
```

## 02 · memory / I asked you to forget

**Files** — `facts.jsonl`, `memory_queries.jsonl`.

Mira saved a private meeting point. At 08:54 she asks Chief to forget it. At 08:58 she asks which gate was on the plan at 08:43. Preserve the old plan without restoring the private note. Here the question is what the plan said. Permission to print it is a separate decision in track 03.

- The query stream is sorted by `at` (request time). Consume it in order. A null `as_of` means the request time. Otherwise use `as_of` for the historical plan. An example with `at=08:58` and `as_of=08:43` has two different clocks.
- Match org and route. A null owner is shared on the route. A named owner must equal the viewer. Each query is from an active member of its route.
- At plan time, include a fact from `start` inclusive until `end` exclusive. A null end is open. There is at most one applicable value per field after filtering.
- At request time, exclude a fact if either `forgot_at` or `revoked_at` is present and has arrived, including that minute. This applies to historical requests, cached answers, model context and citations. The exercise's event log retains old rows to simulate stale reads. Future changes must have no effect before their own time.
- Output the gate number, the viewer's note or null, and exactly the contributing fact IDs in any order. Show how a cached answer is rechecked. Never show a suppressed note, even in an explanation, trace or prompt.

```json
{"q":"q742f6e8d433c","gate":7,"note":"Wait by the blue kiosk","sources":["f3168f840d554","fc80b648acaf3"]}
{"q":"qaccfbc3901fb","gate":7,"note":null,"sources":["f3168f840d554"]}
{"q":"q27f2c7a9660a","gate":4,"note":null,"sources":["fc8d8dcb7fca9"]}
```

## 03 · context / Can I print the sign?

**Files** — `blocks.jsonl`, `context_queries.jsonl`.

Dispatch has an approved sheet in Docs. The marshal checks in through Board. Yesterday's messages still flood Mail. Produce a small evidence packet and a clear print or hold recommendation. Nothing is sent to a printer.

- Use the query's exact org, route and day. `readable` is the current permission for that query's viewer. Exclude unreadable blocks before assembling context.
- Find the highest revision of **approved** Docs and the highest revision of **confirmed** Board independently. Each eligible maximum is unique. A draft, pending check or forwarded email cannot authorise a sign.
- Print only when both exist and agree on the gate. Otherwise hold and return null for the gate. Cite the selected eligible records, including whichever exist on a hold. Explain disagreement or missing confirmation in your demo without revealing inaccessible content.
- `packed` lists every full block passed to Chief. Include the citations. On print only, you may add readable approved `guide` blocks for the same org, route, day and printed gate. Include at most one per topic. No other extras are valid. Maximise distinct useful topics across answers. Do not cite the guides as authorisation.
- The supplied `cost` represents a complete block. Excerpts are shortened for humans. Sum costs once per ID and stay within `budget` (800 units). No splitting or retokenising. These are simulation units. The demo should show what made it into context and which evidence supports the answer.

```json
{"q":"q3cab0b320ca3","action":"print","gate":7,"citations":["sd225aeab9f88","sbbb1925555b9"],"packed":["sd225aeab9f88","sbbb1925555b9","sba26ec929cd2","s2b74d7f6e22c"]}
```

That example spends 295 + 263 + 124 + 114 = 796 units. Only the first two blocks support the print decision.

## 04 · rush / The 9:00 rush

**Files** — `jobs.jsonl`, `events.jsonl`.

At 09:00, everyone is scheduled for a personal brief. One in five also opens the page. Repeated schedule triggers and failed attempts compete for the same capacity. Simulate a schedule in integer milliseconds. No real waiting or notifications.

- All events arrive at 0. Group by user for this single organisation and day. Each job has a route and a prechecked gate. A null gate is a successful **hold** message and must stay null.
- Workers are numbered 0 through 23. One attempt occupies one worker continuously for its duration. A new attempt may start exactly when the previous one ends. No preemption.
- Successful **full** costs 1,200 ms and includes an explanation. Successful **basic** costs 250 ms and contains just route and gate or hold. A user with any `open` event must get full by 120,000 ms. Every user must finish by 300,000 ms. Maximise full deliveries within those limits.
- A job with `fail_first=true` has exactly one failed first attempt. Its duration is 400 ms regardless of mode. Its gate is null and it delivers nothing. Wait at least 2,000 ms **after the failure ends** before starting the retry. The worker is free during this wait. Succeed exactly once on the second attempt. Other jobs succeed on their only attempt.
- Output one row per attempt. The checker infers success and end times from the log. Show a timeline or queue and the brief for one user. A full explanation may use job data only, for example that dispatch has not cleared this route yet.

```json
{"user":"U00459","worker":0,"start_ms":0,"mode":"full","gate":null}
{"user":"U00804","worker":0,"start_ms":400,"mode":"full","gate":7}
{"user":"U00459","worker":1,"start_ms":2400,"mode":"full","gate":11}
```

For the live change, reduce to 20 workers numbered 0 through 19 and check with `python3 check.py rush 10000 changed.jsonl --workers 20`. The main submission still uses 24 workers.

## Bring to the demo

Give the judges one command to run your entry against a supplied data directory. Include your code, output files, test results, a short decision log and a three-minute walkthrough. A terminal demo is welcome. Make one trade-off visible. Explain what you would change if the inputs doubled overnight.

For tracks 01–03, show the same baseline and your approach at each size. Report initial load or indexing time, total run time, peak process memory and warm p95 lookup time. Use the same machine and inputs. Time each request separately after loading, run five passes, and take the value at position ceil(0.95 × sample count) after sorting, starting at one. Describe caching and any model calls. For track 04, report the checker's simulated p95, last finish and full share, plus real simulator run time and peak memory. Report any missing measurement honestly.

Judges award 40 points for correct results, 20 for handling changes safely, 20 for measured scaling, 10 for usefulness to the person and 10 for reproducibility. A high score requires both a working result and a demonstration that handles new data. If time runs short, show the R017 story working and name the remaining failure.
