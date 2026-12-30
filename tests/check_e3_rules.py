"""Self-check for stage E3: rules in code and evaluation against the ground truth.

Start: uv run python tests/check_e3_rules.py
No LLM call. Uses hand-made outputs (invented content), the guardrail catalogue
from data/input/ and, for checks 8 and 9, data/ground_truth/gruppe_A.csv.
"""

import sys

from mas_assess.evaluate import evaluate_case, load_ground_truth
from mas_assess.rules import case_metrics, guardrail_states, load_catalog, principle_states

CATALOG = load_catalog()
GROUND_TRUTH = load_ground_truth()


def finding(constraint_id, state="fulfilled", relation=None, severity=None, reason=None,
            change_id="default"):
    """One hand-made finding; violated findings default to 'design violation' and change D1."""
    if state == "violated" and reason is None:
        reason = "design violation"
    if change_id == "default":
        change_id = "D1" if state == "violated" else None
    return {
        "guardrail_id": constraint_id.split("/")[0], "constraint_id": constraint_id,
        "stage": "target", "state": state, "reason": reason, "relation": relation,
        "change_id": change_id, "severity": severity,
        "evidence": {"source": "text", "location": "Target", "type": "explicit", "quote": "x"},
        "justification": "Invented for the self-check.",
    }


# fixed group, all fulfilled
FIXED = [
    finding(c) for c in [
        "G-CAP.01/C1", "G-CAP.01/C2", "G-CAP.01/C3", "G-CAP.03/C1",
        "G-EVO.04/C1", "G-OPE.01/C1",
    ]
]


def output(*extra, label="Approval"):
    return {"changes": [{"id": "D1", "stage": "target", "element": "component", "kind": "new",
                         "name": "Example Service", "evidence": "Target"}],
            "findings": FIXED + list(extra), "hints": [], "label": label,
            "label_justification": "Invented."}


def check(description, condition, detail=""):
    print(f"{'ok    ' if condition else 'FALSCH'} {description}{'  (' + detail + ')' if detail else ''}")
    return condition


def main():
    results = []

    m = case_metrics(output(), CATALOG)
    results.append(check("1 alle erfüllt -> Approval", m["rule_label"] == "Approval",
                         m["rule_label"]))

    m = case_metrics(output(finding("G-OPE.04/C1", "violated", "newly violated", "Major"),
                            label="Conditional Approval"), CATALOG)
    results.append(check("2 SHALL verletzt (newly) -> Conditional Approval",
                         m["rule_label"] == "Conditional Approval" and m["labels_match"],
                         m["rule_label"]))

    m = case_metrics(output(finding("G-TRU.02/C5", "violated", "newly violated", "Minor")),
                     CATALOG)
    state = m["guardrails"]["G-TRU.02"]["state"]
    results.append(check("3 nur SHOULD verletzt -> Approval, fulfilled_with_minor, 1 Minor",
                         m["rule_label"] == "Approval" and state == "fulfilled_with_minor"
                         and m["relevant_minor"] == 1,
                         f"{m['rule_label']}, {state}, Minor {m['relevant_minor']}"))

    m = case_metrics(output(finding("G-OPE.04/C1", "violated", "newly violated", "Blocker"),
                            label="Rejected"), CATALOG)
    results.append(check("4 Blocker newly violated -> Rejected", m["rule_label"] == "Rejected",
                         m["rule_label"]))

    m = case_metrics(output(finding("G-OPE.04/C1", "violated", "persisting and not touched",
                                    "Blocker")), CATALOG)
    results.append(check("5 Blocker persisting and not touched -> kein Rejected",
                         m["rule_label"] == "Approval" and m["relevant_blocker"] == 0,
                         m["rule_label"]))

    m = case_metrics(output(finding("G-OPE.04/C9", "violated", "newly violated", "Major")),
                     CATALOG)
    results.append(check("6 unbekannte Constraint-ID -> ID-Fehler",
                         len(m["id_errors"]) == 1 and "C9" in m["id_errors"][0],
                         "; ".join(m["id_errors"])))

    m = case_metrics(output(finding("G-TRU.02/C5", "violated", "newly violated", "Major")),
                     CATALOG)
    deviation = m["severity_deviations"][0] if m["severity_deviations"] else {}
    results.append(check("7 Major bei SHOULD -> Abweichung gezählt, Regel Minor",
                         m["severity_deviation_count"] == 1
                         and deviation.get("rule_severity") == "Minor"
                         and m["relevant_minor"] == 1 and m["relevant_major"] == 0,
                         f"Abweichungen {m['severity_deviation_count']}, {deviation}"))

    e = evaluate_case(output(finding("G-OPE.04/C1", "violated", "newly violated", "Major"),
                             finding("G-PLA.03/C1", "violated", "newly violated", "Major")),
                      GROUND_TRUTH["m-a1-v04"], CATALOG)
    results.append(check("8 m-a1-v04: TP 1, FP 1, FN 0, Recall 1.0, Precision 0.5",
                         (e["tp"], e["fp"], e["fn"], e["recall"], e["precision"])
                         == (1, 1, 0, 1.0, 0.5),
                         f"TP {e['tp']} FP {e['fp']} FN {e['fn']} R {e['recall']} "
                         f"P {e['precision']} F1 {e['f1']}"))

    e = evaluate_case(output(), GROUND_TRUTH["m-a1-base"], CATALOG)
    results.append(check("9 m-a1-base ohne Befunde: Recall null, Precision null, Label richtig",
                         e["recall"] is None and e["precision"] is None
                         and e["label_binary_correct"],
                         f"R {e['recall']} P {e['precision']} Label {e['rule_label_binary']}"))

    states = guardrail_states(output(
        finding("G-TRU.05/C4", "violated", "newly violated", "Major"),
        finding("G-TRU.02/C5", "violated", "newly violated", "Minor")), CATALOG)
    principle = principle_states(states)["p-tru"]
    results.append(check("10 Principle: Guardrail Major + Guardrail Minor -> Principle Major",
                         principle["state"] == "violated" and principle["severity"] == "Major",
                         f"{principle['state']} {principle['severity']}, "
                         f"Erfüllungsgrad {principle['fulfilment_degree']}"))

    failed = results.count(False)
    print(f"\n{len(results) - failed} von {len(results)} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
