"""Batch run of variant V1: several cases x several formats (stage E5a).

Start: uv run python -m mas_assess.run_batch --config config/runs/e5_v1_gruppe_A.yaml
       (option --allow-dirty: run despite uncommitted changes, for development)

Steps: check the configuration ('cases' and 'formats' instead of 'case_folder'
and 'format') -> check the code state (git) -> check that all input files of
all formats exist -> build all prompts -> show the list of all calls and the
estimated total cost and ask j/n ONCE -> per combination case x format the
normal V1 run (run_v1.execute_case: repetitions, retries, checksums, log) ->
results/<batch_id>/<case>__<format>/rep_nn/ and batch_summary.json.

A combination that fails is marked 'failed' and the batch goes on. Ctrl+C
stops the batch; what is finished stays in batch_summary.json ('aborted').
This program never reads the ground truth; the comparison runs separately
(evaluate_batch.py).
"""

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import yaml
from dotenv import load_dotenv

from mas_assess.llm_client import make_client
from mas_assess.loader import DIAGRAM_EXTENSIONS, PROJECT_ROOT, input_path
from mas_assess.prompt_builder import RESULTS_DIR
from mas_assess.repro import DirtyWorkingTreeError, check_code_state
from mas_assess.run_v1 import (
    ConfigError,
    ask_confirmation,
    execute_case,
    new_run_id,
    prepare_case,
    prepare_config,
    print_summary,
    repetition_seeds,
    save_text,
    seeds_text,
)


class BatchInputError(Exception):
    """Input files for some case or format are missing (found before any call)."""

    def __init__(self, missing):
        self.missing = missing
        super().__init__(f"Missing input files: {missing}")


# ---------------------------------------------------------------- configuration

def check_name_list(raw_config, key):
    """'cases' or 'formats': a non-empty list of distinct names."""
    names = raw_config.get(key)
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        raise ConfigError(f"'{key}' muss eine nicht leere Liste von Namen sein: {names!r}")
    if len(set(names)) != len(names):
        raise ConfigError(f"'{key}' enthält einen Namen doppelt: {names!r}")
    return list(names)


def prepare_batch_config(raw_config, environ=os.environ):
    """Check a batch configuration. Returns (base_config, cases, formats, warnings).

    base_config is the configuration as used, without 'cases' and 'formats';
    each combination gets its own copy with 'case_folder' and 'format'.
    """
    raw_config = dict(raw_config)
    if "case_folder" in raw_config or "format" in raw_config:
        raise ConfigError("Im Serienlauf 'cases' und 'formats' angeben, nicht "
                          "'case_folder' und 'format'.")
    cases = check_name_list(raw_config, "cases")
    formats = check_name_list(raw_config, "formats")
    unknown = [name for name in formats if name not in DIAGRAM_EXTENSIONS]
    if unknown:
        raise ConfigError(f"Unbekanntes Format: {', '.join(unknown)}. "
                          f"Erlaubt: {', '.join(DIAGRAM_EXTENSIONS)}")
    del raw_config["cases"], raw_config["formats"]
    base_config, warnings = prepare_config(raw_config, environ)
    return base_config, cases, formats, warnings


def load_batch_config(path, environ=os.environ):
    return prepare_batch_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")), environ)


def combination_config(base_config, case, format_name):
    """Configuration of one combination: the base plus case_folder and format."""
    config = dict(base_config)
    config["case_folder"] = case
    config["format"] = format_name
    return config


def combination_name(case, format_name):
    return f"{case}__{format_name}"


# ---------------------------------------------------------------- input check

def missing_inputs(base_config, cases, formats):
    """Input files that a case or format needs but that do not exist.

    Needed: the description of every case and, per format with diagrams, the
    baseline and target diagram (the transition diagram is optional, as in
    the loader).
    """
    missing = []
    for case in cases:
        file_start = f"{base_config['case_group']}/{case}/{case}"
        needed = [f"{file_start}-description.md"]
        for format_name in formats:
            extension = DIAGRAM_EXTENSIONS[format_name]
            if extension:
                needed += [f"{file_start}-baseline{extension}", f"{file_start}-target{extension}"]
        missing += [path for path in needed if not input_path(path).exists()]
    return missing


# ---------------------------------------------------------------- one combination

def most_common(values):
    known = [value for value in values if value is not None]
    return Counter(known).most_common(1)[0][0] if known else None


def combination_entry(case, format_name, summary, duration):
    """One line of batch_summary.json from the summary.json of the combination."""
    rows = summary["per_repetition"]
    statuses = [row["status"] for row in rows]
    if summary["run_status"] == "aborted":
        status = "aborted"
    elif len(set(statuses)) == 1:
        status = statuses[0]  # valid | invalid | failed
    else:
        status = "mixed"  # repetitions with different status
    costs = [row["cost_usd"] for row in rows if row["cost_usd"] is not None]
    return {
        "case": case,
        "format": format_name,
        "folder": combination_name(case, format_name),
        "status": status,
        "repetitions_started": len(rows),
        "rule_label": most_common(row["rule_label"] for row in rows),
        "model_label": most_common(row["model_label"] for row in rows),
        "findings": [row["findings"] for row in rows],  # per repetition
        "attempts": sum(row["attempts"] for row in rows),
        "schema_error_attempts": sum(row["schema_error_attempts"] for row in rows),
        "cost_usd": round(sum(costs), 4) if costs else None,
        "duration_seconds": duration,
        "per_repetition": [
            {key: row[key] for key in ("repetition", "seed", "status", "rule_label",
                                       "model_label", "findings", "attempts",
                                       "schema_error_attempts", "cost_usd", "duration_seconds")}
            for row in rows
        ],
    }


def empty_entry(case, format_name, status, error=None):
    """Line of a combination without summary.json (not started, aborted or error)."""
    return {
        "case": case, "format": format_name, "folder": combination_name(case, format_name),
        "status": status, "repetitions_started": 0, "rule_label": None, "model_label": None,
        "findings": [], "attempts": 0, "schema_error_attempts": 0, "cost_usd": None,
        "duration_seconds": None,
        "per_repetition": [], "error": error,
    }


# ---------------------------------------------------------------- the whole batch

def write_batch_summary(batch_dir, header, entries):
    costs = [entry["cost_usd"] for entry in entries if entry["cost_usd"] is not None]
    counts = Counter(entry["status"] for entry in entries)
    summary = dict(header)
    summary.update({
        "combinations_total": len(entries),
        "status_counts": dict(counts),
        "cost_usd_total": round(sum(costs), 4) if costs else None,
        "combinations": entries,
    })
    save_text(batch_dir, "batch_summary.json",
              json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def print_plan(base_config, combinations, warnings):
    """List of all calls and the estimated total cost (before the question)."""
    repetitions = base_config["repetitions"]
    retry = base_config["retry"]
    print(f"Serienlauf V1   Anbieter: {base_config['provider']}   Modell: {base_config['model']}")
    print(f"Temperatur: {base_config['temperature']}   Seed: {seeds_text(base_config)}   "
          f"Reasoning: {base_config['reasoning_effort']}   Wiederholungen je Kombination: "
          f"{repetitions}   Zeitgrenze: {base_config['timeout_seconds']} s")
    print(f"Neuversuche: bei Überlastung bis {len(retry['overload_waits_s'])} "
          f"(Wartezeiten {retry['overload_waits_s']} s), sonst bis {len(retry['other_waits_s'])} "
          f"(Wartezeiten {retry['other_waits_s']} s)")
    output_tokens = base_config["assumed_output_tokens"]
    print(f"\n{'Nr':<4}{'Fall':<14}{'Format':<15}{'Input-Token':>12}{'Kosten/Aufruf':>15}"
          f"{'Aufrufe':>9}{'Kosten':>10}")
    total, unknown = 0.0, False
    for index, (case, format_name, plan) in enumerate(combinations, start=1):
        estimate = plan["cost_estimate"]
        cost = estimate["cost_usd_per_call"]
        if cost is None:
            unknown = True
            cost_text = subtotal_text = "–"
        else:
            total += cost * repetitions
            cost_text, subtotal_text = f"{cost:.3f}", f"{cost * repetitions:.3f}"
        print(f"{index:<4}{case:<14}{format_name:<15}{estimate['input_tokens_estimated']:>12,}"
              f"{cost_text:>15}{repetitions:>9}{subtotal_text:>10}")
    calls = len(combinations) * repetitions
    print(f"\n{calls} Aufrufe ({len(combinations)} Kombinationen × {repetitions} Wiederholung(en)). "
          f"Geschätzte Gesamtkosten: {total:.2f} USD"
          f"{' (ohne Kombinationen mit unbekanntem Preis)' if unknown else ''}")
    print(f"(Input = Prompt-Zeichen / 4, inkl. Diagramme des Formats; Output angenommen "
          f"{output_tokens:,} Token je Aufruf inkl. Denk-Token; Neuversuche kämen dazu)")
    for warning in warnings:
        print(f"WARNUNG: {warning}")
    return calls, round(total, 4)


def run_batch(base_config, cases, formats, client, git, config_warnings=(),
              results_dir=RESULTS_DIR, confirm=ask_confirmation, sleep=time.sleep):
    """Run all combinations case x format. Returns the batch folder, or None if cancelled.

    Raises BatchInputError before any call if input files are missing.
    """
    # 1. All input files there? Stop before the first call if not.
    missing = missing_inputs(base_config, cases, formats)
    if missing:
        raise BatchInputError(missing)

    # 2. Build all prompts and estimates (no call yet)
    combinations = []
    for case in cases:
        for format_name in formats:
            config = combination_config(base_config, case, format_name)
            combinations.append((case, format_name,
                                 prepare_case(config, client, git, config_warnings)))
    warnings = sorted({w for _, _, plan in combinations for w in plan["warnings"]})

    # 3. One list, one estimate, one question
    calls, estimated_total = print_plan(base_config, combinations, warnings)
    if not confirm(f"{calls} Aufruf(e) starten?"):
        print("Abgebrochen, kein Aufruf, nichts gespeichert.")
        return None

    # 4. Batch folder (never overwrite a batch); the configuration as used
    batch_id = f"batch_{new_run_id()}"
    batch_dir = Path(results_dir) / batch_id
    batch_dir.mkdir(parents=True)
    used_config = dict(base_config, cases=cases, formats=formats)
    save_text(batch_dir, "batch_config.yaml",
              yaml.safe_dump(used_config, sort_keys=False, allow_unicode=True))
    header = {
        "batch_id": batch_id,
        "batch_status": "running",
        "variant": base_config["variant"],
        "provider": base_config["provider"],
        "model_requested": base_config["model"],
        "temperature": base_config["temperature"],
        "seed": base_config.get("seed"),  # None if 'seeds' is used
        "seeds": repetition_seeds(base_config),  # seed of repetition 1, 2, ...
        "reasoning_effort": base_config["reasoning_effort"],
        "repetitions": base_config["repetitions"],
        "cases": cases,
        "formats": formats,
        "git_commit": git["commit"],
        "dirty": git["dirty"],
        "assumed_output_tokens": base_config["assumed_output_tokens"],
        "cost_usd_estimated_total": estimated_total,
    }
    entries = [empty_entry(case, format_name, "not_started") for case, format_name, _ in combinations]
    write_batch_summary(batch_dir, header, entries)

    # 5. Combinations one after the other. A failed combination does not stop
    # the batch; Ctrl+C does (the current one is 'aborted', the rest 'not_started').
    batch_start = time.perf_counter()
    aborted = False
    for index, (case, format_name, plan) in enumerate(combinations):
        config = combination_config(base_config, case, format_name)
        print(f"\n=== Kombination {index + 1} von {len(combinations)}: {case} / {format_name} ===",
              flush=True)
        start = time.perf_counter()
        try:
            pause = base_config["pause_between_repetitions_s"]
            if index > 0 and pause > 0:
                print(f"Pause {pause} s vor der Kombination ...", flush=True)
                sleep(pause)
            run_dir = batch_dir / combination_name(case, format_name)
            summary = execute_case(config, client, git, plan, run_dir, sleep, batch_id=batch_id)
            entries[index] = combination_entry(case, format_name, summary,
                                               round(time.perf_counter() - start, 1))
            print_summary(summary, run_dir)
            aborted = summary["run_status"] == "aborted"
        except KeyboardInterrupt:
            started = (batch_dir / combination_name(case, format_name)).exists()
            entries[index] = empty_entry(case, format_name,
                                         "aborted" if started else "not_started")
            aborted = True
        except Exception as error:  # unexpected error in this combination: note it, go on
            entries[index] = empty_entry(case, format_name, "failed",
                                         f"{type(error).__name__}: {error}")
            print(f"FEHLER in {case} / {format_name}: {type(error).__name__}: {error}")
        write_batch_summary(batch_dir, header, entries)  # after every combination
        if aborted:
            print("\nSerienlauf durch Benutzer abgebrochen (Ctrl+C).")
            break

    # 6. Summary of the whole batch
    header["batch_status"] = "aborted" if aborted else "completed"
    header["duration_seconds"] = round(time.perf_counter() - batch_start, 1)
    summary = write_batch_summary(batch_dir, header, entries)
    print_batch_summary(summary, batch_dir)
    return batch_dir


def print_batch_summary(summary, batch_dir):
    print("\nZusammenfassung Serienlauf")
    print(f"{'Fall':<14}{'Format':<15}{'Status':<13}{'Regel-Label':<22}{'Modell-Label':<22}"
          f"{'Befunde':>9}{'Versuche':>10}{'Kosten':>9}{'Dauer s':>9}")
    for entry in summary["combinations"]:
        findings = ",".join(str(n) for n in entry["findings"]) or "–"
        cost = f"{entry['cost_usd']:.4f}" if entry["cost_usd"] is not None else "–"
        duration = f"{entry['duration_seconds']:.0f}" if entry["duration_seconds"] is not None else "–"
        print(f"{entry['case']:<14}{entry['format']:<15}{entry['status']:<13}"
              f"{str(entry['rule_label']):<22}{str(entry['model_label']):<22}{findings:>9}"
              f"{entry['attempts']:>10}{cost:>9}{duration:>9}")
    print(f"Status: {summary['batch_status']}   Kombinationen: {summary['status_counts']}")
    if summary["cost_usd_total"] is not None:
        print(f"Kosten total: {summary['cost_usd_total']:.4f} USD "
              f"(geschätzt waren {summary['cost_usd_estimated_total']:.2f} USD)")
    print(f"Gespeichert: {batch_dir}")
    print(f"Auswertung: uv run python -m mas_assess.evaluate_batch {batch_dir}")


def main():
    parser = argparse.ArgumentParser(description="V1 batch: several cases x formats")
    parser.add_argument("--config", required=True, help="batch configuration (YAML)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run despite uncommitted changes in src/, prompts/, schemas/, config/")
    arguments = parser.parse_args()

    load_dotenv(PROJECT_ROOT / ".env")  # GOOGLE_API_KEY (and GOOGLE_MODEL as fallback)
    try:
        base_config, cases, formats, config_warnings = load_batch_config(arguments.config)
        git = check_code_state(arguments.allow_dirty)
        client = make_client(base_config)
    except ConfigError as error:
        sys.exit(f"FEHLER in der Konfiguration: {error}")
    except DirtyWorkingTreeError as error:
        files = "\n".join(f"  {name}" for name in error.changed_files)
        sys.exit(
            "FEHLER: nicht committete Änderungen in src/, prompts/, schemas/ oder config/:\n"
            f"{files}\nZuerst committen, oder für Entwicklung --allow-dirty angeben."
        )
    except ValueError as error:  # unknown provider
        sys.exit(f"FEHLER: {error}")
    try:
        run_batch(base_config, cases, formats, client, git, config_warnings)
    except BatchInputError as error:
        files = "\n".join(f"  data/input/{name}" for name in error.missing)
        sys.exit(f"FEHLER: Eingabedateien fehlen, kein Aufruf gestartet:\n{files}")
    except KeyboardInterrupt:  # Ctrl+C before the batch folder exists (e.g. at the question)
        sys.exit("\nAbgebrochen, nichts gespeichert.")


if __name__ == "__main__":
    main()
