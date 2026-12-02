# Test split ablation

| Variant | Hit@5 | MRR@10 | Questions (in scope / total) | s/question |
|---|---:|---:|---:|---:|
| bm25 | 78.12% | 0.6047 | 32 / 40 | 0.000 |
| dense | 78.12% | 0.7540 | 32 / 40 | 0.011 |
| hybrid | 87.50% | 0.7682 | 32 / 40 | 0.009 |
| hybrid+rerank | 90.62% | 0.8516 | 32 / 40 | 0.298 |

| Variant | Correct refusals (out of scope / false premise / repealed) | False refusals (in scope) |
|---|---:|---:|
| bm25 | 0.00% (8 cases) | 0.00% (32 cases) |
| dense | 25.00% (8 cases) | 0.00% (32 cases) |
| hybrid | 0.00% (8 cases) | 0.00% (32 cases) |
| hybrid+rerank | 12.50% (8 cases) | 0.00% (32 cases) |

Elapsed: 15.75 s (includes loading and index check/build).
