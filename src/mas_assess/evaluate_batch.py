"""Evaluate a saved batch run against the ground truth (stage E5a).

Start: uv run python -m mas_assess.evaluate_batch results/<batch_id>

Separate from the run (L5): only this program and evaluate_run.py read
data/ground_truth/. Reads batch_summary.json and every rep_nn/ folder of the
batch, uses evaluate_case (evaluate.py) per case x format x repetition and
writes into the batch folder:
  evaluation_batch.json  all values
  evaluation_batch.csv   one line per case x format x repetition
  evaluation_batch.md    short summary in German, one table per format
"""

import argparse
import csv
import io
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import yaml

from mas_assess.evaluate import evaluate_case, evaluate_runs, load_ground_truth, mean, ratio
from mas_assess.rules import (
    binary, guardrail_states, load_catalog, missing_evidence_counts, validate_ids,
)
from mas_assess.validate import consistency_warnings


# ---------------------------------------------------------------- one repetition

def screening_values(output, guardrail, catalog):
    """Values of the screening (stage E5b round 2); all None for answers without screening.

    screening_touched: number of guardrails marked as touched;
    built_in_screened: built-in guardrail marked as touched (None if no error is built in);
    built_in_screening_reason: the model's reason for the built-in guardrail;
    consistency_warnings: number of mismatches between screening and findings.
    """
    if "screening" not in output:
        return {"screening_touched": None, "built_in_screened": None,
                "built_in_screening_reason": None, "consistency_warnings": None}
    entry = next((e for e in output["screening"] if e["guardrail_id"] == guardrail), None)
    return {
        "screening_touched": sum(1 for e in output["screening"] if e["touched"]),
        "built_in_screened": entry["touched"] if entry else (False if guardrail else None),
        "built_in_screening_reason": entry["reason"] if entry else None,
        "consistency_warnings": len(consistency_warnings(output, catalog)),
    }


def built_in_guardrail(gt_row):
    """Guardrail of the built-in error and its modality (SHALL | SHOULD), or (None, None)."""
    constraint = gt_row["constraint"]
    if not constraint:
        return None, None
    return gt_row["guardrail"] or constraint.split("/")[0], gt_row["modalitaet"] or None


def evaluate_repetition(case, format_name, rep_dir, gt_row, catalog):
    """One line: case x format x repetition. Not evaluated if the answer is not valid."""
    info = yaml.safe_load((rep_dir / "run_info.yaml").read_text(encoding="utf-8"))
    guardrail, modality = built_in_guardrail(gt_row)
    row = {
        "case": case,
        "format": format_name,
        "repetition": info["repetition"],
        "status": info["status"],
        "evaluated": False,
        "gt_label_binary": gt_row["label_binaer"],
        "gt_label_3": gt_row["label_3"],
        "built_in_guardrail": guardrail,
        "built_in_modality": modality,
    }
    output_file = rep_dir / "output.json"
    if info["status"] != "valid" or not output_file.exists():
        return row  # failed, invalid or aborted: no values

    output = json.loads(output_file.read_text(encoding="utf-8"))
    result = evaluate_case(output, gt_row, catalog)
    states = guardrail_states(output, catalog)  # assessed guardrails (known IDs only)
    reported = set(result["reported_guardrails"])
    found = guardrail in reported if guardrail else None
    model_label_binary = binary(output["label"])
    row.update({
        "evaluated": True,
        "rule_label": result["rule_label"],
        "rule_label_binary": result["rule_label_binary"],
        "label_binary_correct": result["label_binary_correct"],  # rule label
        "label_3_match": result["label_3_match"],
        "model_label": output["label"],
        "model_label_binary": model_label_binary,
        "model_label_binary_correct": model_label_binary == gt_row["label_binaer"],
        "tp": result["tp"], "fp": result["fp"], "fn": result["fn"],
        "recall": result["recall"], "precision": result["precision"], "f1": result["f1"],
        "level_b_score": result["level_b_score"],
        # built-in error found? Only for a built-in SHALL violation; a built-in
        # SHOULD violation (e.g. m-a1-v05) is reported separately
        "built_in_shall_found": found if modality == "SHALL" else None,
        "built_in_should_found": found if modality == "SHOULD" else None,
        "guardrails_checked": len(states),
        "constraints_checked": sum(s["constraints_checked"] for s in states.values()),
        "checked_guardrails": sorted(states),
        "expected_guardrails": result["expected_guardrails"],
        "reported_guardrails": result["reported_guardrails"],
        "false_alarm_guardrails": sorted(reported - set(result["expected_guardrails"])),
        "id_errors": len(validate_ids(output, catalog)),
    })
    row.update(screening_values(output, guardrail, catalog))
    # E5b round 3: missing evidence with / without a change_id (None before round 3)
    with_change, without_change = missing_evidence_counts(output)
    row.update({"missing_evidence_with_change": with_change,
                "missing_evidence_without_change": without_change})
    # additional notes: count neither as hit nor as false alarm (None before round 3)
    old = with_change is None
    row.update({"additional_notes": None if old else len(result["additional_notes"]),
                "additional_note_constraints": None if old else result["additional_notes"]})
    return row


# ---------------------------------------------------------------- key figures

def jaccard(first, second):
    """Jaccard index |A ∩ B| / |A ∪ B|; two empty sets count as equal (1.0)."""
    first, second = set(first), set(second)
    if not first and not second:
        return 1.0
    return len(first & second) / len(first | second)


def mean_pairwise_jaccard(sets):
    """Mean Jaccard index over all pairs; None with fewer than two sets."""
    pairs = list(combinations(sets, 2))
    if not pairs:
        return None
    return round(sum(jaccard(a, b) for a, b in pairs) / len(pairs), 3)


def agreement(labels):
    """Share of repetitions with the most frequent label. Denominator: all repetitions,
    a repetition without label (failed, invalid, aborted) counts as not matching (as in E4)."""
    known = [label for label in labels if label is not None]
    if not known:
        return None
    return round(Counter(known).most_common(1)[0][1] / len(labels), 3)


def stability(rows):
    """Stability per case x format with more than one repetition."""
    groups = {}
    for row in rows:
        groups.setdefault((row["case"], row["format"]), []).append(row)
    result = []
    for (case, format_name), group in groups.items():
        if len(group) < 2:
            continue
        evaluated = [row for row in group if row["evaluated"]]
        result.append({
            "case": case,
            "format": format_name,
            "repetitions": len(group),
            "evaluated": len(evaluated),
            "rule_label_agreement": agreement([row.get("rule_label") for row in group]),
            "model_label_agreement": agreement([row.get("model_label") for row in group]),
            # mean over the pairs of evaluated repetitions
            "jaccard_checked_guardrails": mean_pairwise_jaccard(
                [row["checked_guardrails"] for row in evaluated]),
            "jaccard_reported_guardrails": mean_pairwise_jaccard(
                [row["reported_guardrails"] for row in evaluated]),
        })
    return result


def found_count(rows, key):
    """(found, applicable) for built_in_shall_found or built_in_should_found."""
    values = [row[key] for row in rows if row[key] is not None]
    return sum(values), len(values)


def aggregate(rows, stability_rows):
    """Key figures over a set of rows (e.g. all rows of one format)."""
    evaluated = [row for row in rows if row["evaluated"]]
    figures = evaluate_runs(evaluated) if evaluated else {}
    model_correct = sum(row["model_label_binary_correct"] for row in evaluated)
    shall_found, shall_total = found_count(evaluated, "built_in_shall_found")
    should_found, should_total = found_count(evaluated, "built_in_should_found")
    screened, screened_total = found_count(evaluated, "built_in_screened")
    with_screening = [row for row in evaluated if row["consistency_warnings"] is not None]
    with_change_ids = [row for row in evaluated
                       if row["missing_evidence_without_change"] is not None]
    return {
        "repetitions": len(rows),
        "evaluated": len(evaluated),
        "not_evaluated": len(rows) - len(evaluated),
        "rule_label_accuracy": figures.get("label_binary_share_correct"),
        "rule_label_correct": figures.get("label_binary_correct", 0),
        "model_label_accuracy": ratio(model_correct, len(evaluated)),
        "model_label_correct": model_correct,
        "tp": figures.get("tp", 0), "fp": figures.get("fp", 0), "fn": figures.get("fn", 0),
        "recall_micro": figures.get("recall_micro"),
        "recall_macro": figures.get("recall_macro"),
        "precision_micro": figures.get("precision_micro"),
        "precision_macro": figures.get("precision_macro"),
        "f1_micro": figures.get("f1_micro"),
        "f1_macro": figures.get("f1_macro"),
        "level_b_score_mean": figures.get("level_b_score_mean"),
        "false_alarms": figures.get("fp", 0),  # = FP on level A
        "built_in_shall_found": shall_found, "built_in_shall_total": shall_total,
        "built_in_should_found": should_found, "built_in_should_total": should_total,
        "guardrails_checked_mean": mean(row["guardrails_checked"] for row in evaluated),
        # screening (E5b round 2): only repetitions whose answer has a screening
        "with_screening": len(with_screening),
        "screening_touched_mean": mean(row["screening_touched"] for row in evaluated),
        "built_in_screened": screened, "built_in_screened_total": screened_total,
        "consistency_warnings_total": sum(row["consistency_warnings"] for row in with_screening),
        # change_id (E5b round 3): only repetitions whose answer has the field
        "with_change_id": len(with_change_ids),
        "missing_evidence_with_change_total": sum(
            row["missing_evidence_with_change"] for row in with_change_ids),
        "missing_evidence_without_change_total": sum(
            row["missing_evidence_without_change"] for row in with_change_ids),
        "additional_notes_total": sum(row["additional_notes"] for row in with_change_ids),
        "stability": {
            "combinations": len(stability_rows),
            "rule_label_agreement_mean": mean(s["rule_label_agreement"] for s in stability_rows),
            "jaccard_checked_guardrails_mean": mean(
                s["jaccard_checked_guardrails"] for s in stability_rows),
            "jaccard_reported_guardrails_mean": mean(
                s["jaccard_reported_guardrails"] for s in stability_rows),
        } if stability_rows else None,
    }


# ---------------------------------------------------------------- the whole batch

def evaluate_batch(batch_dir, ground_truth=None, catalog=None):
    """Evaluate all repetitions of a batch. Returns the result (dict); writes nothing."""
    batch_dir = Path(batch_dir)
    summary = json.loads((batch_dir / "batch_summary.json").read_text(encoding="utf-8"))
    ground_truth = load_ground_truth() if ground_truth is None else ground_truth
    catalog = load_catalog() if catalog is None else catalog

    missing = sorted({entry["case"] for entry in summary["combinations"]} - set(ground_truth))
    if missing:
        raise ValueError(f"Keine Ground Truth für: {', '.join(missing)}")

    rows = []
    for entry in summary["combinations"]:
        combination_dir = batch_dir / entry["folder"]
        if not combination_dir.exists():
            continue  # not started
        for rep_dir in sorted(combination_dir.glob("rep_*")):
            if (rep_dir / "run_info.yaml").exists():
                rows.append(evaluate_repetition(entry["case"], entry["format"], rep_dir,
                                                ground_truth[entry["case"]], catalog))

    stability_rows = stability(rows)
    formats = list(dict.fromkeys(entry["format"] for entry in summary["combinations"]))
    per_format = {
        name: aggregate([r for r in rows if r["format"] == name],
                        [s for s in stability_rows if s["format"] == name])
        for name in formats
    }
    return {
        "batch_id": summary["batch_id"],
        "batch_status": summary["batch_status"],
        "model_requested": summary["model_requested"],
        "repetitions": summary["repetitions"],
        "formats": formats,
        "per_format": per_format,
        "overall": aggregate(rows, stability_rows),
        "stability": stability_rows,
        "rows": rows,
    }


# ---------------------------------------------------------------- output files

CSV_COLUMNS = [
    "case", "format", "repetition", "status", "evaluated", "gt_label_binary", "gt_label_3",
    "rule_label", "rule_label_binary", "label_binary_correct", "label_3_match",
    "model_label", "model_label_binary", "model_label_binary_correct",
    "built_in_guardrail", "built_in_modality", "built_in_shall_found", "built_in_should_found",
    "tp", "fp", "fn", "recall", "precision", "f1", "level_b_score",
    "guardrails_checked", "constraints_checked", "id_errors",
    "screening_touched", "built_in_screened", "built_in_screening_reason", "consistency_warnings",
    "missing_evidence_with_change", "missing_evidence_without_change",
    "additional_notes", "additional_note_constraints",
    "checked_guardrails", "reported_guardrails", "false_alarm_guardrails",
]


def to_csv(rows):
    """One line per case x format x repetition; lists joined with ';'."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS, extrasaction="ignore",
                            lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: ";".join(value) if isinstance(value, list) else value
                         for key, value in row.items()})
    return buffer.getvalue()


def text(value):
    """Value for the Markdown tables: '–' for None, numbers with 3 decimals."""
    if value is None:
        return "–"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def yes_no(value):
    return "–" if value is None else ("ja" if value else "nein")


def built_in_text(row):
    """Column 'eingebaute Guardrail gefunden'."""
    if not row["evaluated"]:
        return "–"
    if row["built_in_modality"] == "SHALL":
        return f"{yes_no(row['built_in_shall_found'])} ({row['built_in_guardrail']})"
    if row["built_in_modality"] == "SHOULD":
        return f"entfällt (kein SHALL); SHOULD {row['built_in_guardrail']}: " \
               f"{yes_no(row['built_in_should_found'])}"
    return "entfällt (kein Fehler eingebaut)"


def screening_text(row):
    """Column 'Vorprüfung: eingebaute Guardrail berührt' ('–' without screening)."""
    if not row["evaluated"] or row["screening_touched"] is None:
        return "–"
    if row["built_in_guardrail"] is None:
        return "entfällt (kein Fehler eingebaut)"
    reason = (row["built_in_screening_reason"] or "kein Eintrag").replace("|", "/")
    return f"{yes_no(row['built_in_screened'])} ({row['built_in_guardrail']}): {reason}"


def missing_text(row):
    """Column 'fehlende Nachweise ohne Bezug zur Veränderung': 'n von m' ('–' without change_id)."""
    without = row.get("missing_evidence_without_change")
    if without is None:
        return "–"
    return f"{without} von {without + row['missing_evidence_with_change']}"


def notes_text(row):
    """Column 'Zusatzhinweise': 'n: list of constraints' ('–' without change_id)."""
    count = row.get("additional_notes")
    if count is None:
        return "–"
    return f"{count}: {', '.join(row['additional_note_constraints'])}" if count else "0"


def figures_lines(figures):
    lines = [
        f"- Ausgewertet: {figures['evaluated']} von {figures['repetitions']} "
        f"(nicht auswertbar: {figures['not_evaluated']})",
        f"- Label-Accuracy binär, Regel-Label: {text(figures['rule_label_accuracy'])} "
        f"({figures['rule_label_correct']} von {figures['evaluated']}); "
        f"Modell-Label: {text(figures['model_label_accuracy'])} "
        f"({figures['model_label_correct']} von {figures['evaluated']})",
        f"- Eingebaute SHALL-Guardrail gefunden: {figures['built_in_shall_found']} von "
        f"{figures['built_in_shall_total']}; eingebaute SHOULD-Guardrail gefunden: "
        f"{figures['built_in_should_found']} von {figures['built_in_should_total']}",
        f"- Ebene A: TP {figures['tp']}, FP {figures['fp']}, FN {figures['fn']}; "
        f"Recall micro {text(figures['recall_micro'])} / macro {text(figures['recall_macro'])}; "
        f"Precision micro {text(figures['precision_micro'])} / macro "
        f"{text(figures['precision_macro'])}; F1 micro {text(figures['f1_micro'])} / macro "
        f"{text(figures['f1_macro'])}",
        f"- Fehlalarme (FP): {figures['false_alarms']}; geprüfte Guardrails im Mittel: "
        f"{text(figures['guardrails_checked_mean'])}",
    ]
    if figures["with_screening"]:
        lines.append(
            f"- Vorprüfung ({figures['with_screening']} Antworten mit screening): als berührt "
            f"markiert im Mittel {text(figures['screening_touched_mean'])}; eingebaute "
            f"Guardrail berührt {figures['built_in_screened']} von "
            f"{figures['built_in_screened_total']}; Konsistenz-Warnungen gesamt "
            f"{figures['consistency_warnings_total']}"
        )
    else:
        lines.append("- Vorprüfung: – (keine Antwort mit screening)")
    if figures["with_change_id"]:
        lines.append(
            f"- Fehlende Nachweise ({figures['with_change_id']} Antworten mit change_id): "
            f"mit Bezug zur Veränderung {figures['missing_evidence_with_change_total']}, "
            f"ohne Bezug (Minor) {figures['missing_evidence_without_change_total']}; "
            f"Zusatzhinweise (relevant, weder Treffer noch Fehlalarm) "
            f"{figures['additional_notes_total']}"
        )
    else:
        lines.append("- Fehlende Nachweise mit / ohne Bezug: – (keine Antwort mit change_id)")
    stab = figures["stability"]
    if stab:
        lines.append(
            f"- Stabilität ({stab['combinations']} Kombinationen mit mehreren Wiederholungen): "
            f"gleiches Regel-Label {text(stab['rule_label_agreement_mean'])}; Jaccard geprüfte "
            f"Guardrails {text(stab['jaccard_checked_guardrails_mean'])}; Jaccard gemeldete "
            f"Guardrails {text(stab['jaccard_reported_guardrails_mean'])}"
        )
    return lines


def to_markdown(result):
    lines = [
        f"# Auswertung Serienlauf {result['batch_id']}",
        "",
        f"Modell: {result['model_requested']}   Wiederholungen je Kombination: "
        f"{result['repetitions']}   Status des Laufs: {result['batch_status']}",
        "",
        "Label binär (Approved / Problematic). «Gefunden» heisst: Die Guardrail ist mit "
        "Blocker oder Major gemeldet, oder mit Minor aus einem SHOULD-Constraint (relevante "
        "Befunde, wie Ebene A). Fehlalarme = gemeldete Guardrails ohne eingebauten Fehler "
        "(FP). Zusatzhinweise = relevante fehlende Nachweise ohne Bezug zur Veränderung "
        "(Minor); sie zählen weder als Treffer noch als Fehlalarm.",
        "",
        "## Übersicht",
        "",
        "| Format | ausgewertet | Label-Acc. Regel | Label-Acc. Modell | SHALL gefunden | "
        "Recall micro | Recall macro | Precision micro | Precision macro | Fehlalarme |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name in result["formats"]:
        f = result["per_format"][name]
        lines.append(
            f"| {name} | {f['evaluated']}/{f['repetitions']} | {text(f['rule_label_accuracy'])} | "
            f"{text(f['model_label_accuracy'])} | {f['built_in_shall_found']}/"
            f"{f['built_in_shall_total']} | {text(f['recall_micro'])} | "
            f"{text(f['recall_macro'])} | {text(f['precision_micro'])} | "
            f"{text(f['precision_macro'])} | {f['false_alarms']} |"
        )

    for name in result["formats"]:
        lines += ["", f"## Format {name}", "",
                  "| Fall | Wdh. | Status | Ground Truth | Label (Regel) | Label (Modell) | "
                  "Eingebaute Guardrail gefunden | Vorprüfung: eingebaute Guardrail berührt | "
                  "berührt markiert | Konsistenz-Warnungen | "
                  "fehlende Nachweise ohne Bezug zur Veränderung | Fehlalarme | "
                  "Zusatzhinweise |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for row in [r for r in result["rows"] if r["format"] == name]:
            if row["evaluated"]:
                rule = f"{row['rule_label']} ({'richtig' if row['label_binary_correct'] else 'falsch'})"
                model = (f"{row['model_label']} "
                         f"({'richtig' if row['model_label_binary_correct'] else 'falsch'})")
                alarms = (f"{row['fp']}: {', '.join(row['false_alarm_guardrails'])}"
                          if row["fp"] else "0")
            else:
                rule = model = alarms = "–"
            lines.append(f"| {row['case']} | {row['repetition']} | {row['status']} | "
                         f"{row['gt_label_binary']} | {rule} | {model} | {built_in_text(row)} | "
                         f"{screening_text(row)} | {text(row.get('screening_touched'))} | "
                         f"{text(row.get('consistency_warnings'))} | "
                         f"{missing_text(row)} | {alarms} | {notes_text(row)} |")
        lines += ["", "Kennzahlen:", ""] + figures_lines(result["per_format"][name])

    lines += ["", "## Alle Formate zusammen", ""] + figures_lines(result["overall"])
    if result["stability"]:
        lines += ["", "## Stabilität je Kombination", "",
                  "| Fall | Format | Wdh. | gleiches Regel-Label | gleiches Modell-Label | "
                  "Jaccard geprüft | Jaccard gemeldet |", "|---|---|---|---|---|---|---|"]
        for s in result["stability"]:
            lines.append(f"| {s['case']} | {s['format']} | {s['repetitions']} | "
                         f"{text(s['rule_label_agreement'])} | {text(s['model_label_agreement'])} | "
                         f"{text(s['jaccard_checked_guardrails'])} | "
                         f"{text(s['jaccard_reported_guardrails'])} |")
    return "\n".join(lines) + "\n"


def print_short(result):
    print(f"Auswertung Serienlauf {result['batch_id']} ({result['batch_status']})")
    print(f"{'Format':<15}{'ausgew.':>9}{'Label Regel':>13}{'Label Modell':>14}{'SHALL gef.':>12}"
          f"{'Recall mi/ma':>15}{'Prec. mi/ma':>15}{'Fehlalarme':>12}")
    for name in result["formats"] + ["alle"]:
        f = result["overall"] if name == "alle" else result["per_format"][name]
        print(f"{name:<15}{f['evaluated']:>4}/{f['repetitions']:<4}"
              f"{text(f['rule_label_accuracy']):>13}{text(f['model_label_accuracy']):>14}"
              f"{str(f['built_in_shall_found']) + '/' + str(f['built_in_shall_total']):>12}"
              f"{text(f['recall_micro']) + '/' + text(f['recall_macro']):>15}"
              f"{text(f['precision_micro']) + '/' + text(f['precision_macro']):>15}"
              f"{f['false_alarms']:>12}")
    stab = result["overall"]["stability"]
    if stab:
        print(f"Stabilität: gleiches Regel-Label {text(stab['rule_label_agreement_mean'])}, "
              f"Jaccard geprüft {text(stab['jaccard_checked_guardrails_mean'])}, "
              f"Jaccard gemeldet {text(stab['jaccard_reported_guardrails_mean'])}")


def write_outputs(batch_dir, result):
    batch_dir = Path(batch_dir)
    files = {
        "evaluation_batch.json": json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        "evaluation_batch.csv": to_csv(result["rows"]),
        "evaluation_batch.md": to_markdown(result),
    }
    for name, content in files.items():
        (batch_dir / name).write_text(content, encoding="utf-8", newline="\n")
    return [batch_dir / name for name in files]


def main():
    parser = argparse.ArgumentParser(description="Evaluate a batch run against the ground truth")
    parser.add_argument("batch_dir", help="batch folder, e.g. results/batch_2026-12-30_120000_000")
    batch_dir = Path(parser.parse_args().batch_dir)
    if not (batch_dir / "batch_summary.json").exists():
        raise SystemExit(f"FEHLER: {batch_dir / 'batch_summary.json'} fehlt (kein Serienlauf).")
    try:
        result = evaluate_batch(batch_dir)
    except ValueError as error:
        raise SystemExit(f"FEHLER: {error}")
    paths = write_outputs(batch_dir, result)
    print_short(result)
    print("Gespeichert: " + ", ".join(str(path) for path in paths))


if __name__ == "__main__":
    main()
