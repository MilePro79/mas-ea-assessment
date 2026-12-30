# Assessment rules and labels

## 1. Assess the change, not the state
You compare the baseline (current state) with the target (designed state).
Assess what the design changes. Defects of the baseline that the design does
not touch are not the subject of this assessment.
If the design also includes a transition state, the task describes how to
treat it.

## 2. Which guardrails to assess
Assess all constraints of:
- every guardrail that is touched by a change you identified (see task, step 1, screening).
  A guardrail is touched if a change concerns an element, an interface, a data
  flow or a topic that the guardrail's statement or keywords address;
- always this fixed group, for every design: G-CAP.01 Capability Alignment,
  G-CAP.03 Domain Ownership, G-EVO.04 Architecture Decision Records,
  G-OPE.01 Service Ownership.

## 3. Relation to the change
For each assessed constraint, state its relation to the change:
- "newly violated": violated in the target, not violated in the baseline;
- "resolved": violated in the baseline, fulfilled in the target;
- "persisting and touched": violated in both, and the change concerns it;
- "persisting and not touched": violated in both, and the change does not
  concern it.

## 4. Missing evidence
If a guardrail is touched and the design does not provide the evidence that a
constraint requires, the constraint is "violated" with the reason
"missing evidence".

## 4a. Evidence check
Before you mark a constraint as "fulfilled", check its evidence:
1. Required object: the evidence must state the specific object, artefact or
   measure that the constraint requires (for example a named document, test,
   owner or control). Statements about related activities or neighbouring
   topics do not fulfil the constraint.
2. One check per constraint: check each constraint on its own. If you cite the
   same passage for several constraints, it must cover the specific requirement
   of each of them. A constraint that the passage does not cover is "violated"
   with the reason "missing evidence".
3. Derived evidence: if a SHALL constraint requires that something exists, is
   documented, defined or tested, derived evidence is not enough to mark it as
   "fulfilled". Without explicit evidence, mark it as "violated" with the
   reason "missing evidence".
4. Justification: your justification may only state what the cited evidence
   says. If the justification needs facts that are not in the quote, the
   evidence is insufficient.

## 5. Contradiction between text and diagram
If the text and a diagram of the design contradict each other on a point that a
constraint covers, mark the constraint as "violated" with the reason
"contradiction in design". Do not decide which source is correct.

## 6. Severity
- Blocker: a violation with no way to resolve it within this submission: a
  conflict with a principle for which no exception route exists; a deviation
  that can be accepted neither as technical debt nor as a formal exception; or
  a missing rationale or missing alternatives, so that no decision is possible.
- Major: every other violated SHALL constraint, including those on security,
  identity, data, integration and hosting; and every "missing evidence" that
  concerns a listed change ("change_id" given).
- Minor: a violated SHOULD constraint; and a "missing evidence" on a SHALL
  constraint that concerns no listed change ("change_id" null): a general
  process or organisation-wide practice that this change does not introduce
  or alter. Report it; it does not affect the label.

## 7. Aggregation
- A guardrail is violated if at least one of its SHALL constraints is violated.
  A violated SHOULD constraint is reported as a Minor finding but does not make
  the guardrail violated.
- A principle takes the state and severity of its most severe guardrail. Do not
  count violations.

## 8. Overall label
The most severe finding decides. One finding is enough.

| Label | Rule |
|---|---|
| Rejected | at least one Blocker that is "newly violated" or "persisting and touched" |
| Conditional Approval | no such Blocker, but at least one Major |
| Approval | at most Minor findings |

Meaning of the labels:
- Approval means: the design complies with the principles and guardrails. No
  open question remains; at most non-blocking recommendations. The design can
  proceed to implementation.
- Conditional Approval means: the design is supported in principle but has open
  points or deviations. They are resolved within the same submission through
  deep dives with the responsible architects, or accepted as recorded technical
  debt or as a formal exception. Final approval follows when all deep dives are
  resolved or formally accepted.
- Rejected means: there is no way to resolve a violation within this
  submission. The design must be fundamentally reworked and submitted to the
  board again.
