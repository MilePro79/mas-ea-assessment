"""Self-check for stages E2/E3a: the output validation with hand-made example answers.

Start: uv run python tests/check_e2_validate.py
No LLM call, no data from data/ or results/.
"""

import copy
import json
import sys

from mas_assess.rules import FIXED_GROUP, load_catalog
from mas_assess.validate import validate_response

CATALOG = load_catalog()


def full_screening(touched=FIXED_GROUP):
    """Invented screening (E5b round 2): one entry per guardrail of the catalogue, in its order."""
    return [{"guardrail_id": guardrail_id, "touched": guardrail_id in touched,
             "reason": "invented for the check"} for guardrail_id in CATALOG]


VALID = {
    "changes": [
        {"id": "D1", "stage": "target", "element": "component", "kind": "new",
         "name": "Example Service", "evidence": "Target State Description"}
    ],
    "screening": full_screening(),
    "findings": [
        {"guardrail_id": "G-CAP.01", "constraint_id": "G-CAP.01/C1", "stage": "target",
         "state": "fulfilled", "reason": None, "relation": None, "change_id": None,
         "severity": None,
         "evidence": {"source": "text", "location": "Target", "type": "explicit",
                      "quote": "The service reuses the existing platform."},
         "justification": "Stated."},
        {"guardrail_id": "G-EVO.04", "constraint_id": "G-EVO.04/C2", "stage": "target",
         "state": "violated", "reason": "missing evidence", "relation": "newly violated",
         "change_id": "D1", "severity": "Major",
         "evidence": {"source": "text", "location": "Target", "type": "derived",
                      "quote": None},
         "justification": "No decision record."},
    ],
    "hints": [{"trigger": "T1", "evidence": "Section X"}],
    "label": "Conditional Approval",
    "label_justification": "One Major finding.",
}


def broken(change):
    """Return a copy of VALID with one change applied."""
    data = copy.deepcopy(VALID)
    change(data)
    return json.dumps(data)


# (description, answer text, expected: True = valid)
CASES = [
    ("gültige Antwort", json.dumps(VALID), True),
    ("erfüllt mit relation 'resolved'",
     broken(lambda d: d["findings"][0].update(relation="resolved")), True),
    ("Code-Zaun um das JSON", "```json\n" + json.dumps(VALID) + "\n```", False),
    ("Pflichtfeld label fehlt", broken(lambda d: d.pop("label")), False),
    ("unbekanntes Label", broken(lambda d: d.update(label="Approved")), False),
    ("zusätzliches Feld", broken(lambda d: d.update(comment="x")), False),
    ("verletzt ohne severity",
     broken(lambda d: d["findings"][1].update(severity=None)), False),
    ("verletzt mit relation 'resolved'",
     broken(lambda d: d["findings"][1].update(relation="resolved")), False),
    ("erfüllt mit reason",
     broken(lambda d: d["findings"][0].update(reason="design violation")), False),
    ("falsches Constraint-Format",
     broken(lambda d: d["findings"][0].update(constraint_id="G-CAP.01-C1")), False),
    ("findings leer", broken(lambda d: d.update(findings=[])), False),
    ("falscher Trigger", broken(lambda d: d["hints"][0].update(trigger="T4")), False),
    # E3a, decision D28: quote rules
    ("erfüllt ohne Zitat (E3a)",
     broken(lambda d: d["findings"][0]["evidence"].update(quote=None)), False),
    ("missing evidence mit Zitat (E3a)",
     broken(lambda d: d["findings"][1]["evidence"].update(quote="Some text.")), False),
    ("design violation ohne Zitat (E3a)",
     broken(lambda d: d["findings"][1].update(reason="design violation")), False),
    ("design violation mit Zitat (E3a)",
     broken(lambda d: (d["findings"][1].update(reason="design violation"),
                       d["findings"][1]["evidence"].update(quote="Some text."))), True),
    ("Zitat fehlt ganz (E3a)",
     broken(lambda d: d["findings"][0]["evidence"].pop("quote")), False),
    # E5b round 2: screening
    ("screening fehlt (E5b)", broken(lambda d: d.pop("screening")), False),
    ("screening mit 56 statt 57 Einträgen (E5b)",
     broken(lambda d: d["screening"].pop()), False),
    ("screening: eine Guardrail doppelt, eine fehlt (E5b)",
     broken(lambda d: d["screening"][-1].update(guardrail_id=d["screening"][0]["guardrail_id"])),
     False),
    ("screening: touched nicht boolesch (E5b)",
     broken(lambda d: d["screening"][0].update(touched="yes")), False),
    ("screening: reason leer (E5b)",
     broken(lambda d: d["screening"][0].update(reason="")), False),
    # E5b round 3: change_id
    ("change_id fehlt (E5b R3)", broken(lambda d: d["findings"][1].pop("change_id")), False),
    ("change_id falsches Format (E5b R3)",
     broken(lambda d: d["findings"][1].update(change_id="Change 1")), False),
    ("change_id nicht in changes (E5b R3)",
     broken(lambda d: d["findings"][1].update(change_id="D9")), False),
    ("missing evidence mit change_id null (E5b R3)",
     broken(lambda d: d["findings"][1].update(change_id=None)), True),
]


def main():
    failed = 0
    for description, text, expected_valid in CASES:
        _, errors = validate_response(text)
        ok = (not errors) == expected_valid
        failed += not ok
        detail = "" if expected_valid else f"  ({errors[0]})" if errors else "  (kein Fehler erkannt!)"
        print(f"{'ok    ' if ok else 'FALSCH'} {description}{detail}")
    print(f"\n{len(CASES) - failed} von {len(CASES)} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
