"""Build the full prompt in a fixed order, show its size and save it. No LLM call.

Start: uv run python -m mas_assess.prompt_builder --config config/runs/e1_load_test.yaml
"""

import argparse
import subprocess
from datetime import datetime
from pathlib import Path

import yaml

from mas_assess.loader import PROJECT_ROOT, load_case, load_context

PROMPTS_DIR = PROJECT_ROOT / "prompts"
RESULTS_DIR = PROJECT_ROOT / "results"

# Prompt files of variant V1 (relative to prompts/), in prompt order
READING_GUIDE_FILE = "common/01_reading_guide.md"
LABEL_RULE_FILE = "common/02_label_rule.md"
LIMITS_FILE = "common/03_limits.md"
OUTPUT_SCHEMA_FILE = "common/04_output_schema.md"
TASK_FILE = "v1/task.md"
PROMPT_FILES = [READING_GUIDE_FILE, LABEL_RULE_FILE, LIMITS_FILE, OUTPUT_SCHEMA_FILE, TASK_FILE]


def read_prompt(relative_path):
    return (PROMPTS_DIR / relative_path).read_text(encoding="utf-8")


def build_parts(config):
    """Return the prompt as a list of (title, text).

    The order is fixed because of prompt caching: stable parts first,
    the case and the task last.
    """
    context = load_context(config)
    case = load_case(config)
    case_title = case["number"].upper()

    parts = [
        ("READING GUIDE", read_prompt(READING_GUIDE_FILE)),
        ("GUARDRAILS", context["guardrails"]),
        ("PRINCIPLES", context["principles"]),
        ("LABEL RULE", read_prompt(LABEL_RULE_FILE)),
        ("LIMITS", read_prompt(LIMITS_FILE)),
        ("OUTPUT SCHEMA", read_prompt(OUTPUT_SCHEMA_FILE)),
        ("PRODUCT DESCRIPTION", context["product"]),
        ("COMPONENT DESCRIPTIONS", context["components"]),
        ("CONTEXT DIAGRAM", context["context_diagram"]),
        (f"{case_title}: DESCRIPTION", case["description"]),
        (f"{case_title}: BASELINE DIAGRAM", case["baseline_diagram"]),
        (f"{case_title}: TRANSITION STATE DIAGRAM", case["transition_diagram"]),
        (f"{case_title}: TARGET DIAGRAM", case["target_diagram"]),
        ("TASK", read_prompt(TASK_FILE)),
    ]
    # Parts that are switched off are None and are left out.
    # Each text gets its separator heading, e.g. "=== GUARDRAILS ===".
    return [
        (title, f"=== {title} ===\n\n{text.strip()}\n\n")
        for title, text in parts
        if text is not None
    ]


def estimate_tokens(characters):
    """Rough estimate: 4 characters per token."""
    return round(characters / 4)


def measure_parts(parts):
    """Return one size entry per part, plus the total as last entry."""
    sizes = [(title, len(text)) for title, text in parts]
    sizes.append(("TOTAL", sum(characters for _, characters in sizes)))
    return [
        {"part": title, "characters": characters, "tokens_estimated": estimate_tokens(characters)}
        for title, characters in sizes
    ]


def print_sizes(sizes):
    print(f"{'Teil':<28}{'Zeichen':>10}{'Token (Schätzung)':>20}")
    print("-" * 58)
    for size in sizes:
        if size["part"] == "TOTAL":
            print("-" * 58)
        print(f"{size['part']:<28}{size['characters']:>10}{size['tokens_estimated']:>20}")


def git_output(*arguments):
    result = subprocess.run(
        ["git", *arguments], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def save_run(config, parts, results_dir=RESULTS_DIR):
    """Save prompt.txt and run_info.yaml in a new folder; never overwrite a run."""
    run_id = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")[:-3]  # up to milliseconds
    run_dir = Path(results_dir) / run_id
    run_dir.mkdir(parents=True)  # fails if the folder already exists

    run_info = {
        "run_id": run_id,
        "git_commit": git_output("rev-parse", "HEAD"),
        # true = there were uncommitted changes, so the commit alone is not enough
        "git_uncommitted_changes": bool(git_output("status", "--porcelain")),
        "case_folder": f"{config['case_group']}/{config['case_folder']}",
        "format": config["format"],
        "config": config,
        "sizes": measure_parts(parts),
    }
    prompt = "".join(text for _, text in parts)
    (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    (run_dir / "run_info.yaml").write_text(
        yaml.safe_dump(run_info, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return run_dir


def main():
    parser = argparse.ArgumentParser(description="Build and save the prompt (no LLM call)")
    parser.add_argument("--config", required=True, help="run configuration (YAML)")
    arguments = parser.parse_args()

    config = yaml.safe_load(Path(arguments.config).read_text(encoding="utf-8"))
    parts = build_parts(config)
    print(f"Fall: {config['case_folder']}   Format: {config['format']}\n")
    print_sizes(measure_parts(parts))
    run_dir = save_run(config, parts)
    print(f"\nGespeichert: {run_dir}")


if __name__ == "__main__":
    main()
