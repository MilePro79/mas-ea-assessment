"""Variant V1 (single agent): one case, n repetitions, check and save every answer.

Start: uv run python -m mas_assess.run_v1 --config config/runs/e4_v1_repro.yaml
       (option --allow-dirty: run despite uncommitted changes, for development)

Steps: check the configuration -> check the code state (git) -> build the prompt
-> show the estimated cost for all repetitions and ask j/n -> per repetition one
call, retried on overload, timeout, invalid JSON, schema errors or other API
errors (waiting times per kind of error, block 'retry'); seed per repetition
from 'seeds' or the same 'seed' for all -> validate the answer -> derive the
rule label (rules.py) -> save everything in results/<run_id>/rep_nn/ -> pause
-> next repetition -> summary.json. Ctrl+C stops the run; the repetitions so
far and the current one ('aborted') are still written to summary.json.
The comparison with the ground truth runs separately (evaluate_run.py on a
rep_nn folder).
"""

import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv
from google.genai import types

from mas_assess.llm_client import make_client
from mas_assess.loader import PROJECT_ROOT, input_files
from mas_assess.prompt_builder import (
    PROMPT_FILES,
    RESULTS_DIR,
    build_parts,
    estimate_tokens,
    measure_parts,
)
from mas_assess.repro import (
    DirtyWorkingTreeError,
    check_code_state,
    input_checksums,
    package_versions,
    prompt_checksums,
    sha256_text,
)
from mas_assess.rules import case_metrics, load_catalog
from mas_assess.validate import (
    change_id_warnings, consistency_warnings, validate_response, validation_report,
)

PRICES_FILE = PROJECT_ROOT / "config" / "prices.yaml"
OUTPUT_MODES = ["json_mode"]  # see config: no schema is sent to the API

# Values used when the run configuration does not set them (stage E4).
# temperature 1.0: Google recommends 1.0 for Gemini 3; lower values can cause
# loops or worse results (decision of 29.12.2026, comparison in the pilot study)
# assumed_output_tokens: output tokens assumed for the cost estimate before the
# call. The trial run of 30.12.2026 with gemini-3.8-flash showed about 25'000 to
# 29'000 output tokens incl. thinking tokens, so 10'000 was too low (stage E5a).
DEFAULTS = {"provider": "gemini", "temperature": 1.0, "seed": 42, "repetitions": 1,
            "pause_between_repetitions_s": 10, "assumed_output_tokens": 30_000}
# Waiting times before new attempts, per kind of error (stage E4b). Each list
# entry allows one new attempt; the two kinds are counted separately.
RETRY_DEFAULTS = {
    "overload_waits_s": [30, 60, 120, 240],  # 503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED
    "other_waits_s": [5, 15],  # invalid JSON, schema errors (E6), timeout, other API errors
}
# Kinds of error, as written to the log of each attempt
OVERLOAD, TIMEOUT, RESPONSE_ERROR, OTHER_ERROR = "overload", "timeout", "response_error", "other_error"
OVERLOAD_CODES = (429, 503)
OVERLOAD_WORDS = ("UNAVAILABLE", "RESOURCE_EXHAUSTED")


class ConfigError(Exception):
    """The run configuration is incomplete or has a value that is not allowed."""


# ---------------------------------------------------------------- configuration

def prepare_config(raw_config, environ=os.environ):
    """Check the configuration and fill in defaults. Returns (config, warnings).

    The returned config is the configuration as used; it is logged unchanged.
    """
    config = dict(raw_config)
    warnings = []

    if "max_retries" in config:  # replaced in stage E4b
        raise ConfigError(
            "'max_retries' gibt es nicht mehr. Stattdessen Block 'retry' mit "
            "'overload_waits_s' (z. B. [30, 60, 120, 240]) und 'other_waits_s' (z. B. [5, 15]); "
            "jeder Eintrag erlaubt einen neuen Versuch."
        )
    config["retry"] = prepare_retry(config.get("retry", {}))

    # 'seeds' (one seed per repetition, stage E6) or 'seed' (same for all), not both
    if "seeds" in config and "seed" in config:
        raise ConfigError("'seed' und 'seeds' sind beide gesetzt. Nur eines angeben: 'seed' "
                          "(gleicher Seed für alle Wiederholungen) oder 'seeds' (je Wiederholung).")

    for key, default in DEFAULTS.items():
        if key == "seed" and "seeds" in config:
            continue  # no default seed when there is a list
        if key not in config:
            config[key] = default
        elif config[key] is None:
            raise ConfigError(f"'{key}: null' ist nicht erlaubt (Standard wäre {default}).")

    if not config.get("model"):
        fallback = environ.get("GOOGLE_MODEL")
        if not fallback:
            raise ConfigError("'model' fehlt in der Konfiguration (und GOOGLE_MODEL in .env).")
        config["model"] = fallback
        warnings.append(f"'model' fehlt in der Konfiguration; Ersatz aus .env: {fallback}")

    temperature = config["temperature"]
    if type(temperature) not in (int, float) or not 0 <= temperature <= 2:
        raise ConfigError(f"'temperature' muss eine Zahl zwischen 0 und 2 sein: {temperature!r}")
    if type(config["repetitions"]) is not int or config["repetitions"] < 1:
        raise ConfigError(f"'repetitions' muss eine ganze Zahl >= 1 sein: {config['repetitions']!r}")
    if "seeds" in config:
        seeds = config["seeds"]
        if not isinstance(seeds, list) or not all(type(seed) is int for seed in seeds):
            raise ConfigError(f"'seeds' muss eine Liste ganzer Zahlen sein: {seeds!r}")
        if len(seeds) != config["repetitions"]:
            raise ConfigError(f"'seeds' hat {len(seeds)} Werte, 'repetitions' ist "
                              f"{config['repetitions']}: je Wiederholung genau ein Seed.")
    elif type(config["seed"]) is not int:
        raise ConfigError(f"'seed' muss eine ganze Zahl sein: {config['seed']!r}")
    if not is_seconds(config["pause_between_repetitions_s"]):
        raise ConfigError("'pause_between_repetitions_s' muss eine Zahl >= 0 sein: "
                          f"{config['pause_between_repetitions_s']!r}")
    tokens = config["assumed_output_tokens"]
    if type(tokens) is not int or tokens < 0:
        raise ConfigError(f"'assumed_output_tokens' muss eine ganze Zahl >= 0 sein: {tokens!r}")
    if config["output_mode"] not in OUTPUT_MODES:
        raise ConfigError(f"Unbekannter output_mode: {config['output_mode']}")
    return config, warnings


def is_seconds(value):
    """True for a number of seconds >= 0 (True/False do not count as numbers)."""
    return type(value) in (int, float) and value >= 0


def prepare_retry(raw_retry):
    """Check the block 'retry' and fill in missing lists with the defaults."""
    if not isinstance(raw_retry, dict):
        raise ConfigError(f"'retry' muss ein Block mit Wartezeiten sein: {raw_retry!r}")
    unknown = set(raw_retry) - set(RETRY_DEFAULTS)
    if unknown:
        raise ConfigError(f"Unbekannte Einträge in 'retry': {', '.join(sorted(unknown))}. "
                          f"Erlaubt: {', '.join(RETRY_DEFAULTS)}")
    retry = {}
    for key, default in RETRY_DEFAULTS.items():
        waits = raw_retry.get(key, default)
        if not isinstance(waits, list) or not all(is_seconds(wait) for wait in waits):
            raise ConfigError(f"'retry.{key}' muss eine Liste von Sekunden (>= 0) sein: {waits!r}")
        retry[key] = list(waits)
    return retry


def load_config(path, environ=os.environ):
    return prepare_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")), environ)


def repetition_seeds(config):
    """The seed of each repetition: 'seeds' as listed, or 'seed' for all of them."""
    if "seeds" in config:
        return list(config["seeds"])
    return [config["seed"]] * config["repetitions"]


def seeds_text(config):
    """Seeds for the screen, e.g. '42, 43, 44 (je Wiederholung)' or '42'."""
    if "seeds" in config:
        return f"{', '.join(str(seed) for seed in config['seeds'])} (je Wiederholung)"
    return str(config["seed"])


def chat_options(config, repetition=1):
    """Translate the configuration into chat options for one call of this repetition."""
    # JSON only; the structure comes from the prompt. The client forwards these
    # keys unchanged to Gemini's GenerateContentConfig.
    options = {
        "response_mime_type": "application/json",
        "temperature": config["temperature"],  # always sent (stage E4)
        "seed": repetition_seeds(config)[repetition - 1],
    }
    if config["reasoning_effort"] is not None:
        # Gemini has no "reasoning_effort"; its equivalent is the thinking level
        level = types.ThinkingLevel[config["reasoning_effort"].upper()]
        options["thinking_config"] = {"thinking_level": level}
    return options


def sent_options(options):
    """The options as sent, in a form that can be written to YAML."""
    return {
        "response_mime_type": options["response_mime_type"],
        "temperature": options.get("temperature", "not sent"),
        "seed": options.get("seed", "not sent"),
        "thinking_level": (
            options["thinking_config"]["thinking_level"].value
            if "thinking_config" in options
            else "not sent (model default)"
        ),
    }


# ---------------------------------------------------------------- cost

def load_price(model):
    """Return the price entry of the model, or None if it is not in prices.yaml."""
    prices = yaml.safe_load(PRICES_FILE.read_text(encoding="utf-8"))
    return prices.get(model)


def estimated_cost(input_tokens, output_tokens, price):
    """Estimated cost in USD of one call (output_tokens: assumed, incl. thinking)."""
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000


def actual_cost(tokens, price):
    """Cost in USD from the token counts of the API. Thinking tokens count as output.

    If the cache read price is unknown (null), cached tokens are charged at the
    full input price, so the result is an upper limit.
    """
    cached = tokens["cached"] or 0
    uncached_input = (tokens["input"] or 0) - cached
    output = (tokens["output"] or 0) + (tokens["reasoning"] or 0)
    cache_price = price["cache_read"] if price["cache_read"] is not None else price["input"]
    return (
        uncached_input * price["input"] + cached * cache_price + output * price["output"]
    ) / 1_000_000


def add_tokens(total, tokens):
    """Add the token counts of one attempt to the total (every attempt is billed)."""
    if tokens is None:
        return total
    if total is None:
        total = {key: 0 for key in tokens}
    return {key: (total[key] or 0) + (tokens[key] or 0) for key in total}


# ---------------------------------------------------------------- helpers

def ask_confirmation(question):
    answer = input(f"{question} [j/n] ").strip().lower()
    return answer == "j"


def save_text(folder, name, text):
    (folder / name).write_text(text, encoding="utf-8", newline="\n")


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------- one repetition

def is_overload(exception):
    """True if the API reports overload: 503 UNAVAILABLE or 429 RESOURCE_EXHAUSTED.

    The framework wraps Gemini's error in its own exception, so the wrapped
    exceptions are checked too (status code, or the status word in the text).
    """
    current = exception
    for _ in range(5):
        if current is None:
            return False
        if getattr(current, "code", None) in OVERLOAD_CODES:
            return True
        if any(word in str(current) for word in OVERLOAD_WORDS):
            return True
        current = current.__cause__ or current.__context__
    return False


def call_with_retries(client, prompt, options, config, rep_dir, sleep):
    """Call the model; retry on overload, timeout, invalid JSON, schema errors or API errors.

    Waiting times come from config['retry']: overload uses 'overload_waits_s',
    all other errors use 'other_waits_s'. Each list entry allows one new attempt;
    the two lists are counted separately. Since stage E6, an answer with valid
    JSON that breaks the schema is a response_error and is retried as well; the
    raw answer and validation report of every such attempt stay in rep_dir
    (attempt_<n>_raw_response.txt, attempt_<n>_validation.txt), so the number
    of schema errors can still be evaluated.
    Returns (answer, data, errors, attempts, aborted). answer is None if no
    attempt returned text; aborted describes a Ctrl+C by the user, else None.
    """
    attempts = []
    retries_used = {OVERLOAD: 0, "other": 0}
    answer = data = errors = None
    wait = None  # waiting time before the next attempt (None: no wait)
    number = 0
    while True:
        number += 1
        if wait is not None:
            print(f"  Neuer Versuch {number} in {wait} s ...", flush=True)
            try:
                sleep(wait)
            except KeyboardInterrupt:
                return None, None, None, attempts, f"während der Wartezeit vor Versuch {number}"

        started_at = now()
        start = time.perf_counter()
        answer, data, errors, reason, error_type = None, None, None, None, None
        try:
            answer = client.generate(prompt, options, config["timeout_seconds"])
        except KeyboardInterrupt:
            attempts.append({
                "attempt": number, "started_at": started_at,
                "duration_seconds": round(time.perf_counter() - start, 1),
                "wait_before_seconds": wait, "outcome": "aborted", "error_type": None,
                "reason": "Abbruch durch Benutzer (Ctrl+C)", "schema_errors": None,
                "model_version": None,
                "tokens": None,
            })
            return None, None, None, attempts, f"während Versuch {number}"
        except TimeoutError:
            error_type = TIMEOUT
            reason = f"Zeitüberschreitung: keine Antwort nach {config['timeout_seconds']} s"
        except Exception as exception:  # any API error, in plain form
            error_type = OVERLOAD if is_overload(exception) else OTHER_ERROR
            label = "Überlastung" if error_type == OVERLOAD else "API-Fehler"
            reason = f"{label}: {type(exception).__name__}: {exception}"
        else:
            data, errors = validate_response(answer["text"] or "")
            if data is None:  # not even valid JSON
                error_type = RESPONSE_ERROR
                reason = f"Ungültiges JSON: {errors[0]}"
                save_text(rep_dir, f"attempt_{number}_raw_response.txt", answer["text"] or "")
            elif errors:  # valid JSON, but breaks the output schema (stage E6: retried)
                error_type = RESPONSE_ERROR
                reason = f"Schemafehler ({len(errors)}): {errors[0]}"
                # kept for every attempt, so the number of schema errors can be evaluated
                save_text(rep_dir, f"attempt_{number}_raw_response.txt", answer["text"] or "")
                save_text(rep_dir, f"attempt_{number}_validation.txt", validation_report(errors))

        attempts.append({
            "attempt": number,
            "started_at": started_at,
            "duration_seconds": round(time.perf_counter() - start, 1),
            "wait_before_seconds": wait,
            "outcome": "ok" if reason is None else "error",
            "error_type": error_type,  # overload | timeout | response_error | other_error
            "reason": reason,
            # number of schema errors if the answer was JSON but broke the schema, else None
            "schema_errors": len(errors) if data is not None and errors else None,
            "model_version": answer["model_version"] if answer else None,
            "tokens": answer["tokens"] if answer else None,
        })
        print(f"  Versuch {number}: {'ok' if reason is None else reason}", flush=True)
        if reason is None:
            return answer, data, errors, attempts, None

        # Which list of waiting times applies, and is an entry left?
        group = OVERLOAD if error_type == OVERLOAD else "other"
        waits = config["retry"][f"{group}_waits_s"]
        if retries_used[group] >= len(waits):
            print("  Keine weiteren Neuversuche für diese Fehlerart.", flush=True)
            return answer, data, errors, attempts, None
        wait = waits[retries_used[group]]
        retries_used[group] += 1


def run_repetition(number, client, prompt, options, config, run_dir, context, sleep):
    """One repetition: call, validate, apply the rules, save. Returns one summary row."""
    rep_dir = run_dir / f"rep_{number:02d}"
    rep_dir.mkdir()
    seed = repetition_seeds(config)[number - 1]
    if "seed" in options:  # not there if the client does not support it
        options = dict(options, seed=seed)
    print(f"Wiederholung {number} von {config['repetitions']}   Seed: {seed}", flush=True)

    started_at = now()
    start = time.perf_counter()
    answer, data, errors, attempts, aborted = call_with_retries(
        client, prompt, options, config, rep_dir, sleep
    )
    duration = round(time.perf_counter() - start, 1)

    # status: valid = schema ok; invalid = the last attempt was JSON but broke
    # the schema (all new attempts used up); failed = the last attempt failed
    # otherwise; aborted = stopped by the user (Ctrl+C)
    rules_result = None
    schema_error_attempts = sum(1 for a in attempts if a.get("schema_errors"))
    if aborted:
        status = "aborted"
        save_text(rep_dir, "validation.txt", f"abgebrochen durch Benutzer (Ctrl+C) {aborted}\n")
    elif attempts[-1]["outcome"] == "error" and not attempts[-1]["schema_errors"]:
        status = "failed"
        save_text(rep_dir, "validation.txt", f"fehlgeschlagen\n- {attempts[-1]['reason']}\n")
    else:
        save_text(rep_dir, "raw_response.txt", answer["text"])  # unchanged
        # consistency screening <-> findings: warnings only, the answer stays valid
        warnings_consistency = None if errors else consistency_warnings(data, load_catalog())
        # design violation / contradiction without change_id: warning only (E5b round 3)
        warnings_change = None if errors else change_id_warnings(data)
        save_text(rep_dir, "validation.txt",
                  validation_report(errors, warnings_consistency, warnings_change))
        status = "invalid" if errors else "valid"
        if status == "valid":
            save_text(rep_dir, "output.json", answer["text"])
            # Stage E3: the code derives severities and the rule label (no ground truth here)
            rules_result = case_metrics(data, load_catalog())
            save_text(rep_dir, "rules_result.json",
                      json.dumps(rules_result, indent=2, ensure_ascii=False) + "\n")

    warnings = list(context["warnings"])
    if aborted:
        warnings.append(f"Abbruch durch Benutzer (Ctrl+C) {aborted}")
    for attempt in attempts:
        if attempt["error_type"] == TIMEOUT or attempt["outcome"] == "aborted":
            what = "Zeitüberschreitung" if attempt["error_type"] == TIMEOUT else "abgebrochen"
            warnings.append(
                f"Versuch {attempt['attempt']}: {what}, Tokens unbekannt "
                "(der Aufruf wird möglicherweise trotzdem verrechnet; nicht in den Kosten)"
            )
        reported = attempt["model_version"]
        if reported and reported != config["model"]:
            warnings.append(
                f"Versuch {attempt['attempt']}: Modell angefragt {config['model']}, "
                f"laut API {reported}"
            )

    tokens = None
    for attempt in attempts:
        tokens = add_tokens(tokens, attempt["tokens"])
    price = context["price"]
    cost = round(actual_cost(tokens, price), 4) if tokens and price else None
    if cost is not None and tokens["cached"] and price["cache_read"] is None:
        warnings.append(
            f"Cache-Lesepreis unbekannt: {tokens['cached']} Cache-Token zum Input-Preis "
            "gerechnet, Kosten sind eine Obergrenze"
        )

    run_info = {
        "run_id": run_dir.name,
        "batch_id": context["batch_id"],  # None for a single run (run_v1)
        "repetition": number,
        "variant": config["variant"],
        "started_at": started_at,
        "duration_seconds": duration,
        "git": context["git"],
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
        "seed": seed,  # seed of this repetition (also in sent_options)
        "schema_error_attempts": schema_error_attempts,  # attempts with valid JSON, schema broken
        "config": config,  # as used, with defaults filled in
        "provider": config["provider"],
        "model_requested": config["model"],
        "model_version": answer["model_version"] if answer else None,
        "response_id": answer["response_id"] if answer else None,
        "finish_reason": answer["finish_reason"] if answer else None,
        "sent_options": sent_options(options),
        "prompt_sha256": context["prompt_sha256"],
        "prompt_files_sha256": context["prompt_files_sha256"],
        "input_files_sha256": context["input_files_sha256"],
        "packages": context["packages"],
        "status": status,
        "valid": status == "valid",
        "attempts": attempts,
        "tokens": tokens,  # sum over all attempts
        "price_usd_per_million": price,
        "cost_estimate": context["cost_estimate"],  # before the call, incl. assumed output
        "cost_usd": cost,
        "warnings": warnings,
        "sizes": context["sizes"],
    }
    save_text(rep_dir, "run_info.yaml", yaml.safe_dump(run_info, sort_keys=False, allow_unicode=True))

    label_text = rules_result["rule_label"] if rules_result else "–"
    print(f"  Status: {status}   Label (Regel): {label_text}")
    for warning in warnings[len(context["warnings"]):]:
        print(f"  WARNUNG: {warning}")

    findings = data.get("findings") if isinstance(data, dict) else None
    return {
        "repetition": number,
        "seed": seed,
        "status": status,
        "valid": status == "valid",
        "rule_label": rules_result["rule_label"] if rules_result else None,
        "model_label": data.get("label") if isinstance(data, dict) else None,
        "findings": len(findings) if isinstance(findings, list) else None,
        "attempts": len(attempts),
        "schema_error_attempts": schema_error_attempts,
        "tokens": tokens,
        "cost_usd": cost,
        "duration_seconds": duration,
    }


# ---------------------------------------------------------------- the whole run

def label_stability(rows):
    """Share of repetitions with the most frequent rule label.

    The denominator is all repetitions: a failed or invalid repetition has no
    rule label and therefore counts as not matching.
    """
    labels = [row["rule_label"] for row in rows if row["rule_label"] is not None]
    if not labels:
        return None, None
    label, count = Counter(labels).most_common(1)[0]
    return label, round(count / len(rows), 3)


def aborted_row(number, seed):
    """Summary row of a repetition that was stopped outside a model call."""
    return {"repetition": number, "seed": seed, "status": "aborted", "valid": False,
            "rule_label": None, "model_label": None, "findings": None, "attempts": 0,
            "schema_error_attempts": 0, "tokens": None, "cost_usd": None,
            "duration_seconds": None}


def new_run_id():
    """Time stamp up to milliseconds, e.g. 2026-12-30_010652_779."""
    return datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")[:-3]


def prepare_case(config, client, git, config_warnings=()):
    """Build the prompt of one case and estimate the cost. No call, nothing saved.

    Returns a plan (dict) for execute_case. Used by run_case and run_batch.
    """
    options = chat_options(config)
    warnings = list(config_warnings)
    if git["dirty"]:
        warnings.append(f"Nicht committete Änderungen (--allow-dirty): {git['changed_files']}")
    for name in client.unsupported_options(options):
        warnings.append(f"Option '{name}' wird vom Client nicht unterstützt und nicht gesendet")
        del options[name]

    # Build the prompt (same order as in E1). Diagrams of the chosen format are
    # part of the prompt, so they are part of the input estimate as well.
    parts = build_parts(config)
    prompt = "".join(text for _, text in parts)
    input_tokens_estimated = estimate_tokens(len(prompt))

    price = load_price(config["model"])
    if price is None:
        warnings.append(f"Kein Preis für {config['model']} in config/prices.yaml")
    output_tokens = config["assumed_output_tokens"]
    cost_per_call = (round(estimated_cost(input_tokens_estimated, output_tokens, price), 4)
                     if price else None)
    return {
        "options": options,
        "warnings": warnings,
        "parts": parts,
        "prompt": prompt,
        "price": price,
        "cost_estimate": {
            "input_tokens_estimated": input_tokens_estimated,
            "assumed_output_tokens": output_tokens,
            "cost_usd_per_call": cost_per_call,  # None if the price is unknown
        },
    }


def run_case(config, client, git, config_warnings=(), results_dir=RESULTS_DIR,
             confirm=ask_confirmation, sleep=time.sleep):
    """Run all repetitions of one case. Returns the run folder, or None if cancelled."""
    # 1. Build the prompt and estimate the cost
    plan = prepare_case(config, client, git, config_warnings)
    estimate = plan["cost_estimate"]
    repetitions = config["repetitions"]
    print(f"Fall: {config['case_folder']}   Format: {config['format']}   "
          f"Anbieter: {config['provider']}   Modell: {config['model']}")
    retry = config["retry"]
    print(f"Temperatur: {config['temperature']}   Seed: {seeds_text(config)}   "
          f"Wiederholungen: {repetitions}   Pause dazwischen: "
          f"{config['pause_between_repetitions_s']} s   Zeitgrenze: {config['timeout_seconds']} s")
    print(f"Neuversuche: bei Überlastung bis {len(retry['overload_waits_s'])} "
          f"(Wartezeiten {retry['overload_waits_s']} s), sonst bis {len(retry['other_waits_s'])} "
          f"(Wartezeiten {retry['other_waits_s']} s)")
    print(f"Prompt: {len(plan['prompt']):,} Zeichen, "
          f"ca. {estimate['input_tokens_estimated']:,} Token (Schätzung)")
    for warning in plan["warnings"]:
        print(f"WARNUNG: {warning}")

    # 2. Estimated cost for all repetitions and one confirmation
    cost = estimate["cost_usd_per_call"]
    if cost is None:
        print(f"WARNUNG: kein Preis für {config['model']} in config/prices.yaml; Kosten unbekannt.")
    else:
        print(
            f"Geschätzte Kosten: {repetitions} × {cost:.3f} = {repetitions * cost:.3f} USD "
            f"(je Aufruf Input ca. {estimate['input_tokens_estimated']:,} Token, Output angenommen "
            f"{estimate['assumed_output_tokens']:,} Token; Neuversuche kämen dazu)"
        )
    if not confirm(f"{repetitions} Aufruf(e) starten?"):
        print("Abgebrochen, kein Aufruf, nichts gespeichert.")
        return None

    # 3. Run folder (never overwrite a run), repetitions, summary
    run_dir = Path(results_dir) / new_run_id()
    summary = execute_case(config, client, git, plan, run_dir, sleep)
    print_summary(summary, run_dir)
    return run_dir


def execute_case(config, client, git, plan, run_dir, sleep=time.sleep, batch_id=None):
    """All repetitions of one case into run_dir (must not exist yet). Returns the summary.

    Writes prompt.txt, rep_nn/ and summary.json. Ctrl+C during the repetitions
    is caught: the summary then has run_status 'aborted'. Used by run_case and
    run_batch (batch_id is logged in run_info.yaml and summary.json).
    """
    run_dir.mkdir(parents=True)  # fails if the folder already exists
    run_id = run_dir.name
    prompt = plan["prompt"]
    options = plan["options"]
    repetitions = config["repetitions"]
    save_text(run_dir, "prompt.txt", prompt)  # identical for all repetitions

    context = {
        "git": git,
        "batch_id": batch_id,
        "warnings": plan["warnings"],
        "price": plan["price"],
        "cost_estimate": plan["cost_estimate"],
        "prompt_sha256": sha256_text(prompt),
        "prompt_files_sha256": prompt_checksums(PROMPT_FILES),
        "input_files_sha256": input_checksums(input_files(config)),
        "packages": package_versions(),
        "sizes": measure_parts(plan["parts"]),
    }

    # 4. Repetitions, with a pause in between. Ctrl+C stops the run, but the
    # repetitions so far and the current one (as 'aborted') are still summarised.
    rows = []
    aborted = False
    number = 0
    try:
        for number in range(1, repetitions + 1):
            pause = config["pause_between_repetitions_s"]
            if number > 1 and pause > 0:
                print(f"Pause {pause} s vor Wiederholung {number} ...", flush=True)
                sleep(pause)
            row = run_repetition(number, client, prompt, options, config, run_dir, context, sleep)
            rows.append(row)
            if row["status"] == "aborted":
                aborted = True
                break
    except KeyboardInterrupt:
        # Ctrl+C outside a model call, e.g. during the pause or while saving
        aborted = True
        started = (run_dir / f"rep_{number:02d}").exists()
        if started and not any(row["repetition"] == number for row in rows):
            rows.append(aborted_row(number, repetition_seeds(config)[number - 1]))
    if aborted:
        print("\nLauf durch Benutzer abgebrochen (Ctrl+C).")

    # 5. Summary
    most_common, share = label_stability(rows)
    costs = [row["cost_usd"] for row in rows if row["cost_usd"] is not None]
    summary = {
        "run_id": run_id,
        "batch_id": batch_id,
        "run_status": "aborted" if aborted else "completed",
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
        "provider": config["provider"],
        "model_requested": config["model"],
        "temperature": config["temperature"],
        "seed": config.get("seed"),  # None if 'seeds' is used
        "seeds": repetition_seeds(config),  # seed of each repetition, in order
        "prompt_sha256": context["prompt_sha256"],
        "git_commit": git["commit"],
        "dirty": git["dirty"],
        "repetitions": repetitions,  # as planned
        "repetitions_started": len(rows),
        "valid_repetitions": sum(row["valid"] for row in rows),
        "invalid_repetitions": sum(row["status"] == "invalid" for row in rows),
        "failed_repetitions": sum(row["status"] == "failed" for row in rows),
        "schema_error_attempts": sum(row["schema_error_attempts"] for row in rows),
        "aborted_repetitions": sum(row["status"] == "aborted" for row in rows),
        "rule_label_most_common": most_common,
        "rule_label_agreement": share,
        "cost_estimate": plan["cost_estimate"],
        "cost_usd_total": round(sum(costs), 4) if costs else None,
        "per_repetition": rows,
    }
    save_text(run_dir, "summary.json", json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    return summary


def print_summary(summary, run_dir):
    print("\nZusammenfassung")
    print(f"{'Wdh.':<6}{'Status':<9}{'Regel-Label':<22}{'Modell-Label':<22}{'Befunde':>8}"
          f"{'Versuche':>10}{'Kosten':>10}")
    for row in summary["per_repetition"]:
        cost = f"{row['cost_usd']:.4f}" if row["cost_usd"] is not None else "–"
        print(f"{row['repetition']:<6}{row['status']:<9}{str(row['rule_label']):<22}"
              f"{str(row['model_label']):<22}{str(row['findings']):>8}{row['attempts']:>10}"
              f"{cost:>10}")
    if summary["run_status"] == "aborted":
        print(f"ABGEBROCHEN: {summary['repetitions_started']} von {summary['repetitions']} "
              "Wiederholungen begonnen")
    print(f"Gültig: {summary['valid_repetitions']} von {summary['repetitions']}   "
          f"Häufigstes Regel-Label: {summary['rule_label_most_common']} "
          f"(Anteil {summary['rule_label_agreement']})")
    if summary["cost_usd_total"] is not None:
        print(f"Kosten total: {summary['cost_usd_total']:.4f} USD")
    print(f"Gespeichert: {run_dir}")


def main():
    parser = argparse.ArgumentParser(description="V1: one case, n repetitions")
    parser.add_argument("--config", required=True, help="run configuration (YAML)")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run despite uncommitted changes in src/, prompts/, schemas/, config/")
    arguments = parser.parse_args()

    load_dotenv(PROJECT_ROOT / ".env")  # GOOGLE_API_KEY (and GOOGLE_MODEL as fallback)
    try:
        config, config_warnings = load_config(arguments.config)
        git = check_code_state(arguments.allow_dirty)
        client = make_client(config)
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
        run_case(config, client, git, config_warnings)
    except KeyboardInterrupt:  # Ctrl+C before the run folder exists (e.g. at the question)
        sys.exit("\nAbgebrochen, nichts gespeichert.")


if __name__ == "__main__":
    main()
