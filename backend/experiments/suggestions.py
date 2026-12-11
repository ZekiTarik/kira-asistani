"""
Checks a suggested wording against the conditions written in the evaluation data
(data/eval/contracts.json, "suggestion_checks" of every risky clause):

  "requires": groups of patterns; each group needs at least one match ("üç ay" or "3 ay")
  "forbids":  patterns that must not appear, because they keep the unlawful part ("nakit")

Patterns are regular expressions matched on Turkish-lowercased text. Keyword checks cannot
understand negation ("nakit ödenmez" fails a "nakit" ban), so every failure is printed for review.
"""
import re


def turkish_lower(text):
    # Python's lower() turns "İ" into "i" + a combining dot and "I" into "i" instead of "ı".
    return text.replace("İ", "i").replace("I", "ı").lower()


def check_suggestion(suggestion, checks):
    """Returns the list of failed conditions; an empty list means the suggestion passes."""
    text = turkish_lower(suggestion or "")
    failures = []
    for group in checks.get("requires", []):
        if not any(re.search(pattern, text) for pattern in group):
            failures.append("missing: " + " / ".join(group))
    for pattern in checks.get("forbids", []):
        if re.search(pattern, text):
            failures.append("keeps: " + pattern)
    return failures