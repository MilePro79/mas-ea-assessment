"""Self-check for stage E4: reproducibility and robustness of a run.

Start: uv run python tests/check_e4_repro.py
No LLM call and no network: a fake client returns scripted answers. Run
folders are written to a temporary folder, not to results/. Reads the case
m-a1-base from data/input/. Check 2 briefly creates an untracked file in
prompts/ and removes it again.
"""

import json
import sys
import tempfile
from pathlib import Path

import yaml

from check_e2_validate import full_screening
from mas_assess.llm_client import make_client
from mas_assess.loader import PROJECT_ROOT
from mas_assess.repro import DirtyWorkingTreeError, check_code_state
from mas_assess.run_v1 import ConfigError, chat_options, load_config, prepare_config, run_case

CONFIG_FILE = PROJECT_ROOT / "config" / "runs" / "e4_v1_repro.yaml"
# example answer plus the screening, mandatory since E5b round 2
VALID_ANSWER = json.dumps({
    **json.loads((PROJECT_ROOT / "tests" / "examples" / "e3a_quote_valid.json").read_text(
        encoding="utf-8")),
    "screening": full_screening(),
}, indent=2)
TOKENS = {"input": 1000, "output": 100, "reasoning": 50, "cached": 0, "total": 1150}


class FakeClient:
    """Returns the scripted answers in order; an Exception in the script is raised."""

    provider = "fake"

    def __init__(self, script, model_version="gemini-3.6-flash", tokens=TOKENS):
        self.script = list(script)
        self.model_version = model_version
        self.tokens = tokens
        self.calls = []  # (prompt, options) of each call

    def unsupported_options(self, options):
        return []

    def generate(self, prompt, options, timeout_seconds):
        self.calls.append((prompt, options))
        item = self.script.pop(0)
        if isinstance(item, BaseException):  # also KeyboardInterrupt (simulated Ctrl+C)
            raise item
        return {"text": item, "model_version": self.model_version, "response_id": "fake",
                "finish_reason": "STOP", "tokens": dict(self.tokens)}


def config(**changes):
    """The example configuration as used, with some values changed."""
    used, _ = load_config(CONFIG_FILE)
    used.update(changes)
    return used


def git_state(dirty=False):
    return {"commit": "0" * 40, "branch": "test", "dirty": dirty, "changed_files": []}


def run(folder, client, sleeps=None, **changes):
    """One run with the fake client: no question, output in folder.

    Nothing really waits: the waiting times are only appended to sleeps.
    """
    sleeps = [] if sleeps is None else sleeps
    return run_case(config(**changes), client, git_state(), results_dir=folder,
                    confirm=lambda question: True, sleep=sleeps.append)


# Text as the framework reports a Gemini overload (see the E4 trial run)
OVERLOAD_ERROR = RuntimeError("Gemini chat request failed: 503 UNAVAILABLE. "
                              "This model is currently experiencing high demand.")


def rep_info(run_dir, number=1):
    return yaml.safe_load((run_dir / f"rep_{number:02d}" / "run_info.yaml").read_text(encoding="utf-8"))


def check(description, condition, detail=""):
    print(f"{'ok    ' if condition else 'FALSCH'} {description}{'  (' + detail + ')' if detail else ''}")
    return condition


def check_1():
    options = chat_options(config(temperature=0.3, seed=7))
    sent = options.get("temperature") == 0.3 and options.get("seed") == 7
    raw = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    raw["temperature"] = None
    try:
        prepare_config(raw)
        refused = False
    except ConfigError:
        refused = True
    return check("1 temperature und seed in den Optionen; temperature: null abgelehnt",
                 sent and refused, f"Optionen {options.get('temperature')}/{options.get('seed')}, "
                 f"null abgelehnt: {refused}")


def check_2(folder):
    marker = PROJECT_ROOT / "prompts" / "_check_e4_temporary.md"
    marker.write_text("temporary file of check_e4_repro.py\n", encoding="utf-8")
    try:
        try:
            check_code_state(allow_dirty=False)
            stopped = False
        except DirtyWorkingTreeError as error:
            stopped = "prompts/_check_e4_temporary.md" in error.changed_files
        git = check_code_state(allow_dirty=True)
    finally:
        marker.unlink()
    run_dir = run_case(config(repetitions=1), FakeClient([VALID_ANSWER]), git, results_dir=folder,
                       confirm=lambda question: True, sleep=lambda seconds: None)
    logged = rep_info(run_dir)["git"]
    return check("2 geänderte Datei in prompts/ -> Abbruch; mit --allow-dirty Lauf, dirty: true",
                 stopped and logged["dirty"] is True
                 and "prompts/_check_e4_temporary.md" in logged["changed_files"],
                 f"Abbruch {stopped}, dirty {logged['dirty']}")


def check_3(folder):
    run_dir = run(folder, FakeClient([VALID_ANSWER] * 3), repetitions=3)
    folders = sorted(p.name for p in run_dir.iterdir() if p.is_dir())
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    return check("3 repetitions: 3 -> drei Unterordner und summary.json",
                 folders == ["rep_01", "rep_02", "rep_03"]
                 and len(summary["per_repetition"]) == 3
                 and summary["rule_label_agreement"] == 1.0,
                 f"{folders}, Anteil gleiches Label {summary['rule_label_agreement']}")


def check_4(folder):
    run_dir = run(folder, FakeClient(["this is not JSON", VALID_ANSWER]), repetitions=1)
    info = rep_info(run_dir)
    attempts = info["attempts"]
    return check("4 erst ungültiges JSON, dann gültig -> 2 Versuche protokolliert, gültig",
                 len(attempts) == 2 and attempts[0]["outcome"] == "error"
                 and "JSON" in attempts[0]["reason"] and info["valid"]
                 and (run_dir / "rep_01" / "attempt_1_raw_response.txt").exists()
                 and info["tokens"]["input"] == 2 * TOKENS["input"],
                 f"Versuche {len(attempts)}, Status {info['status']}")


def check_5(folder):
    # Since E4b: a non-overload API error has 2 new attempts (other_waits_s: [5, 15])
    errors = [ConnectionError("connection reset")] * 3
    run_dir = run(folder, FakeClient(errors), repetitions=1)
    info = rep_info(run_dir)
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    return check("5 dreimal sonstiger Fehler -> Wiederholung fehlgeschlagen gespeichert",
                 info["status"] == "failed" and len(info["attempts"]) == 3
                 and all(a["error_type"] == "other_error" for a in info["attempts"])
                 and summary["failed_repetitions"] == 1
                 and (run_dir / "rep_01" / "validation.txt").exists(),
                 f"Status {info['status']}, Versuche {len(info['attempts'])}")


def check_6(folder):
    first = run(folder, FakeClient([VALID_ANSWER]), repetitions=1)
    second = run(folder, FakeClient([VALID_ANSWER]), repetitions=1)
    hash_1, hash_2 = rep_info(first)["prompt_sha256"], rep_info(second)["prompt_sha256"]
    inputs_same = rep_info(first)["input_files_sha256"] == rep_info(second)["input_files_sha256"]
    return check("6 gleicher Fall, gleiche Konfiguration -> gleicher Prompt-Hash",
                 hash_1 == hash_2 and inputs_same and len(rep_info(first)["input_files_sha256"]) > 0,
                 f"{hash_1[:12]}… = {hash_2[:12]}…")


def check_7(folder):
    run_dir = run(folder, FakeClient([VALID_ANSWER], model_version="gemini-3.7-flash"),
                  repetitions=1)
    warnings = rep_info(run_dir)["warnings"]
    found = any("gemini-3.7-flash" in warning and "angefragt" in warning for warning in warnings)
    return check("7 Abweichung angefragtes / gemeldetes Modell -> Warnung im Protokoll", found,
                 "; ".join(warnings))


def check_8():
    try:
        make_client(config(provider="unknown-provider"))
        message = ""
    except ValueError as error:
        message = str(error)
    return check("8 unbekannter provider -> Fehlermeldung", "unknown-provider" in message, message)


def check_9(folder):
    raw = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    del raw["temperature"]
    default = prepare_config(raw)[0]["temperature"]
    run_dir = run(folder, FakeClient([TimeoutError(), VALID_ANSWER]), repetitions=1)
    info = rep_info(run_dir)
    noted = any("Zeitüberschreitung" in w and "Tokens unbekannt" in w for w in info["warnings"])
    return check("9 Standard-Temperatur 1.0; Zeitüberschreitung -> fehlende Tokens vermerkt",
                 default == 1.0 and noted and info["attempts"][0]["tokens"] is None
                 and info["valid"],
                 f"Standard {default}, Vermerk {noted}")


def check_10(folder):
    cached_tokens = dict(TOKENS, cached=400)
    run_dir = run(folder, FakeClient([VALID_ANSWER], tokens=cached_tokens), repetitions=1)
    info = rep_info(run_dir)
    # upper limit: 1000 input (incl. 400 cached) at 1.50 + 150 output at 7.50, per 1M tokens
    expected = round((1000 * 1.50 + 150 * 7.50) / 1_000_000, 4)
    noted = any("Cache-Lesepreis unbekannt" in w for w in info["warnings"])
    return check("10 Cache-Lesepreis unbekannt -> Kosten als Obergrenze, Warnung",
                 info["cost_usd"] == expected and noted,
                 f"Kosten {info['cost_usd']} (erwartet {expected}), Warnung {noted}")


def check_11(folder):
    sleeps = []
    run_dir = run(folder, FakeClient([OVERLOAD_ERROR, OVERLOAD_ERROR, VALID_ANSWER]),
                  sleeps=sleeps, repetitions=1)
    attempts = rep_info(run_dir)["attempts"]
    kinds = [a["error_type"] for a in attempts]
    waits = [a["wait_before_seconds"] for a in attempts]
    return check("11 (a) zweimal 503, dann gültig -> 3 Versuche, Wartezeiten 30 und 60 s",
                 len(attempts) == 3 and kinds == ["overload", "overload", None]
                 and waits == [None, 30, 60] and sleeps == [30, 60]
                 and rep_info(run_dir)["valid"],
                 f"Arten {kinds}, Wartezeiten {waits}, gewartet {sleeps}")


def check_12(folder):
    sleeps = []
    run_dir = run(folder, FakeClient(["this is not JSON", VALID_ANSWER]), sleeps=sleeps,
                  repetitions=1)
    attempts = rep_info(run_dir)["attempts"]
    return check("12 (b) Antwortfehler -> Wartezeit aus other_waits_s (5 s)",
                 attempts[0]["error_type"] == "response_error"
                 and attempts[1]["wait_before_seconds"] == 5 and sleeps == [5],
                 f"Art {attempts[0]['error_type']}, gewartet {sleeps}")


def check_13():
    raw = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    raw["max_retries"] = 2
    try:
        prepare_config(raw)
        message = ""
    except ConfigError as error:
        message = str(error)
    return check("13 (c) alte Konfiguration mit max_retries -> Fehlermeldung",
                 "max_retries" in message and "retry" in message, message)


def check_14(folder):
    sleeps = []
    client = FakeClient([VALID_ANSWER, KeyboardInterrupt()])
    run_dir = run(folder, client, sleeps=sleeps, repetitions=3)
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    statuses = [row["status"] for row in summary["per_repetition"]]
    info = rep_info(run_dir, 2)
    return check("14 (d) Abbruch in Wiederholung 2 -> summary.json mit aborted; Pause 10 s",
                 summary["run_status"] == "aborted" and statuses == ["valid", "aborted"]
                 and summary["aborted_repetitions"] == 1
                 and info["attempts"][0]["outcome"] == "aborted"
                 and sleeps == [10] and not (run_dir / "rep_03").exists(),
                 f"Lauf {summary['run_status']}, Status {statuses}, gewartet {sleeps}")


def main():
    results = [check_1()]
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        for check_function in [check_2, check_3, check_4, check_5, check_6, check_7, check_9,
                               check_10, check_11, check_12, check_14]:
            print(f"--- {check_function.__name__}")
            results.append(check_function(folder))
    results.append(check_8())
    results.append(check_13())

    failed = results.count(False)
    print(f"\n{len(results) - failed} von {len(results)} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
