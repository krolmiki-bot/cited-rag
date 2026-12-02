# Answer faithfulness and judge sanity check

`make faithfulness` uses the held-out test cases with hybrid+rerank. The gate
skips generation for insufficient evidence or explicitly inactive provisions.
For each generated claim, split into sentences and ask a model judge whether
only the cited excerpts entail that sentence; require a boolean JSON verdict.
The report includes sentence coverage, correct refusals (false premises
separately), false refusals, invalid generations and answer + judge cost.
Invalid judge output aborts the evaluation. Invalid generation is not counted
as correct refusal, and zero generated sentences means coverage is undefined.
The model judge is not an expert: it may share biases with the generator,
and sentence coverage does not measure completeness or legal correctness.

`make judge-check` compares the judge against ten manually assigned contrast
labels in [judge_check.md](judge_check.md), not expert-reviewed ground truth.
Both paid commands exit with a not-measured message and code zero without a key.
No real model answer or judgment was measured in this build; mocked responses
exercise the path. Paid reports are local, ignored JSON files in results/.

## Offline cost scenario

`make faithfulness-estimate` uses the actual local test retrieval and gate,
without constructing an API client. For each accepted question, assume one
generation returning three 180-character sentences, each citing all retrieved
excerpts, and three judge calls with 120-character explanations. This includes
accepted negative questions; actual generation could refuse them.

Estimate tokens by rounding UTF-8 JSON byte length / 3 upward, with 100 framing
tokens per call, including system instructions, serialized payload and judge
schema. Estimate output length from the assumed JSON answer/verdict, capped
by the actual per-call output settings. The character lengths and token
heuristic are assumptions, not tokenizer measurements or a guaranteed budget
ceiling; actual claim counts, wording, model tokenization and fees vary.

The local scenario after the parser correction (2026-12-02) returned 34 answer
calls and 102 judge calls, 139667 input and 21311 output tokens, $0.738666.
The configured standard uncached Claude Sonnet 4.6 rates are $3 per million
input and $15 per million output tokens, checked 2026-12-02 against the
[official pricing table](https://platform.claude.com/docs/en/about-claude/pricing).
Recheck prices before paid use. This estimate excludes the separate judge
sanity check, and does not assert measured faithfulness or real expenditure.
