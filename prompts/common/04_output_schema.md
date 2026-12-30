# Output schema

Answer with one JSON object and nothing else: no text before or after it, no
code fences.

{
  "changes": [
    {
      "id": "D1",
      "stage": "target | transition",
      "element": "component | connection | data flow | data store | hosting",
      "kind": "new | changed | removed",
      "name": "name of the element as written in the input",
      "evidence": "where the change is shown: text section and/or diagram element"
    }
  ],
  "screening": [
    {"guardrail_id": "G-XXX.nn", "touched": true, "reason": "one line"}
  ],
  "findings": [
    {
      "guardrail_id": "G-XXX.nn",
      "constraint_id": "G-XXX.nn/Cn",
      "stage": "target | transition",
      "state": "fulfilled | violated",
      "reason": "design violation | missing evidence | contradiction in design | null",
      "relation": "newly violated | resolved | persisting and touched | persisting and not touched | null",
      "change_id": "D1 | D2 | ... | null",
      "severity": "Blocker | Major | Minor | null",
      "evidence": {
        "source": "text | diagram",
        "location": "section or diagram element",
        "type": "explicit | derived",
        "quote": "short verbatim excerpt from the input, or null"
      },
      "justification": "one or two sentences"
    }
  ],
  "hints": [
    {"trigger": "T1 | T2 | T3", "evidence": "section or diagram element and a short explanation"}
  ],
  "label": "Approval | Conditional Approval | Rejected",
  "label_justification": "one or two sentences naming the most severe finding"
}

Rules for the fields:
- "screening": exactly one entry for each of the 57 guardrails, in the order of the rule set.
- Report every assessed constraint, fulfilled or violated.
- "stage" is "target" unless the design includes a transition state and the
  change or finding concerns the transition state.
- "reason" and "severity" are given only if "state" is "violated"; otherwise null.
- "relation" is given if "state" is "violated", and "resolved" may be given for a
  fulfilled constraint that was violated in the baseline; otherwise null.
- "change_id": for a violated constraint, the id of the change from "changes"
  that introduces or alters what the constraint addresses (an element,
  interface, data flow, data store or hosting of the change). null if the
  violated constraint concerns no listed change, for example a general process
  or an organisation-wide practice. For a fulfilled constraint, null.
- "type": "explicit" if the design states it directly, "derived" if you
  concluded it from several passages.
- "quote": copy a short passage (at most about 25 words) word for word from
  the input: a text passage or the label of a diagram element. Do not
  paraphrase. Required if "state" is "fulfilled", and if "reason" is
  "design violation" or "contradiction in design". If "type" is "derived",
  quote the most relevant passage.
- If "reason" is "missing evidence", "quote" is null, and "location" names
  the section where the evidence should have been. Never invent a quote.
