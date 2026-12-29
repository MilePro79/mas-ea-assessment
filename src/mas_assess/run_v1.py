"""Variant V1 (single agent): one case, one call to Gemini, check and save the answer.

Start: uv run python -m mas_assess.run_v1 --config config/runs/e2_v1_single.yaml

Steps: build the prompt -> show the estimated cost and ask j/n -> one call
(no automatic retry) -> validate the answer -> derive the rule label (rules.py)
-> save everything in results/<run_id>/. The comparison with the ground truth
runs separately (evaluate_run.py).
"""

import argparse
import asyncio
import hashlib
import json
import os
import time
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import yaml
from agent_framework import Agent
from agent_framework.gemini import GeminiChatClient
from dotenv import load_dotenv
from google.genai import types

from mas_assess.loader import PROJECT_ROOT
from mas_assess.prompt_builder import (
    RESULTS_DIR,
    build_parts,
    estimate_tokens,
    git_output,
    measure_parts,
)
from mas_assess.rules import case_metrics, load_catalog
from mas_assess.validate import validate_response, validation_report

PRICES_FILE = PROJECT_ROOT / "config" / "prices.yaml"
ASSUMED_OUTPUT_TOKENS = 5000  # for the cost estimate before the call
OUTPUT_MODES = ["json_mode"]  # see config: no schema is sent to the API


def chat_options(config):
    """Translate the configuration into Gemini chat options for one call."""
    if config["output_mode"] not in OUTPUT_MODES:
        raise ValueError(f"Unknown output_mode: {config['output_mode']}")
    # JSON only; the structure comes from the prompt. The client forwards this
    # key unchanged to Gemini's GenerateContentConfig.
    options = {"response_mime_type": "application/json"}
    if config["temperature"] is not None:
        options["temperature"] = config["temperature"]
    if config["reasoning_effort"] is not None:
        # Gemini has no "reasoning_effort"; its equivalent is the thinking level
        level = types.ThinkingLevel[config["reasoning_effort"].upper()]
        options["thinking_config"] = {"thinking_level": level}
    return options


def load_price(model):
    """Return the price entry of the model, or None if it is not in prices.yaml."""
    prices = yaml.safe_load(PRICES_FILE.read_text(encoding="utf-8"))
    return prices.get(model)


def estimated_cost(input_tokens, price):
    return (input_tokens * price["input"] + ASSUMED_OUTPUT_TOKENS * price["output"]) / 1_000_000


def actual_cost(tokens, price):
    """Cost in USD from the token counts of the API. Thinking tokens count as output."""
    cached = tokens["cached"] or 0
    uncached_input = (tokens["input"] or 0) - cached
    output = (tokens["output"] or 0) + (tokens["reasoning"] or 0)
    return (
        uncached_input * price["input"] + cached * price["cache_read"] + output * price["output"]
    ) / 1_000_000


def find_gemini_response(response):
    """Follow raw_representation down to Gemini's own GenerateContentResponse."""
    current = response
    for _ in range(5):
        if isinstance(current, types.GenerateContentResponse):
            return current
        current = getattr(current, "raw_representation", None)
    return None


def token_counts(gemini_response):
    """Token counts as reported by the API (None if not reported)."""
    usage = gemini_response.usage_metadata if gemini_response else None
    if usage is None:
        return None
    return {
        "input": usage.prompt_token_count,
        "output": usage.candidates_token_count,  # without thinking tokens
        "reasoning": usage.thoughts_token_count,
        "cached": usage.cached_content_token_count,  # part of input
        "total": usage.total_token_count,
    }


async def call_model(model, prompt, options, timeout_seconds):
    """One call to the model. Returns the agent response; errors are raised."""
    agent = Agent(client=GeminiChatClient(model=model))
    return await asyncio.wait_for(agent.run(prompt, options=options), timeout=timeout_seconds)


def ask_confirmation(question):
    answer = input(f"{question} [j/n] ").strip().lower()
    return answer == "j"


def save_text(run_dir, name, text):
    (run_dir / name).write_text(text, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description="V1: one case, one LLM call")
    parser.add_argument("--config", required=True, help="run configuration (YAML)")
    arguments = parser.parse_args()

    load_dotenv(PROJECT_ROOT / ".env")  # GOOGLE_API_KEY and GOOGLE_MODEL
    config = yaml.safe_load(Path(arguments.config).read_text(encoding="utf-8"))
    model = os.environ.get("GOOGLE_MODEL")
    if not model:
        print("FEHLER: GOOGLE_MODEL fehlt in .env.")
        return
    options = chat_options(config)

    # 1. Build the prompt (same order as in E1)
    parts = build_parts(config)
    prompt = "".join(text for _, text in parts)
    input_tokens_estimated = estimate_tokens(len(prompt))
    print(f"Fall: {config['case_folder']}   Format: {config['format']}   Modell: {model}")
    print(f"Prompt: {len(prompt):,} Zeichen, ca. {input_tokens_estimated:,} Token (Schätzung)")

    # 2. Estimated cost and confirmation
    price = load_price(model)
    if price is None:
        print(f"WARNUNG: kein Preis für {model} in config/prices.yaml; Kosten unbekannt.")
    else:
        cost = estimated_cost(input_tokens_estimated, price)
        print(
            f"Geschätzte Kosten: {cost:.3f} USD "
            f"(Input ca. {input_tokens_estimated:,} Token, Output angenommen {ASSUMED_OUTPUT_TOKENS:,} Token)"
        )
    if not ask_confirmation("Aufruf starten?"):
        print("Abgebrochen, kein Aufruf, nichts gespeichert.")
        return

    # 3. Prepare the run folder (never overwrite a run)
    run_id = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")[:-3]
    run_dir = RESULTS_DIR / run_id
    run_dir.mkdir(parents=True)
    save_text(run_dir, "prompt.txt", prompt)

    # 4. One call, no automatic retry
    timeout = config["timeout_seconds"]
    print(f"Sende Anfrage (max. {timeout} s) ...", flush=True)
    started_at = datetime.now().astimezone()
    start = time.perf_counter()
    response, error = None, None
    try:
        response = asyncio.run(call_model(model, prompt, options, timeout))
    except TimeoutError:
        error = f"Timeout: keine Antwort nach {timeout} s"
    except Exception as exception:  # show any error in plain form, do not crash
        error = f"{type(exception).__name__}: {exception}"
    duration = round(time.perf_counter() - start, 1)

    # 5. Validate and save the answer
    gemini_response = find_gemini_response(response)
    tokens = token_counts(gemini_response)
    data = None
    if response is None:
        save_text(run_dir, "validation.txt", f"keine Antwort\n- {error}\n")
    else:
        raw_text = response.text
        save_text(run_dir, "raw_response.txt", raw_text)  # unchanged
        data, errors = validate_response(raw_text)
        save_text(run_dir, "validation.txt", validation_report(errors))
        if not errors:
            save_text(run_dir, "output.json", raw_text)
            # Stage E3: the code derives severities and the rule label (no ground truth here)
            rules_result = case_metrics(data, load_catalog())
            save_text(run_dir, "rules_result.json", json.dumps(rules_result, indent=2, ensure_ascii=False) + "\n")

    run_info = {
        "run_id": run_id,
        "variant": config["variant"],
        "started_at": started_at.isoformat(timespec="seconds"),
        "duration_seconds": duration,
        "git_commit": git_output("rev-parse", "HEAD"),
        # true = there were uncommitted changes, so the commit alone is not enough
        "git_uncommitted_changes": bool(git_output("status", "--porcelain")),
        # Prompt version: prompt files are versioned in git; the hash identifies the sent prompt
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
        "config": config,
        "model_requested": model,
        "model_version": gemini_response.model_version if gemini_response else None,
        "response_id": gemini_response.response_id if gemini_response else None,
        "finish_reason": str(response.finish_reason) if response and response.finish_reason else None,
        "sent_options": {
            "response_mime_type": options["response_mime_type"],
            "temperature": options.get("temperature", "not sent (model default)"),
            "thinking_level": (
                options["thinking_config"]["thinking_level"].value
                if "thinking_config" in options
                else "not sent (model default)"
            ),
        },
        "packages": {name: version(name) for name in ["agent-framework-gemini", "google-genai"]},
        "tokens": tokens,
        "price_usd_per_million": price,
        "cost_usd": round(actual_cost(tokens, price), 4) if tokens and price else None,
        "valid": data is not None and (run_dir / "output.json").exists(),
        "error": error,
        "sizes": measure_parts(parts),
    }
    save_text(run_dir, "run_info.yaml", yaml.safe_dump(run_info, sort_keys=False, allow_unicode=True))

    # 6. Summary on screen
    print_summary(run_info, data, run_dir)


def print_summary(run_info, data, run_dir):
    if run_info["error"]:
        print(f"FEHLER: {run_info['error']}")
    print(f"Dauer: {run_info['duration_seconds']} s   Modellversion: {run_info['model_version']}")
    print(f"Gültig: {'ja' if run_info['valid'] else 'nein'} (siehe validation.txt)")
    if isinstance(data, dict):
        findings = data.get("findings") or []
        states = [f.get("state") for f in findings if isinstance(f, dict)]
        print(f"Änderungen: {len(data.get('changes') or [])}")
        print(
            f"Befunde: {len(findings)} (erfüllt {states.count('fulfilled')}, "
            f"verletzt {states.count('violated')})"
        )
        print(f"Label (Modell): {data.get('label')}")
    rules_file = run_dir / "rules_result.json"
    if rules_file.exists():
        rules = json.loads(rules_file.read_text(encoding="utf-8"))
        print(
            f"Label (Regel):  {rules['rule_label']}   übereinstimmend: "
            f"{'ja' if rules['labels_match'] else 'nein'}   "
            f"Abweichungen Schweregrad: {rules['severity_deviation_count']}   "
            f"ID-Fehler: {len(rules['id_errors'])}"
        )
    if run_info["tokens"]:
        t = run_info["tokens"]
        print(
            f"Token: Input {t['input']}, Output {t['output']}, Denk-Token {t['reasoning']}, "
            f"Cache {t['cached']}"
        )
    if run_info["cost_usd"] is not None:
        print(f"Kosten: {run_info['cost_usd']:.4f} USD")
    print(f"Gespeichert: {run_dir}")


if __name__ == "__main__":
    main()
