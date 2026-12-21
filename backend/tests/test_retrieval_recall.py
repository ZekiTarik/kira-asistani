"""Offline retrieval measurement (Experiment 15): where the expected articles rank for each clause."""
from experiments.retrieval_recall import best_rank, recall_at


def test_best_rank_is_the_position_of_the_first_expected_article():
    ranking = [352, 315, 341, 316, 354]
    assert best_rank(ranking, [341, 354]) == 3  # positions start at 1
    assert best_rank(ranking, [301]) is None  # not ranked at all


def test_recall_counts_clauses_whose_expected_article_is_within_k():
    ranks = [1, 3, 6, None]
    assert recall_at(ranks, 5) == 2
    assert recall_at(ranks, 7) == 3