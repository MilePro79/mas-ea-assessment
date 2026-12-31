"""Self-check for stage E5a: batch run (run_batch) and batch evaluation (evaluate_batch).

Start: uv run python tests/check_e5_batch.py
No LLM call and no network: a fake client returns scripted answers (from
check_e4_repro.py). Batch folders are written to a temporary folder, not to
results/. Reads the cases m-a1-base and m-a1-v01 from data/input/.
The evaluation checks (d) and (e) use an invented ground truth (no rows of
data/ground_truth/ in this file); guardrail IDs are taken from the catalogue.
Check (f) briefly renames data/ground_truth/ and renames it back.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from check_e2_validate import full_screening
from check_e4_repro import VALID_ANSWER, FakeClient, check, git_state
from mas_assess import run_batch as batch_module
from mas_assess import validate as validate_module
from mas_assess.evaluate_batch import evaluate_batch, write_outputs
from mas_assess.loader import PROJECT_ROOT
from mas_assess.rules import FIXED_GROUP, load_catalog
from mas_assess.run_batch import BatchInputError, load_batch_config, run_batch

CONFIG_FILE = PROJECT_ROOT / "config" / "runs" / "e5_v1_gruppe_A.yaml"
GROUND_TRUTH_DIR = PROJECT_ROOT / "data" / "ground_truth"
HIDDEN_GROUND_TRUTH_DIR = PROJECT_ROOT / "data" / "_ground_truth_hidden_by_check_e5"
CASES = ["m-a1-base", "m-a1-v01"]
FORMATS = ["text_only", "text_svg"]
SUMMARY_KEYS = {"status", "rule_label", "model_label", "findings", "attempts", "cost_usd",
                "duration_seconds"}


def batch(folder, client, cases=CASES, formats=FORMATS, questions=None):
    """One batch with the fake client; questions collects the j/n questions."""
    base_config, _, _, warnings = load_batch_config(CONFIG_FILE)
    questions = [] if questions is None else questions

    def confirm(question):
        questions.append(question)
        return True

    return run_batch(base_config, cases, formats, client, git_state(), warnings,
                     results_dir=folder, confirm=confirm, sleep=lambda seconds: None)


def read_summary(batch_dir):
    return json.loads((batch_dir / "batch_summary.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- run_batch

def check_a(folder):
    questions = []
    batch_dir = batch(folder, FakeClient([VALID_ANSWER] * 4), questions=questions)
    summary = read_summary(batch_dir)
    entries = summary["combinations"]
    names = [entry["folder"] for entry in entries]
    complete = all(SUMMARY_KEYS <= set(entry) for entry in entries)
    reps = all((batch_dir / name / "rep_01" / "run_info.yaml").exists() for name in names)
    info = yaml.safe_load((batch_dir / names[0] / "rep_01" / "run_info.yaml").read_text(
        encoding="utf-8"))
    return check("a 2 Fälle × 2 Formate -> 4 Kombinationen, eine j/n-Frage, batch_summary vollständig",
                 len(questions) == 1 and len(entries) == 4 and complete and reps
                 and all(entry["status"] == "valid" for entry in entries)
                 and summary["batch_status"] == "completed"
                 and summary["cost_usd_total"] is not None
                 and names[0] == "m-a1-base__text_only"
                 and info["batch_id"] == batch_dir.name
                 and info["cost_estimate"]["assumed_output_tokens"] == 30000,
                 f"Fragen {len(questions)}, Kombinationen {names}, "
                 f"Status {[entry['status'] for entry in entries]}")


def check_b(folder):
    errors = [ConnectionError("connection reset")] * 3  # 1 attempt + 2 new attempts
    client = FakeClient([VALID_ANSWER, *errors, VALID_ANSWER, VALID_ANSWER])
    summary = read_summary(batch(folder, client))
    statuses = [entry["status"] for entry in summary["combinations"]]
    return check("b eine Kombination scheitert -> failed, übrige laufen weiter",
                 statuses == ["valid", "failed", "valid", "valid"]
                 and summary["batch_status"] == "completed",
                 f"Status {statuses}")


def check_c(folder):
    missing_file = "A/m-a1-v01/m-a1-v01-target.svg"
    original = batch_module.input_path

    def input_path_without_one_file(relative_path):
        # pretend that one diagram file does not exist (data/input/ stays unchanged)
        if relative_path == missing_file:
            return Path(folder) / "does-not-exist.svg"
        return original(relative_path)

    client = FakeClient([VALID_ANSWER] * 4)
    questions = []
    subfolder = Path(folder) / "check_c"
    batch_module.input_path = input_path_without_one_file
    try:
        batch(subfolder, client, questions=questions)
        missing = []
    except BatchInputError as error:
        missing = error.missing
    finally:
        batch_module.input_path = original
    return check("c fehlende Diagrammdatei -> Abbruch vor dem ersten Aufruf",
                 missing == [missing_file] and not client.calls and not questions
                 and not subfolder.exists(),
                 f"fehlend {missing}, Aufrufe {len(client.calls)}, Fragen {len(questions)}")


def check_f(folder):
    # 1. run_batch does not import the evaluation code (separate process)
    code = ("import sys, mas_assess.run_batch; "
            "print('mas_assess.evaluate' in sys.modules or 'mas_assess.evaluate_batch' in sys.modules)")
    imported = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                              check=True).stdout.strip()
    # 2. batch run without data/ground_truth/
    if HIDDEN_GROUND_TRUTH_DIR.exists():
        return check("f Lauf ohne Ground Truth", False,
                     f"{HIDDEN_GROUND_TRUTH_DIR} besteht schon (von Hand zurückbenennen)")
    renamed = GROUND_TRUTH_DIR.exists()
    if renamed:
        GROUND_TRUTH_DIR.rename(HIDDEN_GROUND_TRUTH_DIR)
    try:
        summary = read_summary(batch(folder, FakeClient([VALID_ANSWER]), cases=["m-a1-base"],
                                     formats=["text_only"]))
        statuses = [entry["status"] for entry in summary["combinations"]]
    finally:
        if renamed:
            HIDDEN_GROUND_TRUTH_DIR.rename(GROUND_TRUTH_DIR)
    return check("f run_batch liest die Ground Truth nicht (Ordner umbenannt -> Lauf ok)",
                 imported == "False" and statuses == ["valid"] and GROUND_TRUTH_DIR.exists(),
                 f"Auswertung importiert {imported}, Status {statuses}, "
                 f"Ordner zurück {GROUND_TRUTH_DIR.exists()}")


# ---------------------------------------------------------------- evaluate_batch

CATALOG = load_catalog()


def constraint_of(modality, skip=()):
    """First constraint of the catalogue with this modality, in a guardrail not in skip."""
    for guardrail_id, entry in CATALOG.items():
        if guardrail_id in skip:
            continue
        for constraint_id, kind in entry["constraints"].items():
            if kind == modality:
                return constraint_id
    raise ValueError(f"no {modality} constraint found")


def guardrail_of(constraint_id):
    return constraint_id.split("/")[0]


def finding(constraint_id, violated):
    return {
        "guardrail_id": guardrail_of(constraint_id), "constraint_id": constraint_id,
        "stage": "target", "state": "violated" if violated else "fulfilled",
        "reason": "contradiction" if violated else None,
        "relation": "newly violated" if violated else None,
        "change_id": "D1" if violated else None,
        "severity": "Major" if violated else None,
        "evidence": {"source": "text", "location": "Target State Description",
                     "type": "explicit", "quote": "invented"},
        "justification": "invented for the check",
    }


def output(findings, label):
    return {"changes": [], "findings": findings, "hints": [], "label": label,
            "label_justification": "invented for the check"}


def gt_row(mockup_id, constraint_id=None, modality=None, label_binary="Approved",
           label_3="Approval"):
    """Invented ground-truth row with the columns of gruppe_A.csv used by the evaluation."""
    return {"mockup_id": mockup_id,
            "guardrail": guardrail_of(constraint_id) if constraint_id else "",
            "constraint": constraint_id or "", "modalitaet": modality or "",
            "label_binaer": label_binary, "label_3": label_3, "restbefunde": ""}


def fake_batch(folder, name, outputs_per_case):
    """Write a batch folder by hand: {case: [output of rep 1, rep 2, ...]}, format text_only."""
    batch_dir = Path(folder) / name
    combinations = []
    for case, outputs in outputs_per_case.items():
        combination = f"{case}__text_only"
        combinations.append({"case": case, "format": "text_only", "folder": combination})
        for number, answer in enumerate(outputs, start=1):
            rep_dir = batch_dir / combination / f"rep_{number:02d}"
            rep_dir.mkdir(parents=True)
            (rep_dir / "run_info.yaml").write_text(
                yaml.safe_dump({"repetition": number, "status": "valid"}), encoding="utf-8")
            (rep_dir / "output.json").write_text(json.dumps(answer), encoding="utf-8")
    summary = {"batch_id": name, "batch_status": "completed", "model_requested": "fake",
               "repetitions": max(len(o) for o in outputs_per_case.values()),
               "combinations": combinations}
    (batch_dir / "batch_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return batch_dir


def check_d(folder):
    shall = constraint_of("SHALL")  # the built-in error of the invented cases
    other = constraint_of("SHALL", skip={guardrail_of(shall)})  # a false alarm
    should = constraint_of("SHOULD")
    problematic = {"label_binary": "Problematic", "label_3": "Conditional Approval"}
    ground_truth = {
        "m-test-found": gt_row("m-test-found", shall, "SHALL", **problematic),
        "m-test-missed": gt_row("m-test-missed", shall, "SHALL", **problematic),
        "m-test-extra": gt_row("m-test-extra", shall, "SHALL", **problematic),
        "m-test-base": gt_row("m-test-base"),
        "m-test-should": gt_row("m-test-should", should, "SHOULD"),
    }
    batch_dir = fake_batch(folder, "check_d", {
        "m-test-found": [output([finding(shall, True)], "Conditional Approval")],
        "m-test-missed": [output([finding(shall, False)], "Approval")],
        "m-test-extra": [output([finding(shall, True), finding(other, True)],
                                "Conditional Approval")],
        "m-test-base": [output([finding(other, False)], "Approval")],
        "m-test-should": [output([finding(should, True)], "Approval")],
    })
    result = evaluate_batch(batch_dir, ground_truth=ground_truth, catalog=CATALOG)
    rows = {row["case"]: row for row in result["rows"]}
    found, missed, extra = rows["m-test-found"], rows["m-test-missed"], rows["m-test-extra"]
    base, should_row = rows["m-test-base"], rows["m-test-should"]
    paths = write_outputs(batch_dir, result)
    csv_lines = (batch_dir / "evaluation_batch.csv").read_text(encoding="utf-8").splitlines()
    figures = result["per_format"]["text_only"]
    ok = (
        (found["tp"], found["fp"], found["fn"], found["built_in_shall_found"]) == (1, 0, 0, True)
        and (missed["tp"], missed["fp"], missed["fn"], missed["built_in_shall_found"])
        == (0, 0, 1, False)
        and not missed["label_binary_correct"]
        and (extra["tp"], extra["fp"], extra["false_alarm_guardrails"])
        == (1, 1, [guardrail_of(other)])
        and base["built_in_shall_found"] is None and base["built_in_should_found"] is None
        and base["fp"] == 0 and base["label_binary_correct"]
        and should_row["built_in_shall_found"] is None
        and should_row["built_in_should_found"] is True and should_row["label_binary_correct"]
        and (figures["tp"], figures["fp"], figures["fn"]) == (3, 1, 1)
        and (figures["built_in_shall_found"], figures["built_in_shall_total"]) == (2, 3)
        and figures["rule_label_accuracy"] == 0.8
        and len(csv_lines) == 1 + 5 and all(path.exists() for path in paths)
    )
    return check("d Auswertung: gefunden -> TP; nicht gefunden -> FN; zusätzlich -> FP; "
                 "SHOULD getrennt",
                 ok, f"TP/FP/FN gesamt {figures['tp']}/{figures['fp']}/{figures['fn']}, "
                 f"SHALL gefunden {figures['built_in_shall_found']}/"
                 f"{figures['built_in_shall_total']}, Label-Acc. {figures['rule_label_accuracy']}")


def check_e(folder):
    shall = constraint_of("SHALL")
    second = constraint_of("SHALL", skip={guardrail_of(shall)})
    third = constraint_of("SHALL", skip={guardrail_of(shall), guardrail_of(second)})
    fourth = constraint_of("SHALL", skip={guardrail_of(c) for c in (shall, second, third)})
    ground_truth = {"m-test": gt_row("m-test", shall, "SHALL", "Problematic",
                                     "Conditional Approval")}
    # checked guardrails: {1,2,3}, {1,2,4}, {1,2,3} -> pairs 0.5, 1.0, 0.5 -> mean 0.667
    # reported guardrails: {1}, {1,2}, {} -> pairs 0.5, 0.0, 0.0 -> mean 0.167
    # rule labels: Conditional, Conditional, Approval -> agreement 2/3
    reps = [
        output([finding(shall, True), finding(second, False), finding(third, False)],
               "Conditional Approval"),
        output([finding(shall, True), finding(second, True), finding(fourth, False)],
               "Conditional Approval"),
        output([finding(shall, False), finding(second, False), finding(third, False)],
               "Approval"),
    ]
    batch_dir = fake_batch(folder, "check_e", {"m-test": reps})
    result = evaluate_batch(batch_dir, ground_truth=ground_truth, catalog=CATALOG)
    stability = result["stability"][0]
    return check("e Stabilität: 3 Wiederholungen, unterschiedliche Guardrails -> Jaccard richtig",
                 stability["jaccard_checked_guardrails"] == 0.667
                 and stability["jaccard_reported_guardrails"] == 0.167
                 and stability["rule_label_agreement"] == 0.667,
                 f"Jaccard geprüft {stability['jaccard_checked_guardrails']}, gemeldet "
                 f"{stability['jaccard_reported_guardrails']}, Label "
                 f"{stability['rule_label_agreement']}")


# ---------------------------------------------------------------- E5b round 2: screening

def answer_with(change):
    """VALID_ANSWER (with full screening) with one change applied, as text."""
    data = json.loads(VALID_ANSWER)
    change(data)
    return json.dumps(data)


def single_run(folder, answer):
    """Batch with one case and one format; returns (status, text of validation.txt).

    The fake client returns the same answer three times: since stage E6 an answer
    that breaks the schema is retried (1 attempt + 2 new attempts, other_waits_s).
    """
    batch_dir = batch(folder, FakeClient([answer] * 3), cases=["m-a1-base"],
                      formats=["text_only"])
    entry = read_summary(batch_dir)["combinations"][0]
    report = (batch_dir / entry["folder"] / "rep_01" / "validation.txt").read_text(encoding="utf-8")
    return entry["status"], report


def check_g(folder):
    status, report = single_run(folder, answer_with(lambda d: d.pop("screening")))
    return check("g Antwort ohne screening -> ungültig",
                 status == "invalid" and "screening" in report,
                 f"Status {status}, {report.splitlines()[:2]}")


def check_h(folder):
    status, report = single_run(folder, answer_with(lambda d: d["screening"].pop()))
    return check("h screening mit 56 statt 57 Einträgen -> ungültig",
                 status == "invalid" and "56 Einträge statt 57" in report,
                 f"Status {status}, {report.splitlines()[:3]}")


def check_i(folder):
    touched = next(g for g in CATALOG if g not in FIXED_GROUP)  # not in the findings
    answer = answer_with(lambda d: next(e for e in d["screening"]
                                        if e["guardrail_id"] == touched).update(touched=True))
    status, report = single_run(folder, answer)
    return check("i Guardrail touched, aber nicht in findings -> gültig mit Konsistenz-Warnung",
                 status == "valid" and report.startswith("gültig\n")
                 and f"- {touched} (berührt): fehlt in findings" in report,
                 f"Status {status}, {report.splitlines()[:2]}")


def screened_output(findings, label, touched):
    data = output(findings, label)
    data["screening"] = full_screening(touched=set(FIXED_GROUP) | set(touched))
    return data


def check_j(folder):
    shall = constraint_of("SHALL", skip=set(FIXED_GROUP))
    built_in = guardrail_of(shall)
    problematic = {"label_binary": "Problematic", "label_3": "Conditional Approval"}
    ground_truth = {case: gt_row(case, shall, "SHALL", **problematic)
                    for case in ["m-test-screened", "m-test-not-screened", "m-test-old"]}
    batch_dir = fake_batch(folder, "check_j", {
        "m-test-screened": [screened_output([finding(shall, True)], "Conditional Approval",
                                            touched=[built_in])],
        "m-test-not-screened": [screened_output([finding(shall, False)], "Approval", touched=[])],
        "m-test-old": [output([finding(shall, True)], "Conditional Approval")],  # no screening
    })
    result = evaluate_batch(batch_dir, ground_truth=ground_truth, catalog=CATALOG)
    rows = {row["case"]: row for row in result["rows"]}
    yes, no, old = rows["m-test-screened"], rows["m-test-not-screened"], rows["m-test-old"]
    write_outputs(batch_dir, result)
    markdown = (batch_dir / "evaluation_batch.md").read_text(encoding="utf-8")
    figures = result["per_format"]["text_only"]
    ok = (
        (yes["built_in_screened"], yes["screening_touched"]) == (True, len(FIXED_GROUP) + 1)
        and (no["built_in_screened"], no["screening_touched"]) == (False, len(FIXED_GROUP))
        and old["built_in_screened"] is None and old["consistency_warnings"] is None
        and yes["consistency_warnings"] > 0  # fixed group not in the findings
        # m-test-not-screened: built-in guardrail in findings, but not touched -> warning
        and f"{built_in}: in findings, aber in screening nicht als berührt markiert" in
        validate_module.consistency_warnings(
            screened_output([finding(shall, False)], "Approval", touched=[]), CATALOG)
        and (figures["built_in_screened"], figures["built_in_screened_total"]) == (1, 2)
        and "Vorprüfung: eingebaute Guardrail berührt" in markdown
        and f"| ja ({built_in}): invented for the check |" in markdown
        and f"| nein ({built_in}): invented for the check |" in markdown
    )
    old_line = next(line for line in markdown.splitlines() if line.startswith("| m-test-old "))
    ok = ok and "| – | – | – |" in old_line
    return check("j Auswertung erkennt «eingebaute Guardrail in der Vorprüfung berührt»; "
                 "alte Ausgabe ohne screening -> «–»",
                 ok, f"berührt {figures['built_in_screened']}/{figures['built_in_screened_total']}, "
                 f"Zeile alt: {old_line}")


def main():
    results = []
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        for check_function in [check_a, check_b, check_c, check_d, check_e, check_f,
                               check_g, check_h, check_i, check_j]:
            print(f"--- {check_function.__name__}")
            results.append(check_function(folder))

    failed = results.count(False)
    print(f"\n{len(results) - failed} von {len(results)} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
