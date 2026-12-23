# Why the reranker lowers three answers, and why it stays

Measured 2026-12-23 on an Apple Silicon laptop, CPU, offline.

## Rule, fixed before the run

A change replaces the current setting only if, on dev (26 in-scope and 20 refusal questions):

1. Hit@5 does not fall and MRR@10 rises;
2. more questions improve than get worse, and the lower end of the 90% bootstrap interval of the MRR change is above 0;
3. false refusals do not rise and correct refusals do not fall.

Test was run once, after the choice, and could not change it.

## Dev results

Command: `make rerank-study`.

| Variant | Hit@5 | MRR@10 | Better / worse | 90% interval of the change | Correct / false refusals |
|---|---:|---:|---:|---:|---:|
| Current: reranker orders 20 candidates | 88.46% | 0.8205 | | | 18/20, 1/26 |
| Blend with search rank, weight 0.25 | 88.46% | 0.8077 | 1 / 1 | -0.051 to 0.013 | 18/20, 1/26 |
| Blend, weight 0.5 | 88.46% | 0.8077 | 1 / 2 | -0.077 to 0.051 | 18/20, 1/26 |
| Blend, weight 1 | 88.46% | 0.8013 | 2 / 3 | -0.103 to 0.064 | 18/20, 1/26 |
| Act title and article number added to the text | 88.46% | 0.8397 | 1 / 1 | -0.013 to 0.071 | 18/20, 2/26 |
| 10 candidates | 88.46% | 0.8269 | 1 / 0 | 0.000 to 0.019 | 18/20, 1/26 |
| 30 candidates | 88.46% | 0.8109 | 0 / 1 | -0.029 to 0.000 | 18/20, 1/26 |

No variant passes. The two with a higher MRR gain from one question (q80). Adding the title also wrongly refuses one more question (its threshold was refitted on dev) and moves q83 further down. The blend that repairs q83 makes three other questions worse.

## What happens in the three questions

| Question | Rank before → after | What the reranker put first | Score gap to the right provision |
|---|---|---|---:|
| q83 (dev): may the board of an owners' association handle routine matters alone? | 1 → 2 | A provision on a one-person board in the Cooperative Law: the same words, a different act and entity | 0.23 |
| q06 (test): what happens to a shortfall of fees for a building after year end? | 2 → 6 | A provision on overdue fees deducted from a housing contribution. The right one says "difference between costs and revenue", not "shortfall" | 0.63 |
| q09 (test): is an oral agreement enough when ordering a flat to be built? | 1 → 4 | Three provisions on the same tenancy right. One also requires a written form, but for a different contract | 0.32 |

In these three cases the question paraphrases the act, and the reranker put first a passage that shares its words or topic. This is an observation from three cases, not a tested cause: most paraphrased questions were not moved down. The gaps are small, and in q06 all ten scores are low (-3.1 to -4.3), so the evidence gate refuses the question.

**Possible underlying reason, not tested:** the [model card](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) lists 14 training languages, and Polish is not one of them. The authors report good results in other languages. Testing this needs another reranker, and a larger labelled Polish set than 26 dev questions to tell a real gain from chance.

## Test, one run

Current setting: Hit@5 90.62%, MRR@10 0.8516, 5/8 correct and 1/32 false refusals, the same as the stored result. Reproduce the details with
`.venv/bin/python scripts/rerank_study.py test --variant A --show q06 q09`.
