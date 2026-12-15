"""Experiment 10: how a clause's labels across repeated runs are classified."""
from experiments.consistency import classify_labels


def test_same_label_in_every_run_is_stable():
    assert classify_labels(["red", "red", "red"]) == "stable"


def test_red_and_yellow_is_a_severity_change():
    # Both warn the user, so the clause is still flagged: the least harmful change.
    assert classify_labels(["red", "yellow", "red"]) == "severity"


def test_flagged_in_one_run_and_not_in_another_is_a_detection_change():
    # The harmful kind: one run warns about the clause, another says it is fine.
    assert classify_labels(["yellow", "green", "yellow"]) == "detection"
    assert classify_labels(["red", "out_of_scope", "red"]) == "detection"


def test_green_and_out_of_scope_is_a_scope_change():
    assert classify_labels(["green", "out_of_scope", "green"]) == "scope"