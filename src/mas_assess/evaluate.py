"""Evaluation against the ground truth (stage E3; assessment criteria v1.5, section 6.3).

Evaluation code only: this module reads data/ground_truth/. The agent code
(loader.py, run_v1.py) never imports it.

Main level A "case x guardrail": TP, FP, FN, recall, precision, F1 per case.
Level B (partial credit) is reported in addition; the main value stays level A.
Since E5b round 3, additional notes (missing evidence without change_id) count
neither on level A nor on level B; they are listed separately.
"""

import csv

from mas_assess.loader import PROJECT_ROOT
from mas_assess.rules import additional_note, id_error, relevant, rule_label

GROUND_TRUTH_DIR = PROJECT_ROOT / "data" / "ground_truth"


def load_ground_truth():
    """All rows of all CSV files in data/ground_truth/, keyed by mockup_id."""
    rows = {}
    for path in sorted(GROUND_TRUTH_DIR.glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                if row["mockup_id"] in rows:
                    raise ValueError(f"mockup_id twice in the ground truth: {row['mockup_id']}")
                rows[row["mockup_id"]] = row
    return rows


def expected_constraints(gt_row):
    """Expected violated constraints: the row's constraint plus the residual findings (rule R13)."""
    constraints = [gt_row["constraint"]] if gt_row["constraint"] else []
    residual = [c.strip() for c in gt_row["restbefunde"].split(";") if c.strip()]
    return constraints + residual


def ratio(numerator, denominator):
    """Share, or None (not 0) if the denominator is 0."""
    return round(numerator / denominator, 3) if denominator else None


def f1(recall, precision):
    if recall is None or precision is None or recall + precision == 0:
        return None
    return round(2 * recall * precision / (recall + precision), 3)


def partial_credit(expected, reported_findings, catalog):
    """Level B: best match per expected constraint.

    exact constraint = 1, same guardrail other constraint = 0.5, same principle = 0.25.
    """
    scores = []
    for constraint in expected:
        guardrail = constraint.split("/")[0]
        principle = catalog[guardrail]["principle"] if guardrail in catalog else None
        best = 0.0
        for finding in reported_findings:
            if finding["constraint_id"] == constraint:
                best = max(best, 1.0)
            elif finding["guardrail_id"] == guardrail:
                best = max(best, 0.5)
            elif catalog.get(finding["guardrail_id"], {}).get("principle") == principle:
                best = max(best, 0.25)
        scores.append({"constraint": constraint, "score": best})
    return scores


def evaluate_case(output, gt_row, catalog):
    """Compare one model output with one ground-truth row."""
    expected_constraint_ids = expected_constraints(gt_row)
    expected = {c.split("/")[0] for c in expected_constraint_ids}

    # Level A, "reported": a guardrail with at least one relevant finding (known IDs)
    # of rule severity Blocker or Major, or Minor from a SHOULD constraint. A Minor
    # from missing evidence without change_id (additional note) counts neither as
    # hit nor as false alarm; it is listed separately (decision of the author, 30.12.2026).
    known = [f for f in output["findings"] if relevant(f) and not id_error(f, catalog)]
    reported = {f["guardrail_id"] for f in known if not additional_note(f, catalog)}
    notes = sorted({f["constraint_id"] for f in known if additional_note(f, catalog)})

    tp, fp, fn = len(expected & reported), len(reported - expected), len(expected - reported)
    recall, precision = ratio(tp, tp + fn), ratio(tp, tp + fp)

    # Level B: same rule as level A, additional notes give no partial credit
    # (decision of the author, 30.12.2026)
    reported_findings = [f for f in output["findings"]
                         if relevant(f) and not additional_note(f, catalog)]
    level_b = partial_credit(expected_constraint_ids, reported_findings, catalog)

    label, label_binary = rule_label(output, catalog)
    return {
        "mockup_id": gt_row["mockup_id"],
        "expected_guardrails": sorted(expected),
        "reported_guardrails": sorted(reported),
        "additional_notes": notes,  # constraint IDs, see above
        "tp": tp, "fp": fp, "fn": fn,
        "recall": recall, "precision": precision, "f1": f1(recall, precision),
        "level_b": level_b,
        "level_b_score": ratio(sum(s["score"] for s in level_b), len(level_b)),
        "rule_label": label,
        "rule_label_binary": label_binary,
        "gt_label_binary": gt_row["label_binaer"],
        "label_binary_correct": label_binary == gt_row["label_binaer"],
        "gt_label_3": gt_row["label_3"],  # three levels: descriptive only
        "label_3_match": label == gt_row["label_3"],
    }


def mean(values):
    known = [v for v in values if v is not None]
    return round(sum(known) / len(known), 3) if known else None


def evaluate_runs(case_results):
    """Several cases (results of evaluate_case) -> sums and means. No accuracy on level A."""
    tp = sum(r["tp"] for r in case_results)
    fp = sum(r["fp"] for r in case_results)
    fn = sum(r["fn"] for r in case_results)
    recall, precision = ratio(tp, tp + fn), ratio(tp, tp + fp)
    correct = sum(r["label_binary_correct"] for r in case_results)
    return {
        "cases": len(case_results),
        "tp": tp, "fp": fp, "fn": fn,
        # micro: computed from the sums
        "recall_micro": recall, "precision_micro": precision, "f1_micro": f1(recall, precision),
        # macro: mean of the case values; cases with null are left out
        "recall_macro": mean(r["recall"] for r in case_results),
        "precision_macro": mean(r["precision"] for r in case_results),
        "f1_macro": mean(r["f1"] for r in case_results),
        "level_b_score_mean": mean(r["level_b_score"] for r in case_results),
        "label_binary_correct": correct,
        "label_binary_share_correct": ratio(correct, len(case_results)),
        "label_3_matches": sum(r["label_3_match"] for r in case_results),
    }
