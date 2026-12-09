"""Self-check for stage E1: 6 cases x 3 formats with the default switches.

Start: uv run python tests/check_e1.py
The prompts are written to a temporary folder, not to results/.
"""

import sys
import tempfile
from pathlib import Path

from mas_assess.prompt_builder import build_parts, save_run

CASES = ["m-a1-base", "m-a1-v01", "m-a1-v02", "m-a1-v03", "m-a1-v04", "m-a1-v05"]
DIAGRAM_MARKERS = {"text_only": None, "text_svg": "<svg", "text_mermaid": "```mermaid"}

# Must not appear anywhere in the prompt (upper/lower case is ignored)
FORBIDDEN_EVERYWHERE = [
    "ArtefactID",
    "Has transition state",
    "m-a1",
    "<metadata",
    "c2pa",
    "construction",
    "change_log",
    "Architecture-board considerations",
    "=== CONTEXT DIAGRAM ===",
    # Since E2: the mock-ups have no transition state. Only the part heading and
    # the description section are checked, because the prompt texts themselves
    # mention "transition state".
    "=== CASE 1: TRANSITION STATE DIAGRAM ===",
    "## Transition State Description",
]
# Must not appear in one specific part
FORBIDDEN_IN_PART = {
    "PRODUCT DESCRIPTION": ["## 12.", "## 13."],
    "COMPONENT DESCRIPTIONS": [
        "Cross-cutting architecture-board decisions",
        "Items requiring internal architecture evidence",
    ],
}
# Must still be there, so that the cleaning does not remove too much
REQUIRED_IN_PART = {
    "PRODUCT DESCRIPTION": ["## 11. Lifecycle", "## 14. Open Points"],
    "COMPONENT DESCRIPTIONS": ["### 11.5 ", "## 13. Vendor documentation", "## 15. Change history"],
    "CASE 1: DESCRIPTION": [
        "Title: ",  # since E2: title is the first line of the case part
        "## Current/Baseline State Description",
        "## Target State Description",
        "## Non-Functional Requirements",
    ],
}


def get_part(prompt, title):
    """Cut one part out of the saved prompt, up to the next separator heading."""
    after_heading = prompt.split(f"=== {title} ===\n", 1)[1]
    return after_heading.split("\n=== ", 1)[0]


def check_prompt(prompt, diagram_format):
    findings = []
    for word in FORBIDDEN_EVERYWHERE:
        if word.lower() in prompt.lower():
            findings.append(f"enthält «{word}»")
    for title, words in FORBIDDEN_IN_PART.items():
        for word in words:
            if word.lower() in get_part(prompt, title).lower():
                findings.append(f"{title} enthält «{word}»")
    for title, words in REQUIRED_IN_PART.items():
        for word in words:
            if word not in get_part(prompt, title):
                findings.append(f"{title}: «{word}» fehlt")

    marker = DIAGRAM_MARKERS[diagram_format]
    for title in ["CASE 1: BASELINE DIAGRAM", "CASE 1: TARGET DIAGRAM"]:
        if marker is None:
            if f"=== {title} ===" in prompt:
                findings.append(f"{title} sollte fehlen")
        elif marker not in get_part(prompt, title):
            findings.append(f"{title}: «{marker}» fehlt")
    return findings


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as temp_dir:
        for case_folder in CASES:
            for diagram_format in DIAGRAM_MARKERS:
                config = {
                    "case_group": "A",
                    "case_folder": case_folder,
                    "format": diagram_format,
                    "include_context_diagram": False,
                    "include_board_considerations": False,
                    "include_product_sections_12_13": False,
                }
                target = Path(temp_dir) / case_folder / diagram_format
                run_dir = save_run(config, build_parts(config), target)
                prompt = (run_dir / "prompt.txt").read_text(encoding="utf-8")

                findings = check_prompt(prompt, diagram_format)
                failed += bool(findings)
                result = "Befund: " + "; ".join(findings) if findings else "ok"
                print(f"{case_folder:<12}{diagram_format:<15}{result}")

    total = len(CASES) * len(DIAGRAM_MARKERS)
    print(f"\n{total - failed} von {total} ok")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
