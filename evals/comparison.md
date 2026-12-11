# Ask your memories: Ollama and Claude compared

The same questions over the same synthetic memories, through the same
tool loop and citation checks. Built by `python evals/run_evals.py
--compare` from the `results-*.md` files beside this one.

| Metric | Claude `claude-haiku-5-5` | Claude `claude-opus-5-5` | Ollama `qwen2.5:7b` |
| --- | --- | --- | --- |
| Answerable questions answered with a correct citation | 94% (16 of 17) | 94% (16 of 17) | 100% (17 of 17) |
| Unanswerable questions correctly declined | 75% (3 of 4) | 75% (3 of 4) | 100% (4 of 4) |
| Citation precision | 92% | 88% | 96% |
| Retrieval recall@5 | 71% | 71% | 91% |
| Average latency per question | 2.6 s | 3.6 s | 7.7 s |
| Average tool rounds per question | 1.6 | 1.8 | 1.6 |
| Answers that needed the retry | 0 of 21 | 0 of 21 | 7 of 21 |
| Average tokens per question (in / out) | 3,745 in / 315 out | 3,840 in / 288 out | not recorded (local) |
| Average cost per question | $0.0005 ($0.01 in all) | $0.0211 ($0.44 in all) | none (local) |
| Search index for recall@5 | KeywordIndex (keyword search) | KeywordIndex (keyword search) | MemoryIndex (embedding search, nomic-embed-text) |
| Run on | 2026-12-11 | 2026-12-11 | 2026-12-11 |

Recall is measured on the index each provider actually searches with, so
the two figures compare the two search methods, not the chat models.
Cost appears only for runs given `--input-price` and `--output-price`.

## Misses

### Claude `claude-haiku-5-5`

| # | Question | Expected | Cited | Answer |
| --- | --- | --- | --- | --- |
| q07 | What happened last October? | m30 | m28, m29 | Last October (2025), you recorded two memories: on October 18, Nora took four steps across the living room toward Biscuit, and on October 25, you took Nora to the pumpkin patch at Miller's Farm for a hayride and cider donuts. |
| q20 | When did we get a cat? | (none) | m03 | I couldn't find any memory of getting a cat. The closest entry is "Adopted Biscuit" on 2020-02-08, but it describes a two-year-old beagle mix from the county shelter, not a cat. |

### Claude `claude-opus-5-5`

| # | Question | Expected | Cited | Answer |
| --- | --- | --- | --- | --- |
| q15 | When did we have a rough time with the dog? | m20 | (none) | I couldn't find that in your memories. |
| q20 | When did we get a cat? | (none) | m03 | I couldn't find any memory about getting a cat, so I don't know when that happened. The only pet adoption I found was Biscuit, a two-year-old beagle mix (a dog) you brought home from the county shelter on February 8, 2020. |

### Ollama `qwen2.5:7b`

None.
