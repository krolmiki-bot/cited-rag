# Test split ablation

| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |
|---|---:|---:|---:|---:|
| bm25 | 78.12% | 0.6047 | 32 / 40 | 0.001 |
| dense | 78.12% | 0.7540 | 32 / 40 | 0.007 |
| hybrid | 87.50% | 0.7682 | 32 / 40 | 0.007 |
| hybrid+rerank | 90.62% | 0.8516 | 32 / 40 | 1.393 |

| Split | Variant | Correct refusals before → after | False refusals before → after |
|---|---|---:|---:|
| test | bm25 | 0/8 → 5/8 | 0/32 → 2/32 |
| test | bm25: out_of_scope | 0/2 → 2/2 | — |
| test | bm25: repealed | 0/3 → 3/3 | — |
| test | bm25: false_premise | 0/3 → 0/3 | — |
| test | dense | 2/8 → 5/8 | 0/32 → 3/32 |
| test | dense: out_of_scope | 2/2 → 2/2 | — |
| test | dense: repealed | 0/3 → 3/3 | — |
| test | dense: false_premise | 0/3 → 0/3 | — |
| test | hybrid | 0/8 → 5/8 | 0/32 → 4/32 |
| test | hybrid: out_of_scope | 0/2 → 2/2 | — |
| test | hybrid: repealed | 0/3 → 3/3 | — |
| test | hybrid: false_premise | 0/3 → 0/3 | — |
| test | hybrid+rerank | 1/8 → 5/8 | 0/32 → 1/32 |
| test | hybrid+rerank: out_of_scope | 1/2 → 2/2 | — |
| test | hybrid+rerank: repealed | 0/3 → 3/3 | — |
| test | hybrid+rerank: false_premise | 0/3 → 0/3 | — |
| dev | bm25 | 1/20 → 9/20 | 0/26 → 0/26 |
| dev | bm25: out_of_scope | 1/15 → 5/15 | — |
| dev | bm25: repealed | 0/4 → 4/4 | — |
| dev | bm25: false_premise | 0/1 → 0/1 | — |
| dev | dense | 8/20 → 19/20 | 0/26 → 1/26 |
| dev | dense: out_of_scope | 8/15 → 15/15 | — |
| dev | dense: repealed | 0/4 → 4/4 | — |
| dev | dense: false_premise | 0/1 → 0/1 | — |
| dev | hybrid | 1/20 → 19/20 | 0/26 → 1/26 |
| dev | hybrid: out_of_scope | 1/15 → 15/15 | — |
| dev | hybrid: repealed | 0/4 → 4/4 | — |
| dev | hybrid: false_premise | 0/1 → 0/1 | — |
| dev | hybrid+rerank | 4/20 → 18/20 | 0/26 → 1/26 |
| dev | hybrid+rerank: out_of_scope | 4/15 → 14/15 | — |
| dev | hybrid+rerank: repealed | 0/4 → 4/4 | — |
| dev | hybrid+rerank: false_premise | 0/1 → 0/1 | — |

Dev was used for calibration, not independent validation. Before = Stage A gate.
Elapsed: 129.83 s (both splits, includes loading and index check/build).
