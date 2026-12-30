"""Rules in code (stage E3): severity, guardrail and principle states, rule label.

The code, not the LLM, derives the overall label from the guardrail findings
(guardrail 7 of CLAUDE.md; assessment criteria v1.5, sections 4.5, 5.1-5.3).
The model's own label and severities are kept and compared, never silently
overwritten.

Reads only the guardrail catalogue from data/input/ (via the loader).

Start (check a saved answer): uv run python -m mas_assess.rules results/<run>/output.json
"""

import json
import re
import sys
from pathlib import Path

from mas_assess.loader import GUARDRAILS_FILE, read_input

RELEVANT_RELATIONS = ["newly violated", "persisting and touched"]
SEVERITY_ORDER = {"Minor": 1, "Major": 2, "Blocker": 3}  # higher = more severe
# Always assessed, for every design (prompts/common/02_label_rule.md, section 2)
FIXED_GROUP = ["G-CAP.01", "G-CAP.03", "G-EVO.04", "G-OPE.01"]


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------

def parse_catalog(text):
    """Parse the guardrail catalogue (Markdown) into a dictionary.

    Result: {"G-CAP.01": {"principle": "p-cap",
                          "constraints": {"G-CAP.01/C1": "SHALL", ...}}, ...}
    Constraints are numbered in the order of the bullet list under
    "### Constraints". A constraint that contains SHALL and SHOULD counts as SHALL.
    """
    catalog = {}
    current = None
    in_constraints = False
    for line in text.splitlines():
        heading = re.match(r"^## (G-[A-Z]{3}\.\d{2})\b", line)
        if heading:
            current = {"principle": None, "constraints": {}}
            catalog[heading.group(1)] = current
            in_constraints = False
            continue
        if current is None:
            continue
        principle = re.match(r"^principle:\s*(\S+)", line)
        if principle and current["principle"] is None:
            current["principle"] = principle.group(1)
        if line.startswith("#"):
            in_constraints = line.strip() == "### Constraints"
            continue
        if in_constraints and line.startswith("- "):
            constraint_id = f"{list(catalog)[-1]}/C{len(current['constraints']) + 1}"
            current["constraints"][constraint_id] = modality(line)

    for guardrail_id, entry in catalog.items():
        if entry["principle"] is None or not entry["constraints"]:
            raise ValueError(f"Guardrail {guardrail_id}: principle or constraints not found")
    return catalog


def modality(constraint_text):
    """SHALL or SHOULD from the wording; SHALL wins if both occur."""
    if "SHALL" in constraint_text:
        return "SHALL"
    if "SHOULD" in constraint_text:
        return "SHOULD"
    raise ValueError(f"Constraint without SHALL or SHOULD: {constraint_text}")


def load_catalog():
    """Load the guardrail catalogue from data/input/context/."""
    return parse_catalog(read_input(GUARDRAILS_FILE))


# ---------------------------------------------------------------------------
# Single findings
# ---------------------------------------------------------------------------

def id_error(finding, catalog):
    """Return an error text for the IDs of one finding, or None if they are known."""
    guardrail_id = finding["guardrail_id"]
    constraint_id = finding["constraint_id"]
    if guardrail_id not in catalog:
        return f"unbekannte Guardrail-ID: {guardrail_id}"
    owner = constraint_id.split("/")[0]
    if owner != guardrail_id:
        return f"Constraint {constraint_id} gehört nicht zu Guardrail {guardrail_id}"
    if constraint_id not in catalog[guardrail_id]["constraints"]:
        return f"unbekannte Constraint-ID: {constraint_id}"
    return None


def validate_ids(output, catalog):
    """List of ID errors over all findings (empty list = all IDs known)."""
    errors = []
    for index, finding in enumerate(output["findings"]):
        error = id_error(finding, catalog)
        if error:
            errors.append(f"findings/{index}: {error}")
    return errors


def constraint_modality(finding, catalog):
    """SHALL, SHOULD, or None if the IDs are not in the catalogue."""
    if id_error(finding, catalog):
        return None
    return catalog[finding["guardrail_id"]]["constraints"][finding["constraint_id"]]


def rule_severity(finding, catalog):
    """Severity by rule 4.5 (criteria v1.5) for a violated finding (None if fulfilled or IDs unknown).

    SHOULD violated -> Minor.
    SHALL violated with "missing evidence" and change_id null (concerns no listed
    change, e.g. a general process) -> Minor (stage E5b round 3).
    Every other SHALL violation (design violation, contradiction in design, or
    missing evidence with a change_id) -> Blocker if the model says Blocker,
    else Major. Whether something is a Blocker needs judgement (no exception
    route etc.), so the code takes it from the model.
    Answers before E5b round 3 have no field change_id: then missing evidence
    stays Major as before.
    """
    if finding["state"] != "violated":
        return None
    kind = constraint_modality(finding, catalog)
    if kind is None:
        return None
    if kind == "SHOULD":
        return "Minor"
    if not concerns_change(finding):
        return "Minor"
    return "Blocker" if finding["severity"] == "Blocker" else "Major"


def concerns_change(finding):
    """False only for "missing evidence" with change_id null; True otherwise.

    True also if the field change_id is absent (answers before E5b round 3).
    """
    if finding["reason"] != "missing evidence" or "change_id" not in finding:
        return True
    return finding["change_id"] is not None


def additional_note(finding, catalog):
    """True for a violated SHALL constraint with "missing evidence" and change_id null.

    Rule severity Minor (rule 4.5, criteria v1.5). In the evaluation against the
    ground truth (levels A and B) it counts neither as hit nor as false alarm
    and gives no partial credit, but is
    reported separately as "Zusatzhinweis" (decision of the author, 30.12.2026).
    Never True for answers without change_id (before E5b round 3).
    """
    return (finding["state"] == "violated"
            and constraint_modality(finding, catalog) == "SHALL"
            and not concerns_change(finding))


def relevant(finding):
    """True if the finding counts for the label: violated and newly violated or persisting and touched."""
    return finding["state"] == "violated" and finding["relation"] in RELEVANT_RELATIONS


def most_severe(severities):
    """Most severe of a list of severities (None entries are ignored)."""
    known = [s for s in severities if s]
    return max(known, key=SEVERITY_ORDER.get) if known else None


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def guardrail_states(output, catalog):
    """State per assessed guardrail (only findings with known IDs).

    violated: at least one relevant violated SHALL constraint (severity = most severe);
    fulfilled_with_minor: only relevant violated SHOULD constraints (severity Minor);
    fulfilled: otherwise.
    checked / fulfilled count distinct constraint IDs; a constraint is fulfilled
    if none of its findings is violated (relevant or not).
    """
    states = {}
    for finding in output["findings"]:
        if id_error(finding, catalog):
            continue
        entry = states.setdefault(finding["guardrail_id"], {
            "principle": catalog[finding["guardrail_id"]]["principle"],
            "checked": set(), "violated": set(), "shall": [], "should": [],
        })
        entry["checked"].add(finding["constraint_id"])
        if finding["state"] == "violated":
            entry["violated"].add(finding["constraint_id"])
        if relevant(finding):
            severity = rule_severity(finding, catalog)
            if constraint_modality(finding, catalog) == "SHALL":
                entry["shall"].append(severity)
            else:
                entry["should"].append(severity)

    result = {}
    for guardrail_id, entry in sorted(states.items()):
        if entry["shall"]:
            state, severity = "violated", most_severe(entry["shall"])
        elif entry["should"]:
            state, severity = "fulfilled_with_minor", "Minor"
        else:
            state, severity = "fulfilled", None
        result[guardrail_id] = {
            "principle": entry["principle"],
            "state": state,
            "severity": severity,
            "constraints_checked": len(entry["checked"]),
            "constraints_fulfilled": len(entry["checked"] - entry["violated"]),
        }
    return result


STATE_RANK = {"fulfilled": 0, "fulfilled_with_minor": 1, "violated": 2}


def guardrail_rank(state):
    """Sort key: violated Blocker > violated Major > fulfilled_with_minor > fulfilled."""
    return (STATE_RANK[state["state"]], SEVERITY_ORDER.get(state["severity"], 0))


def principle_states(guardrails):
    """State per principle = state and severity of its most severe guardrail (no counting).

    Fulfilment degree = fulfilled / checked constraints over all its guardrails.
    """
    grouped = {}
    for guardrail_id, state in guardrails.items():
        grouped.setdefault(state["principle"], []).append(state)

    result = {}
    for principle, states in sorted(grouped.items()):
        worst = max(states, key=guardrail_rank)
        checked = sum(s["constraints_checked"] for s in states)
        fulfilled = sum(s["constraints_fulfilled"] for s in states)
        result[principle] = {
            "state": worst["state"],
            "severity": worst["severity"],
            "guardrails": len(states),
            "constraints_checked": checked,
            "constraints_fulfilled": fulfilled,
            "fulfilment_degree": round(fulfilled / checked, 3) if checked else None,
        }
    return result


def relevant_severities(output, catalog):
    """Rule severities of all relevant violated findings with known IDs."""
    return [
        rule_severity(f, catalog)
        for f in output["findings"]
        if relevant(f) and not id_error(f, catalog)
    ]


def rule_label(output, catalog):
    """(label, label_binary). Hints T1-T3 do not change the label."""
    severities = relevant_severities(output, catalog)
    if "Blocker" in severities:
        label = "Rejected"
    elif "Major" in severities:
        label = "Conditional Approval"
    else:
        label = "Approval"
    return label, binary(label)


def binary(label):
    return "Approved" if label == "Approval" else "Problematic"


def severity_deviations(output, catalog):
    """Violated findings where the model's severity differs from the rule severity."""
    deviations = []
    for index, finding in enumerate(output["findings"]):
        expected = rule_severity(finding, catalog)
        if expected and finding["severity"] != expected:
            deviations.append({
                "finding": index,
                "constraint_id": finding["constraint_id"],
                "model_severity": finding["severity"],
                "rule_severity": expected,
            })
    return deviations


def missing_evidence_counts(output):
    """(with change_id, without change_id) over all violated "missing evidence" findings.

    (None, None) for answers before E5b round 3 (a finding without the field change_id).
    """
    missing = [f for f in output["findings"]
               if f["state"] == "violated" and f["reason"] == "missing evidence"]
    if any("change_id" not in f for f in output["findings"]):
        return None, None
    without = sum(1 for f in missing if f["change_id"] is None)
    return len(missing) - without, without


def case_metrics(output, catalog):
    """All key figures of one case, as stored in rules_result.json."""
    severities = relevant_severities(output, catalog)
    violated = [f for f in output["findings"] if f["state"] == "violated"]
    missing = [f for f in violated if f["reason"] == "missing evidence"]
    with_change, without_change = missing_evidence_counts(output)
    label, label_binary = rule_label(output, catalog)
    deviations = severity_deviations(output, catalog)
    guardrails = guardrail_states(output, catalog)
    return {
        "rule_label": label,
        "rule_label_binary": label_binary,
        "model_label": output["label"],
        "model_label_binary": binary(output["label"]),
        "labels_match": label == output["label"],
        "relevant_blocker": severities.count("Blocker"),
        "relevant_major": severities.count("Major"),
        "relevant_minor": severities.count("Minor"),
        # share of violated findings with reason "missing evidence" (None if nothing violated)
        "missing_evidence_share": round(len(missing) / len(violated), 3) if violated else None,
        # E5b round 3: missing evidence with / without a change_id (None before round 3)
        "missing_evidence_with_change": with_change,
        "missing_evidence_without_change": without_change,
        "hints": output["hints"],
        "severity_deviation_count": len(deviations),
        "severity_deviations": deviations,
        "id_errors": validate_ids(output, catalog),
        "guardrails": guardrails,
        "principles": principle_states(guardrails),
    }


def main():
    output = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(case_metrics(output, load_catalog()), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
