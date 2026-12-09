"""Check a model answer against the V1 output schema.

Only structure, allowed values and null rules are checked here. Whether the
guardrail and constraint IDs exist in the rule set is checked later (stage E3).

Start (check a saved answer): uv run python -m mas_assess.validate results/<run>/raw_response.txt
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from mas_assess.loader import PROJECT_ROOT

SCHEMA_FILE = PROJECT_ROOT / "schemas" / "v1_output.schema.json"


def validate_response(raw_text, schema_file=SCHEMA_FILE):
    """Return (data, errors). data is the parsed JSON or None; errors is a list of texts.

    The answer must be one JSON object and nothing else (see the output schema
    prompt), so code fences or text around the JSON count as an error.
    """
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as error:
        return None, [f"Kein gültiges JSON: {error}"]

    schema = json.loads(Path(schema_file).read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = []
    for error in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        location = "/".join(str(step) for step in error.absolute_path) or "(oberste Ebene)"
        errors.append(f"{location}: {error.message}")
    return data, errors


def validation_report(errors):
    """Text for validation.txt."""
    if not errors:
        return "gültig\n"
    lines = [f"ungültig ({len(errors)} Fehler)"] + [f"- {error}" for error in errors]
    return "\n".join(lines) + "\n"


def main():
    raw_text = Path(sys.argv[1]).read_text(encoding="utf-8")
    _, errors = validate_response(raw_text)
    print(validation_report(errors), end="")


if __name__ == "__main__":
    main()
