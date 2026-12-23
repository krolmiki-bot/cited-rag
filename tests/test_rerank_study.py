"""The reranking study orders candidates the way its documentation says."""
from cited_rag.retrieve import Hit
from scripts.rerank_study import order


def pool():
    return [Hit(i, "Act", str(i), None, None, "text", 1 / i) for i in range(1, 5)]


def ids(hits):
    return [h.fragment_id for h in hits]


def test_zero_weight_keeps_the_cross_encoder_order_and_leaves_the_tail():
    assert ids(order(pool(), [0.1, 0.3, 0.2, 9.0], 3, 0)) == [2, 3, 1, 4]


def test_a_large_weight_returns_to_the_search_order():
    assert ids(order(pool(), [0.1, 0.3, 0.2, 0.0], 4, 1000)) == [1, 2, 3, 4]
