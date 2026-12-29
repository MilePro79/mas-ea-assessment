"""Variant V1 (single agent): one case, n repetitions, check and save every answer.

Start: uv run python -m mas_assess.run_v1 --config config/runs/e4_v1_repro.yaml
       (option --allow-dirty: run despite uncommitted changes, for development)

Steps: check the configuration -> check the code state (git) -> build the prompt
-> show the estimated cost for all repetitions and ask j/n -> per repetition one
call, retried on API error, timeout or invalid JSON -> validate the answer ->
derive the rule label (rules.py) -> save everything in results/<run_id>/rep_nn/
-> summary.json. The comparison with the ground truth runs separately
(evaluate_run.py on a rep_nn folder).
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
from mas_assess.validate import validate_response, validation_report

PRICES_FILE = PROJECT_ROOT / "config" / "prices.yaml"
# For the cost estimate before the call. E2 showed about 10'000 output tokens
# (answer plus thinking tokens), so 5'000 was too low.
ASSUMED_OUTPUT_TOKENS = 10_000
OUTPUT_MODES = ["json_mode"]  # see config: no schema is sent to the API

# Values used when the run configuration does not set them (stage E4).
# temperature 1.0: Google recommends 1.0 for Gemini 3; lower values can cause
# loops or worse results (decision of 29.12.2026, comparison in the pilot study)
DEFAULTS = {"provider": "gemini", "temperature": 1.0, "seed": 42, "repetitions": 1,
            "max_retries": 2}
# Waiting time before the 2nd, 3rd, ... attempt; the last value is reused
RETRY_WAIT_SECONDS = [5, 15]


class ConfigError(Exception):
    """The run configuration is incomplete or has a value that is not allowed."""


# ---------------------------------------------------------------- configuration

def prepare_config(raw_config, environ=os.environ):
    """Check the configuration and fill in defaults. Returns (config, warnings).

    The returned config is the configuration as used; it is logged unchanged.
    """
    config = dict(raw_config)
    warnings = []

    for key, default in DEFAULTS.items():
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
    if type(config["seed"]) is not int:
        raise ConfigError(f"'seed' muss eine ganze Zahl sein: {config['seed']!r}")
    if type(config["repetitions"]) is not int or config["repetitions"] < 1:
        raise ConfigError(f"'repetitions' muss eine ganze Zahl >= 1 sein: {config['repetitions']!r}")
    if type(config["max_retries"]) is not int or config["max_retries"] < 0:
        raise ConfigError(f"'max_retries' muss eine ganze Zahl >= 0 sein: {config['max_retries']!r}")
    if config["output_mode"] not in OUTPUT_MODES:
        raise ConfigError(f"Unbekannter output_mode: {config['output_mode']}")
    return config, warnings


def load_config(path, environ=os.environ):
    return prepare_config(yaml.safe_load(Path(path).read_text(encoding="utf-8")), environ)


def chat_options(config):
    """Translate the configuration into chat options for one call."""
    # JSON only; the structure comes from the prompt. The client forwards these
    # keys unchanged to Gemini's GenerateContentConfig.
    options = {
        "response_mime_type": "application/json",
        "temperature": config["temperature"],  # always sent (stage E4)
        "seed": config["seed"],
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


def estimated_cost(input_tokens, price):
    return (input_tokens * price["input"] + ASSUMED_OUTPUT_TOKENS * price["output"]) / 1_000_000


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

def call_with_retries(client, prompt, options, config, rep_dir, retry_waits, sleep):
    """Call the model; retry on API error, timeout or invalid JSON (max_retries times).

    Answers with valid JSON that break the schema are not retried: whether the
    model follows the schema is part of what is measured.
    Returns (answer, data, errors, attempts); answer is None if no attempt
    returned text.
    """
    attempts = []
    answer = data = errors = None
    for number in range(1, config["max_retries"] + 2):
        if number > 1:
            wait = retry_waits[min(number - 2, len(retry_waits) - 1)]
            print(f"  Neuer Versuch {number} in {wait} s ...", flush=True)
            sleep(wait)

        started_at = now()
        start = time.perf_counter()
        answer, data, errors, reason = None, None, None, None
        try:
            answer = client.generate(prompt, options, config["timeout_seconds"])
        except TimeoutError:
            reason = f"Timeout: keine Antwort nach {config['timeout_seconds']} s"
        except Exception as exception:  # any API error, in plain form
            reason = f"API-Fehler: {type(exception).__name__}: {exception}"
        else:
            data, errors = validate_response(answer["text"] or "")
            if data is None:  # not even valid JSON
                reason = f"Ungültiges JSON: {errors[0]}"
                save_text(rep_dir, f"attempt_{number}_raw_response.txt", answer["text"] or "")

        attempts.append({
            "attempt": number,
            "started_at": started_at,
            "duration_seconds": round(time.perf_counter() - start, 1),
            "outcome": "ok" if reason is None else "error",
            "reason": reason,
            "model_version": answer["model_version"] if answer else None,
            "tokens": answer["tokens"] if answer else None,
        })
        print(f"  Versuch {number}: {'ok' if reason is None else reason}", flush=True)
        if reason is None:
            break
    return answer, data, errors, attempts


def run_repetition(number, client, prompt, options, config, run_dir, context, retry_waits, sleep):
    """One repetition: call, validate, apply the rules, save. Returns one summary row."""
    rep_dir = run_dir / f"rep_{number:02d}"
    rep_dir.mkdir()
    print(f"Wiederholung {number} von {config['repetitions']}", flush=True)

    started_at = now()
    start = time.perf_counter()
    answer, data, errors, attempts = call_with_retries(
        client, prompt, options, config, rep_dir, retry_waits, sleep
    )
    duration = round(time.perf_counter() - start, 1)

    # status: valid = schema ok; invalid = JSON but schema errors; failed = all attempts failed
    rules_result = None
    if attempts[-1]["outcome"] == "error":
        status = "failed"
        save_text(rep_dir, "validation.txt", f"fehlgeschlagen\n- {attempts[-1]['reason']}\n")
    else:
        save_text(rep_dir, "raw_response.txt", answer["text"])  # unchanged
        save_text(rep_dir, "validation.txt", validation_report(errors))
        status = "invalid" if errors else "valid"
        if status == "valid":
            save_text(rep_dir, "output.json", answer["text"])
            # Stage E3: the code derives severities and the rule label (no ground truth here)
            rules_result = case_metrics(data, load_catalog())
            save_text(rep_dir, "rules_result.json",
                      json.dumps(rules_result, indent=2, ensure_ascii=False) + "\n")

    warnings = list(context["warnings"])
    for attempt in attempts:
        if attempt["reason"] and attempt["reason"].startswith("Timeout"):
            warnings.append(
                f"Versuch {attempt['attempt']}: Zeitüberschreitung, Tokens unbekannt "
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
        "repetition": number,
        "variant": config["variant"],
        "started_at": started_at,
        "duration_seconds": duration,
        "git": context["git"],
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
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
        "status": status,
        "valid": status == "valid",
        "rule_label": rules_result["rule_label"] if rules_result else None,
        "model_label": data.get("label") if isinstance(data, dict) else None,
        "findings": len(findings) if isinstance(findings, list) else None,
        "attempts": len(attempts),
        "tokens": tokens,
        "cost_usd": cost,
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


def run_case(config, client, git, config_warnings=(), results_dir=RESULTS_DIR,
             confirm=ask_confirmation, retry_waits=RETRY_WAIT_SECONDS, sleep=time.sleep):
    """Run all repetitions of one case. Returns the run folder, or None if cancelled."""
    options = chat_options(config)
    warnings = list(config_warnings)
    if git["dirty"]:
        warnings.append(f"Nicht committete Änderungen (--allow-dirty): {git['changed_files']}")
    for name in client.unsupported_options(options):
        warnings.append(f"Option '{name}' wird vom Client nicht unterstützt und nicht gesendet")
        del options[name]

    # 1. Build the prompt (same order as in E1) and checksums
    parts = build_parts(config)
    prompt = "".join(text for _, text in parts)
    input_tokens_estimated = estimate_tokens(len(prompt))
    repetitions = config["repetitions"]
    print(f"Fall: {config['case_folder']}   Format: {config['format']}   "
          f"Anbieter: {config['provider']}   Modell: {config['model']}")
    print(f"Temperatur: {config['temperature']}   Seed: {config['seed']}   "
          f"Wiederholungen: {repetitions}   max. Neuversuche: {config['max_retries']}")
    print(f"Prompt: {len(prompt):,} Zeichen, ca. {input_tokens_estimated:,} Token (Schätzung)")
    for warning in warnings:
        print(f"WARNUNG: {warning}")

    # 2. Estimated cost for all repetitions and one confirmation
    price = load_price(config["model"])
    if price is None:
        print(f"WARNUNG: kein Preis für {config['model']} in config/prices.yaml; Kosten unbekannt.")
        warnings.append(f"Kein Preis für {config['model']} in config/prices.yaml")
    else:
        cost = estimated_cost(input_tokens_estimated, price)
        print(
            f"Geschätzte Kosten: {repetitions} × {cost:.3f} = {repetitions * cost:.3f} USD "
            f"(je Aufruf Input ca. {input_tokens_estimated:,} Token, Output angenommen "
            f"{ASSUMED_OUTPUT_TOKENS:,} Token; Neuversuche kämen dazu)"
        )
    if not confirm(f"{repetitions} Aufruf(e) starten?"):
        print("Abgebrochen, kein Aufruf, nichts gespeichert.")
        return None

    # 3. Prepare the run folder (never overwrite a run)
    run_id = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")[:-3]
    run_dir = Path(results_dir) / run_id
    run_dir.mkdir(parents=True)
    save_text(run_dir, "prompt.txt", prompt)  # identical for all repetitions

    context = {
        "git": git,
        "warnings": warnings,
        "price": price,
        "prompt_sha256": sha256_text(prompt),
        "prompt_files_sha256": prompt_checksums(PROMPT_FILES),
        "input_files_sha256": input_checksums(input_files(config)),
        "packages": package_versions(),
        "sizes": measure_parts(parts),
    }

    # 4. Repetitions
    rows = [
        run_repetition(number, client, prompt, options, config, run_dir, context, retry_waits, sleep)
        for number in range(1, repetitions + 1)
    ]

    # 5. Summary
    most_common, share = label_stability(rows)
    costs = [row["cost_usd"] for row in rows if row["cost_usd"] is not None]
    summary = {
        "run_id": run_id,
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
        "provider": config["provider"],
        "model_requested": config["model"],
        "temperature": config["temperature"],
        "seed": config["seed"],
        "prompt_sha256": context["prompt_sha256"],
        "git_commit": git["commit"],
        "dirty": git["dirty"],
        "repetitions": repetitions,
        "valid_repetitions": sum(row["valid"] for row in rows),
        "failed_repetitions": sum(row["status"] == "failed" for row in rows),
        "rule_label_most_common": most_common,
        "rule_label_agreement": share,
        "cost_usd_total": round(sum(costs), 4) if costs else None,
        "per_repetition": rows,
    }
    save_text(run_dir, "summary.json", json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print_summary(summary, run_dir)
    return run_dir


def print_summary(summary, run_dir):
    print("\nZusammenfassung")
    print(f"{'Wdh.':<6}{'Status':<9}{'Regel-Label':<22}{'Modell-Label':<22}{'Befunde':>8}"
          f"{'Versuche':>10}{'Kosten':>10}")
    for row in summary["per_repetition"]:
        cost = f"{row['cost_usd']:.4f}" if row["cost_usd"] is not None else "–"
        print(f"{row['repetition']:<6}{row['status']:<9}{str(row['rule_label']):<22}"
              f"{str(row['model_label']):<22}{str(row['findings']):>8}{row['attempts']:>10}"
              f"{cost:>10}")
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
    run_case(config, client, git, config_warnings)


if __name__ == "__main__":
    main()
