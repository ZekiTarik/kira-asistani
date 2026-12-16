"""The evaluation scoreboard: labels and, since Experiment 13, the articles a clause is grounded in."""
from experiments.common import Scoreboard


def test_counts_clauses_that_cite_an_expected_article():
    board = Scoreboard()
    board.score("risky", "red", expected_articles=[342], cited=[342, 344])
    board.score("risky", "red", expected_articles=[354], cited=[315, 316])
    board.score("compliant", "green", expected_articles=[], cited=[316])  # no expected article: not counted
    board.score("ambiguous", "yellow", expected_articles=[342], cited=[342])  # ambiguous: not scored at all
    assert board.grounding == [1, 2]  # [cites an expected article, clauses counted]


def test_labels_can_still_be_scored_without_articles():
    board = Scoreboard()
    assert board.score("risky", "red") == "✓"
    assert board.score("compliant", "red") == "✗"
    assert board.grounding == [0, 0]