"""Self-check for stage E5b round 3: severity of missing evidence (field change_id).

Start: uv run python tests/check_e5b_severity.py
No LLM call and no network. Hand-made answers with invented content; guardrail
IDs are taken from the catalogue in data/input/. Checks (e) and (f) write batch
folders to a temporary folder and use an invented ground truth (nothing from
data/ground_truth/ in this file). Checks (f) and (g): additional notes on
levels A and B (decisions of the author, 30.12.2026).
"""

import json
import sys
import tempfile
from pathlib import Path

from check_e2_validate import full_screening
from check_e5_batch import constraint_of, fake_batch, gt_row
from mas_assess.evaluate import evaluate_case
from mas_assess.evaluate_batch import evaluate_batch, write_outputs
from mas_assess.rules import case_metrics, load_catalog, rule_severity
from mas_assess.validate import change_id_warnings, validate_response, validation_report

CATALOG = load_catalog()
SHALL = constraint_of("SHALL")  # any SHALL constraint of the catalogue


def change(change_id):
    return {"id": change_id, "stage": "target", "element": "component", "kind": "new",
            "name": f"Example Service {change_id}", "evidence": "Target State Description"}


def violated(constraint_id, reason, change_id, severity="Major"):
    """One violated finding (quote only where the schema requires it)."""
    return {
        "guardrail_id": constraint_id.split("/")[0], "constraint_id": constraint_id,
        "stage": "target", "state": "violated", "reason": reason,
        "relation": "newly violated", "change_id": change_id, "severity": severity,
        "evidence": {"source": "text", "location": "Target State Description",
                     "type": "explicit",
                     "quote": None if reason == "missing evidence" else "invented quote"},
        "justification": "Invented for the check.",
    }


def answer(finding, label="Conditional Approval"):
    """Complete answer with two changes (D1, D2), full screening and one finding."""
    return {"changes": [change("D1"), change("D2")], "screening": full_screening(),
            "findings": [finding], "hints": [], "label": label,
            "label_justification": "Invented for the check."}


def check(description, condition, detail=""):
    print(f"{'ok    ' if condition else 'FALSCH'} {description}{'  (' + detail + ')' if detail else ''}")
    return condition


def validated(data):
    """(errors, rule severity of the first finding, rule label)."""
    _, errors = validate_response(json.dumps(data), catalog=CATALOG)
    metrics = case_metrics(data, CATALOG)
    return errors, rule_severity(data["findings"][0], CATALOG), metrics["rule_label"]


def check_a():
    data = answer(violated(SHALL, "missing evidence", None))
    errors, severity, label = validated(data)
    return check("a missing evidence, SHALL, change_id null -> Minor, Approval",
                 not errors and severity == "Minor" and label == "Approval",
                 f"Fehler {errors}, Schweregrad {severity}, Label {label}")


def check_b():
    data = answer(violated(SHALL, "missing evidence", "D2"))
    errors, severity, label = validated(data)
    return check("b missing evidence, SHALL, change_id D2 -> Major, Conditional Approval",
                 not errors and severity == "Major" and label == "Conditional Approval",
                 f"Fehler {errors}, Schweregrad {severity}, Label {label}")


def check_c():
    data = answer(violated(SHALL, "missing evidence", "D9"))
    _, errors = validate_response(json.dumps(data), catalog=CATALOG)
    return check("c change_id D9, keine Veränderung D9 -> ungültig",
                 len(errors) == 1 and "change_id D9 nicht in changes" in errors[0],
                 "; ".join(errors))


def check_d():
    data = answer(violated(SHALL, "design violation", None))
    errors, severity, label = validated(data)
    warnings = change_id_warnings(data)
    report = validation_report(errors, None, warnings)
    return check("d design violation ohne change_id -> gültig mit Warnung, Major",
                 not errors and severity == "Major" and label == "Conditional Approval"
                 and warnings == [f"{SHALL}: design violation ohne change_id"]
                 and report.startswith("gültig\n") and "1 Warnungen" in report,
                 f"Fehler {errors}, Schweregrad {severity}, Warnungen {warnings}")


def check_e(folder):
    old = answer(violated(SHALL, "missing evidence", None))
    old["findings"][0].pop("change_id")  # answer before E5b round 3
    old.pop("screening")
    new = answer(violated(SHALL, "missing evidence", None), label="Approval")
    severity_old = rule_severity(old["findings"][0], CATALOG)
    metrics_old = case_metrics(old, CATALOG)

    ground_truth = {case: gt_row(case, SHALL, "SHALL", "Problematic", "Conditional Approval")
                    for case in ["m-test-old", "m-test-new"]}
    batch_dir = fake_batch(folder, "check_e5b", {"m-test-old": [old], "m-test-new": [new]})
    result = evaluate_batch(batch_dir, ground_truth=ground_truth, catalog=CATALOG)
    write_outputs(batch_dir, result)
    rows = {row["case"]: row for row in result["rows"]}
    markdown = (batch_dir / "evaluation_batch.md").read_text(encoding="utf-8")
    lines = {case: next(line for line in markdown.splitlines() if line.startswith(f"| {case} "))
             for case in rows}
    figures = result["per_format"]["text_only"]
    ok = (
        severity_old == "Major" and metrics_old["rule_label"] == "Conditional Approval"
        and metrics_old["missing_evidence_without_change"] is None
        and rows["m-test-old"]["evaluated"] and rows["m-test-old"]["rule_label"]
        == "Conditional Approval"
        and rows["m-test-old"]["missing_evidence_without_change"] is None
        # missing evidence '–', no false alarm, additional notes '–'
        and lines["m-test-old"].endswith("| – | 0 | – |")
        and rows["m-test-new"]["rule_label"] == "Approval"
        and (rows["m-test-new"]["missing_evidence_with_change"],
             rows["m-test-new"]["missing_evidence_without_change"]) == (0, 1)
        and "| 1 von 1 |" in lines["m-test-new"]
        and "fehlende Nachweise ohne Bezug zur Veränderung" in markdown
        and (figures["with_change_id"], figures["missing_evidence_without_change_total"]) == (1, 1)
    )
    return check("e alte Ausgabe ohne change_id -> auswertbar wie bisher (Major), Spalte «–»",
                 ok, f"alt: {severity_old}, {rows['m-test-old'].get('rule_label')}; "
                 f"Zeile alt: {lines['m-test-old']}; Zeile neu: {lines['m-test-new']}")


def check_f(folder):
    """Level A: an additional note is neither hit nor false alarm; SHOULD Minor still counts."""
    other = constraint_of("SHALL", skip={SHALL.split("/")[0]})
    should = constraint_of("SHOULD")
    problematic = ("Problematic", "Conditional Approval")
    ground_truth = {
        "m-test-note-built-in": gt_row("m-test-note-built-in", SHALL, "SHALL", *problematic),
        "m-test-major-built-in": gt_row("m-test-major-built-in", SHALL, "SHALL", *problematic),
        "m-test-note-other": gt_row("m-test-note-other"),  # no error built in
        "m-test-should": gt_row("m-test-should"),  # no error built in
    }
    batch_dir = fake_batch(folder, "check_f", {
        "m-test-note-built-in": [answer(violated(SHALL, "missing evidence", None), "Approval")],
        "m-test-major-built-in": [answer(violated(SHALL, "missing evidence", "D1"))],
        "m-test-note-other": [answer(violated(other, "missing evidence", None), "Approval")],
        "m-test-should": [answer(violated(should, "missing evidence", None, "Minor"),
                                 "Approval")],
    })
    result = evaluate_batch(batch_dir, ground_truth=ground_truth, catalog=CATALOG)
    write_outputs(batch_dir, result)
    rows = {row["case"]: row for row in result["rows"]}
    markdown = (batch_dir / "evaluation_batch.md").read_text(encoding="utf-8")
    lines = {case: next(line for line in markdown.splitlines() if line.startswith(f"| {case} "))
             for case in rows}
    note_in, major_in = rows["m-test-note-built-in"], rows["m-test-major-built-in"]
    note_other, should_row = rows["m-test-note-other"], rows["m-test-should"]
    figures = result["per_format"]["text_only"]

    def values(row):
        return row["tp"], row["fp"], row["fn"], row["additional_notes"]

    ok = (
        values(note_in) == (0, 0, 1, 1) and note_in["built_in_shall_found"] is False
        and note_in["additional_note_constraints"] == [SHALL]
        and lines["m-test-note-built-in"].endswith(f"| 0 | 1: {SHALL} |")
        and values(major_in) == (1, 0, 0, 0) and major_in["built_in_shall_found"] is True
        and lines["m-test-major-built-in"].endswith("| 0 | 0 |")
        and values(note_other) == (0, 0, 0, 1) and note_other["label_binary_correct"]
        and values(should_row) == (0, 1, 0, 0)  # SHOULD Minor counts as reported
        and (figures["fp"], figures["additional_notes_total"]) == (1, 2)
        and (figures["built_in_shall_found"], figures["built_in_shall_total"]) == (1, 2)
        and "Zusatzhinweise (relevant, weder Treffer noch Fehlalarm) 2" in markdown
    )
    return check("f Ebene A: Zusatzhinweis weder Treffer noch Fehlalarm, getrennt ausgewiesen; "
                 "SHOULD-Minor zählt",
                 ok, f"TP/FP/FN/Zusatz: Fehler eingebaut {values(note_in)}, Major "
                 f"{values(major_in)}, anderer {values(note_other)}, SHOULD {values(should_row)}")


def check_g():
    """Level B: an additional note gives no partial credit (exact or same guardrail)."""
    # a guardrail with at least two SHALL constraints, taken from the catalogue
    guardrail, entry = next((g, e) for g, e in CATALOG.items()
                            if list(e["constraints"].values()).count("SHALL") >= 2)
    first, second = [c for c, kind in entry["constraints"].items() if kind == "SHALL"][:2]
    gt = gt_row("m-test", first, "SHALL", "Problematic", "Conditional Approval")

    def score(constraint_id, change_id):
        data = answer(violated(constraint_id, "missing evidence", change_id))
        return evaluate_case(data, gt, CATALOG)["level_b_score"]

    scores = {
        "exakt, Zusatzhinweis": score(first, None),
        "exakt, mit change_id": score(first, "D1"),
        "gleiche Guardrail, Zusatzhinweis": score(second, None),
        "gleiche Guardrail, mit change_id": score(second, "D1"),
    }
    return check("g Ebene B: Zusatzhinweis gibt keine Teilpunkte",
                 list(scores.values()) == [0.0, 1.0, 0.0, 0.5],
                 f"{guardrail}: {scores}")


def main():
    results = [check_a(), check_b(), check_c(), check_d()]
    with tempfile.TemporaryDirectory() as temporary:
        results.append(check_e(Path(temporary)))
        results.append(check_f(Path(temporary)))
    results.append(check_g())
    failed = results.count(False)
    print(f"\n{len(results) - failed} von {len(results)} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
