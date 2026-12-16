"""
Checks the evaluation contracts without any API call: every contract is split into exactly
the clause ids that carry labels, passes the rental-contract check, and only names real articles.
A labelling mistake here would silently distort every accuracy number in EXPERIMENTS.md.
"""
import json
import re

import pytest

from app.contract import looks_like_commercial_lease, looks_like_rental_contract, split_into_clauses
from app.gemini_client import BACKEND_DIR
from app.masking import mask_personal_data
from experiments.suggestions import check_suggestion

EVAL_DIR = BACKEND_DIR / "data" / "eval"
CONTRACTS = json.loads((EVAL_DIR / "contracts.json").read_text(encoding="utf-8"))
ARTICLE_NUMBERS = {
    a["article_no"] for a in json.loads((BACKEND_DIR / "data" / "tbk_rental_articles.json").read_text(encoding="utf-8"))
}
LABELS = {"risky", "compliant", "out_of_scope", "ambiguous"}


@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda c: c["name"])
def test_contract_splits_into_the_labelled_clauses(contract):
    clauses = split_into_clauses(mask_personal_data(contract["text"]))
    assert [c["clause_id"] for c in clauses] == [c["clause_id"] for c in contract["clauses"]]


@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda c: c["name"])
def test_labels_are_valid(contract):
    assert looks_like_rental_contract(contract["text"])
    for clause in contract["clauses"]:
        assert clause["risk_label"] in LABELS, clause["clause_id"]
        assert set(clause["expected_articles"]) <= ARTICLE_NUMBERS, clause["clause_id"]
        assert clause["reason"], clause["clause_id"]
        # Out-of-scope clauses have no article; every other label needs at least one.
        assert bool(clause["expected_articles"]) == (clause["risk_label"] != "out_of_scope"), clause["clause_id"]




@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda c: c["name"])
def test_every_risky_clause_has_suggestion_checks(contract):
    for clause in contract["clauses"]:
        checks = clause.get("suggestion_checks")
        if clause["risk_label"] != "risky":
            assert checks is None, clause["clause_id"]
            continue
        assert checks and (checks["requires"] or checks["forbids"]), clause["clause_id"]
        for pattern in [p for group in checks["requires"] for p in group] + checks["forbids"]:
            re.compile(pattern)  # a broken pattern would silently never match


def test_suggestion_check_reads_turkish_text():
    checks = {"requires": [["üç ay", "3 ay"], ["banka"]], "forbids": ["nakit"]}
    good = "Kiracı, en fazla ÜÇ AYLIK kira bedelini bankada vadeli hesaba yatırır."
    bad = "Kiracı, en fazla üç aylık kira bedelini nakit olarak öder."

    assert check_suggestion(good, checks) == []
    assert check_suggestion(bad, checks) == ["missing: banka", "keeps: nakit"]
    assert check_suggestion(None, checks) == ["missing: üç ay / 3 ay", "missing: banka"]




def test_removing_a_clause_passes_only_where_allowed():
    removal = "Bu madde sözleşmeden çıkarılmalıdır."
    assert check_suggestion(removal, {"requires": [["takas"]], "forbids": [], "removal_ok": True}) == []
    assert check_suggestion(removal, {"requires": [["banka"]], "forbids": [], "removal_ok": False}) == [
        "missing: banka"
    ]



@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda c: c["name"])
def test_residential_contract_is_not_taken_for_a_commercial_lease(contract):
    assert not looks_like_commercial_lease(contract["text"])