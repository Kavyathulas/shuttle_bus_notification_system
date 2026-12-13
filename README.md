# Will Mira catch her bus?

Mira and Robin are waiting at Gate 4 when someone calls out, “The bus has moved!” They have time to walk to the new gate, but there’s no time to walk back. Who should go?

Build an assistant that can answer each rider separately. In the larger company 29 active people share the name Mira Sen. The inbox contains 61,534 messages. Logins change hands, old emails get forwarded and a personal note disappears while people are boarding.

**Start with the opening scene in the [illustrated story](WorkElate-Mira-and-the-910-shuttle.pdf).** For this challenge the dataset gives the precise timing. The new sheet arrives at 8:52 and confirmation is a separate event. Use the four result groups in the [data guide](GUIDE.md) for every request. The four exercises on page two of the PDF are [optional practice](practice/README.md) with their own data and checker. They carry no points in the main challenge.

**First milestone** — Find `mira.sen@tamarind.example` in the pilot questions, ignoring case. Explain what Chief can safely say at 8:52 and again at 8:53. At 9:00 compare the two riders in the larger company. Show what stays out of Chief’s answer after Mira asks to forget something.

## Run your first case

Use any language. The optional starter and checker need Python 3.9 or later with no extra packages. All records and organisations are fictional. Work offline. Keep each company size separate.

From this folder, check that the pilot files are readable.

```sh
python3 starter.py data/1000/shuttle --inspect
```

Implement `prepare` and `answer` in `starter.py` or use your own program. Read the input files listed there and follow [the output format](GUIDE.md). The starter deliberately writes only question IDs until you implement it. The checker should report zero points on that first run.

```sh
python3 starter.py data/1000/shuttle > pilot.jsonl
python3 check.py shuttle 1000 pilot.jsonl
python3 starter.py data/10000/shuttle > rollout.jsonl
python3 check.py shuttle 10000 rollout.jsonl
```

## Bring to the demo

Submit your code, `pilot.jsonl`, `rollout.jsonl` and a completed [submission note](SUBMISSION.md). Include one command that accepts a fresh folder of input files. The judges will run a changed case. Measure time and peak memory on the same machine at both sizes. Show the evidence behind one answer and how you handle a duplicate event.

A terminal demo is fine. Simulate every action. Never send messages, place orders or create real reminders.
