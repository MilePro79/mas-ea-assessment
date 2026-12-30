"""Check a model answer against the V1 output schema.

Checked here: structure, allowed values and null rules (JSON schema), and the
screening (stage E5b round 2): exactly one entry for each guardrail of the
rule set. Whether the guardrail and constraint IDs of the findings exist in the
rule set is checked later (stage E3, rules.validate_ids).

In addition, consistency_warnings() compares the screening with the findings.
A mismatch does not make the answer invalid; it is listed as a warning in
validation.txt (so we see how often the model does not follow its own screening).

Start (check a saved answer): uv run python -m mas_assess.validate results/<run>/raw_response.txt
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from mas_assess.loader import PROJECT_ROOT
from mas_assess.rules import FIXED_GROUP, load_catalog

SCHEMA_FILE = PROJECT_ROOT / "schemas" / "v1_output.schema.json"


def validate_response(raw_text, schema_file=SCHEMA_FILE, catalog=None):
    """Return (data, errors). data is the parsed JSON or None; errors is a list of texts.

    The answer must be one JSON object and nothing else (see the output schema
    prompt), so code fences or text around the JSON count as an error.
    The screening is checked against the catalogue only if the schema check passed.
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
    if not errors:
        errors = screening_errors(data, load_catalog() if catalog is None else catalog)
    return data, errors


def screening_errors(data, catalog):
    """Errors of the screening: one entry for each guardrail of the catalogue, each exactly once."""
    ids = [entry["guardrail_id"] for entry in data["screening"]]
    errors = []
    if len(ids) != len(catalog):
        errors.append(f"screening: {len(ids)} Einträge statt {len(catalog)}")
    unknown = sorted(set(ids) - set(catalog))
    if unknown:
        errors.append(f"screening: unbekannte Guardrail-IDs: {', '.join(unknown)}")
    twice = sorted({guardrail_id for guardrail_id in ids if ids.count(guardrail_id) > 1})
    if twice:
        errors.append(f"screening: mehrfach: {', '.join(twice)}")
    missing = [guardrail_id for guardrail_id in catalog if guardrail_id not in ids]
    if missing:
        errors.append(f"screening: fehlen: {', '.join(missing)}")
    return errors


def consistency_warnings(data, catalog):
    """Mismatches between screening and findings (list of texts), or None without screening.

    1. Every guardrail marked as touched and every guardrail of the fixed group
       must appear in the findings with all its constraints.
    2. Every guardrail in the findings must be marked as touched in the screening.
    None (not an empty list) for answers without screening (runs before E5b round 2).
    """
    if "screening" not in data:
        return None
    touched = {entry["guardrail_id"] for entry in data["screening"] if entry["touched"]}
    found = {}  # guardrail -> set of constraint IDs in the findings
    for finding in data["findings"]:
        found.setdefault(finding["guardrail_id"], set()).add(finding["constraint_id"])

    warnings = []
    for guardrail_id in catalog:  # order of the rule set
        if guardrail_id not in touched and guardrail_id not in FIXED_GROUP:
            continue
        why = "berührt" if guardrail_id in touched else "feste Gruppe, nicht als berührt markiert"
        if guardrail_id not in found:
            warnings.append(f"{guardrail_id} ({why}): fehlt in findings")
            continue
        missing = [c for c in catalog[guardrail_id]["constraints"] if c not in found[guardrail_id]]
        if missing:
            warnings.append(f"{guardrail_id} ({why}): Constraints fehlen in findings: "
                            f"{', '.join(missing)}")
    for guardrail_id in sorted(set(found) - touched):
        warnings.append(f"{guardrail_id}: in findings, aber in screening nicht als berührt markiert")
    return warnings


def validation_report(errors, warnings=None):
    """Text for validation.txt. warnings: consistency warnings (None = no screening)."""
    if errors:
        lines = [f"ungültig ({len(errors)} Fehler)"] + [f"- {error}" for error in errors]
        return "\n".join(lines) + "\n"
    if warnings is None:
        return "gültig\n"
    if not warnings:
        return "gültig\nKonsistenz Vorprüfung – Befunde: keine Warnungen\n"
    lines = ["gültig", f"Konsistenz Vorprüfung – Befunde: {len(warnings)} Warnungen"]
    return "\n".join(lines + [f"- {warning}" for warning in warnings]) + "\n"


def main():
    raw_text = Path(sys.argv[1]).read_text(encoding="utf-8")
    data, errors = validate_response(raw_text)
    warnings = consistency_warnings(data, load_catalog()) if data is not None and not errors else None
    print(validation_report(errors, warnings), end="")


if __name__ == "__main__":
    main()
