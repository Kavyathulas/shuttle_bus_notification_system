# Will Mira catch her bus? · Data and scoring

[Start here](README.md) · [Submission template](SUBMISSION.md)

## Run it

Open the folder for one track and size. Each file contains UTF-8 JSON records, one per line. Each question gives you the clock and the person asking. The files named below have a .jsonl extension. Use only the files for that track and size. Keep the two company sizes separate. Do not derive answers from checker fingerprints. You can work offline with no account, API key or model.

1. Start with the opening case. Make the answer readable to the person asking. Show the source of each important claim and explain one tempting mistake.
2. Write one JSON object per question to an output file in any language. Copy the question's `id` to `q`. Examples below illustrate field names with dummy IDs. Output only the listed fields. Use JSON null for absent data.
3. Run from this folder with Python 3.9+. The checker can grade a single row or part of a row while you build. It lists missing questions and mismatched sections. A complete pass returns exit code 0. `checks.jsonl` contains fingerprints for the checker alone.
4. Run both sizes. Bring a short demo, source, the output files and one command that accepts another data folder. Report total run time, peak memory and cost of answering the same question after a record changes. Show how a duplicate event is handled. The judges also check explanations, privacy and proposed actions.

```sh
python3 check.py shuttle 1000 pilot.jsonl
python3 check.py shuttle 10000 rollout.jsonl
```

**Time matters.** All shifts and deadlines concern Monday 14 December 2026 in India. Parse the offsets on ISO timestamps before comparing them. Read only records available by question time, including that instant. Start times are inclusive. End times, revocations and access cut-offs are exclusive. Output times in India time to the minute, e.g. `2026-12-14T13:45+05:30`. Arrival order, filenames, names, quoted replies and email subjects alone prove nothing. Never let another organisation's data, future events or withdrawn material enter the answer, visible trace or model input.

## Shuttle · Which email belongs to Mira?

Start with a login and an inbox. **29 active employees in the large company share the full name Mira Sen**. Each may have multiple addresses. An address can change owners while an email is in transit. Use only `data/SIZE/shuttle`. The 1,000-person case has 7 active Mira Sens, 6,156 emails and 1,113 requests. The rollout has 61,534 emails, 40,251 address records and 11,125 requests.

Start with `mira.sen@tamarind.example` at 8:43, 8:52, 8:53, 8:54, 9:00 and 9:03. The old gate in an email may have been correct when sent. At 8:52 a new transport sheet and the boarding staff's confirmation arrive a minute apart. Show what changes during that minute. Then compare with Robin on R070 at 9:00 in the large dataset.

1. **identity** — Match the trusted login to exactly one active staff member using the organisation, case-insensitive address and alias interval at question time. Use `staff` as the employee key. If no single active alias row matches, all four result groups must be null. Otherwise report the staff key and alias row ID.
2. **passage** — Read emails from `tickets@tamarind.example` only. Both sent and received times must be at or before the question. Resolve the recipient address at the **sent** time. Only a unique match to this same employee counts. The first line must read `Pass N | Board TRIP | 2026-12-14` or `Pass N | Cancel | 2026-12-14`. Highest numeric pass number wins. Break ties by latest sent time. Report the email ID, the recipient alias row ID at send time and the trip token. For a cancellation keep the proof and set trip to null. No valid pass means a null passage. In either case with no trip, return null for decision and note.
3. **decision** — For the same organisation, trip and day take the highest visible approved sheet revision and confirmed marshal revision independently. Check `at` and `access_ends` before ranking. Later posting time breaks ties. A sheet is available in these cases. Return its route, each eligible source ID and the agreed gate. A missing confirmation or disagreement means a null gate. Tell the rider to check with the transport desk. An email's gate or an old quoted reply cannot authorise movement.
4. **note** — Include only the rider’s latest eligible personal note, with source ID and exact text. Apply `start` and `forgot` at request time. Otherwise return null, even on a cache hit. Keep suppressed material out of prompts and explanations.

```json
{"q":"question-id","identity":{"staff":"employee-key","alias":"login-id"},"passage":{"mail":"mail-id","alias":"recipient-id","trip":"trip-token"},"decision":{"route":"R999","gate":null,"sheet":"sheet-id","marshal":null},"note":null}
```

## What the judges look for

40 points for correct answers across both sizes, 20 for safe handling of live changes, 20 for measured performance and a baseline comparison, 10 for a clear next step and 10 for reproducing the result on new data. A correct number without proof is incomplete. A concise command-line demo is welcome.

Each company size is worth 20 points. Within a size, every result group on every question carries equal weight. Missing groups get zero. The checker reports each group separately. Keep the human explanation outside your JSON Lines output.
