# Stage B2 calibration protocol

Before running calibration: use only dev cases. Fit a separate gate for each
retrieval variant by maximizing the count of correct refusals subject to a
false-refusal rate of at most 10% on in-scope dev questions. The explicit
inactive-provision check is fixed and applied before score gates.

Use maximum raw BM25 for bm25, maximum cosine for dense, and maximum
cross-encoder score for hybrid+rerank, on the first five candidates.
For hybrid, consider both AND and OR combinations of maximum BM25 and
maximum cosine. Candidate cutoffs are observed dev scores (rounded down to
six decimals) plus a cutoff above each maximum and a permissive cutoff.
Break ties by fewer false refusals, then lexicographically by gate and
thresholds. No adjustments based on test results. Scores are not probabilities.
