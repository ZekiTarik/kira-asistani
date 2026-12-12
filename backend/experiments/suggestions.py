"""
Checks a suggested wording against the conditions written in the evaluation data
(data/eval/contracts.json, "suggestion_checks" of every risky clause):

  "requires": groups of patterns; each group needs at least one match ("üç ay" or "3 ay")
  "forbids":  patterns that must not appear, because they keep the unlawful part ("nakit")
  "removal_ok": true if deleting the clause is a lawful fix on its own (the law then applies), so "Bu madde sözleşmeden çıkarılmalıdır." passes; false where the clause has a lawful core worth rewriting (a deposit, a rent increase rule)

Patterns are regular expressions matched on Turkish-lowercased text. Keyword checks cannot
understand negation ("nakit ödenmez" fails a "nakit" ban), so every failure is printed for review.
"""
import re


REMOVAL = "bu madde sözleşmeden çıkarılmalıdır"

def turkish_lower(text):
    # Python's lower() turns "İ" into "i" + a combining dot and "I" into "i" instead of "ı".
    return text.replace("İ", "i").replace("I", "ı").lower()


def check_suggestion(suggestion, checks):
    """Returns the list of failed conditions; an empty list means the suggestion passes."""
    text = turkish_lower(suggestion or "")
    if checks.get("removal_ok") and text.strip().rstrip(".") == REMOVAL:
        return []
    failures = []
    for group in checks.get("requires", []):
        if not any(re.search(pattern, text) for pattern in group):
            failures.append("missing: " + " / ".join(group))
    for pattern in checks.get("forbids", []):
        if re.search(pattern, text):
            failures.append("keeps: " + pattern)
    return failures