# Ask your memories: Ollama and Claude compared

The same questions over the same synthetic memories, through the same
tool loop and citation checks. Built by `python evals/run_evals.py
--compare` from the `results-*.md` files beside this one.

| Metric | Ollama `qwen2.5:7b` |
| --- | --- |
| Answerable questions answered with a correct citation | 100% (17 of 17) |
| Unanswerable questions correctly declined | 100% (4 of 4) |
| Citation precision | 96% |
| Retrieval recall@5 | 91% |
| Average latency per question | 7.7 s |
| Average tool rounds per question | 1.6 |
| Answers that needed the retry | 7 of 21 |
| Average tokens per question (in / out) | not recorded (local) |
| Average cost per question | none (local) |
| Search index for recall@5 | MemoryIndex (embedding search, nomic-embed-text) |
| Run on | 2026-12-11 |

Recall is measured on the index each provider actually searches with, so
the two figures compare the two search methods, not the chat models.
Cost appears only for runs given `--input-price` and `--output-price`.

## Misses

### Ollama `qwen2.5:7b`

None.
