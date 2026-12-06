# Ask your memories: evaluation results

Run on 2026-12-06 with chat model `qwen2.5:7b` and embedding model
`nomic-embed-text`, both served locally by Ollama: 21 questions over 30
synthetic memories, with "today" pinned to 2026-12-06.

## Summary

| Metric | Result |
| --- | --- |
| Retrieval recall@5 (embedding search alone) | 91% |
| Citation precision (cited memories that are expected) | 96% |
| Answerable questions answered with a correct citation | 100% |
| Unanswerable questions correctly declined | 100% |
| Average latency per question (model already loaded) | 7.8 s |

## By question type

| Type | Questions | Recall@5 | Citation precision | Correct | Avg latency |
| --- | --- | --- | --- | --- | --- |
| specific | 6 | 100% | 100% | 100% | 6.7 s |
| date_range | 6 | 75% | 92% | 100% | 6.5 s |
| vague | 5 | 100% | 100% | 100% | 8.4 s |
| unanswerable | 4 | – | – | 100% | 10.4 s |

## Every question

| # | Type | Question | Expected | Cited | OK | Tool rounds | Seconds | Answer |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| q01 | specific | When did we go to the beach? | m08 | m08 | yes | 1 + retry | 7.1 | We went to the beach for a long weekend in Cape May from July 17, 2021. |
| q02 | specific | When did we get married? | m09 | m09 | yes | 1 + retry | 6.6 | We got married on October 9, 2021. |
| q03 | specific | Where did we go on our honeymoon? | m10 | m10 | yes | 1 | 5.0 | We went to Lisbon, Portugal for our honeymoon. |
| q04 | specific | What is our dog's name and when did we get him? | m03 | m03 | yes | 2 | 7.5 | Our dog's name is Biscuit and we got him on February 8, 2020. |
| q05 | specific | How long did my first half marathon take? | m07 | m07 | yes | 2 | 7.4 | Your first half marathon took 2 hours and 11 minutes. |
| q06 | specific | When was our daughter born? | m24 | m24 | yes | 1 + retry | 7.0 | Our daughter was born on September 3, 2024. |
| q07 | date_range | What happened last October? | m30 | m30 | yes | 1 | 4.9 | Last October, you and your partner had a fifth wedding anniversary in Montreal. You spent the weekend there, enjoying bagels, the old town, and were surprised by a snowstorm. |
| q08 | date_range | What did we do in August 2023? | m19 | m19 | yes | 1 | 5.2 | In August 2023, you went on a road trip to Acadia National Park in Maine. You drove there, enjoyed the sunrise on Cadillac Mountain, and had lobster rolls in Bar Harbor. |
| q09 | date_range | What happened in 2020? | m03, m04, m05, m06 | m03, m04, m05, m06 | yes | 1 + retry | 10.6 | In 2020, you adopted Biscuit, a beagle mix, on February 8th. You also started making sourdough bread on April 19th, naming the starter Clint Yeastwood. There was a camping trip at Pine Lake on August 14th, and you got engaged on December 24th at the cabin. |
| q10 | date_range | Which memories are from November 2022? | m15, m16 | m15, m16 | yes | 1 | 6.8 | There are two memories from November 2022: 'Bought our house' on 2022-11-18 and 'First Thanksgiving hosting' on 2022-11-24. |
| q11 | date_range | What family memories do we have from 2025? | m27, m29 | m27, m28, m29 | yes | 1 | 6.7 | In 2025, we have memories of a week at the lake house with the grandparents on July 4th, Nora's first steps on October 18th, and a visit to the pumpkin patch on October 25th. |
| q12 | date_range | What happened on Christmas Day 2024? | m25 | m25 | yes | 1 | 4.6 | Nora's first Christmas was celebrated, and she was more interested in the wrapping paper than the presents. |
| q13 | vague | That time we looked at the stars? | m05 | m05 | yes | 2 | 7.4 | We went camping at Pine Lake in 2020, where we watched the Perseid meteor shower. |
| q14 | vague | What was that Italian place we like? | m14 | m14 | yes | 2 | 7.9 | The Italian place you like is Trattoria Bella. |
| q15 | vague | When did we have a rough time with the dog? | m20 | m20 | yes | 2 | 7.9 | We had a rough time with the dog in September 2023 when Biscuit had knee surgery and had to wear a cone for two weeks. |
| q16 | vague | Did I ever bake anything? | m04 | m04 | yes | 2 | 8.2 | Yes, you baked a loaf of sourdough bread in 2020 during the lockdown, which you named the starter 'Clint Yeastwood'. |
| q17 | vague | How has my career gone? | m12, m26 | m26, m12 | yes | 2 | 10.6 | Based on the memories, your career has been progressing well. You started as a data analyst at Northwind Logistics in March 2022 and were promoted to senior analyst in March 2025 after three years on the team. |
| q18 | unanswerable | When did we go to Japan? | (none) | (none) | yes | 2 + retry | 9.0 | I couldn't find that in your memories. |
| q19 | unanswerable | What is my sister's name? | (none) | (none) | yes | 2 + retry | 9.8 | I couldn't find that in your memories. |
| q20 | unanswerable | When did we get a cat? | (none) | (none) | yes | 4 | 13.9 | I couldn't find that in your memories. |
| q21 | unanswerable | What did we do on New Year's Eve 2023? | (none) | (none) | yes | 2 + retry | 8.8 | I couldn't find that in your memories. |

## How to read this

- **Recall@5** is measured on the embedding search alone: the share of
  expected memories among the top 5 results for the raw question.
  Date questions score low here by design; the model answers those with
  the `list_memories` tool instead.
- **Citation precision** counts, over answerable questions, how many of
  the cited memories are ones the question expects.
- A question is **OK** when at least one expected memory is cited, or,
  for an unanswerable question, when nothing is cited and the answer is
  the fixed not-found sentence.
