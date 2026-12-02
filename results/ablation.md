# Test split ablation

| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |
|---|---:|---:|---:|---:|
| bm25 | 78.12% | 0.6047 | 32 / 40 | 0.000 |
| dense | 78.12% | 0.7540 | 32 / 40 | 0.006 |
| hybrid | 87.50% | 0.7682 | 32 / 40 | 0.007 |
| hybrid+rerank | 90.62% | 0.8516 | 32 / 40 | 0.241 |

| Split | Variant | Correct refusals | False refusals |
|---|---|---:|---:|
| test | bm25 | 5/8 | 2/32 |
| test | bm25: out_of_scope | 2/2 | — |
| test | bm25: repealed | 3/3 | — |
| test | bm25: false_premise | 0/3 | — |
| test | dense | 5/8 | 3/32 |
| test | dense: out_of_scope | 2/2 | — |
| test | dense: repealed | 3/3 | — |
| test | dense: false_premise | 0/3 | — |
| test | hybrid | 5/8 | 4/32 |
| test | hybrid: out_of_scope | 2/2 | — |
| test | hybrid: repealed | 3/3 | — |
| test | hybrid: false_premise | 0/3 | — |
| test | hybrid+rerank | 5/8 | 1/32 |
| test | hybrid+rerank: out_of_scope | 2/2 | — |
| test | hybrid+rerank: repealed | 3/3 | — |
| test | hybrid+rerank: false_premise | 0/3 | — |
| dev | bm25 | 9/20 | 0/26 |
| dev | bm25: out_of_scope | 5/15 | — |
| dev | bm25: repealed | 4/4 | — |
| dev | bm25: false_premise | 0/1 | — |
| dev | dense | 19/20 | 1/26 |
| dev | dense: out_of_scope | 15/15 | — |
| dev | dense: repealed | 4/4 | — |
| dev | dense: false_premise | 0/1 | — |
| dev | hybrid | 19/20 | 1/26 |
| dev | hybrid: out_of_scope | 15/15 | — |
| dev | hybrid: repealed | 4/4 | — |
| dev | hybrid: false_premise | 0/1 | — |
| dev | hybrid+rerank | 18/20 | 1/26 |
| dev | hybrid+rerank: out_of_scope | 14/15 | — |
| dev | hybrid+rerank: repealed | 4/4 | — |
| dev | hybrid+rerank: false_premise | 0/1 | — |

Dev was used for calibration, not independent validation.
Elapsed: 24.48 s (both splits, includes loading and index check/build).
