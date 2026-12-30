"""Evaluate one saved run against the ground truth (separate from the agent run).

Start: uv run python -m mas_assess.evaluate_run results/<run_id>

Reads output.json and run_info.yaml of the run folder and data/ground_truth/,
writes evaluation.json into the run folder and prints a short summary.
"""

import argparse
import json
from pathlib import Path

import yaml

from mas_assess.evaluate import evaluate_case, load_ground_truth
from mas_assess.rules import load_catalog


def main():
    parser = argparse.ArgumentParser(description="Evaluate one run against the ground truth")
    parser.add_argument("run_dir", help="run folder, e.g. results/2026-12-09_221012_526")
    run_dir = Path(parser.parse_args().run_dir)

    output_file = run_dir / "output.json"
    if not output_file.exists():
        print(f"FEHLER: {output_file} fehlt (Lauf ungültig oder ohne Antwort).")
        return
    output = json.loads(output_file.read_text(encoding="utf-8"))
    run_info = yaml.safe_load((run_dir / "run_info.yaml").read_text(encoding="utf-8"))
    mockup_id = run_info["case_folder"].split("/")[-1]

    ground_truth = load_ground_truth()
    if mockup_id not in ground_truth:
        print(f"FEHLER: keine Ground Truth für {mockup_id}.")
        return

    result = evaluate_case(output, ground_truth[mockup_id], load_catalog())
    (run_dir / "evaluation.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"Fall: {mockup_id}")
    print(f"Erwartet verletzt: {result['expected_guardrails'] or '-'}")
    print(f"Gemeldet verletzt: {result['reported_guardrails'] or '-'}")
    print(f"Zusatzhinweise (weder Treffer noch Fehlalarm): {result['additional_notes'] or '-'}")
    print(
        f"TP {result['tp']}  FP {result['fp']}  FN {result['fn']}  "
        f"Recall {result['recall']}  Precision {result['precision']}  F1 {result['f1']}"
    )
    print(f"Ebene B (Teiltreffer): {result['level_b_score']}")
    print(
        f"Label (Regel) {result['rule_label']} / binär {result['rule_label_binary']} – "
        f"Ground Truth {result['gt_label_binary']}: "
        f"{'richtig' if result['label_binary_correct'] else 'falsch'}"
    )
    print(f"Gespeichert: {run_dir / 'evaluation.json'}")


if __name__ == "__main__":
    main()
