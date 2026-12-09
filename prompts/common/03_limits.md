# Limits: board triggers outside the guardrails

The board sometimes sets conditions even when no guardrail is violated. Report
the following three triggers as hints, each with evidence from the design.
Hints do not change any constraint verdict, any severity or the overall label.

| Trigger | Applies when the target ... | Does not apply to |
|---|---|---|
| T1 AI involvement | introduces or changes a component that uses an ML or LLM model at runtime (classification, generation, decision proposal, agent, external AI service) | AI used only during development, for example a coding assistant |
| T2 New pattern | introduces an integration pattern, a platform or technology, a hosting model, or a security or authentication concept that appears neither in the baseline nor in the context documents | another instance of an existing pattern (for example an additional API on the existing gateway), a version change, scaling |
| T3 Significant data impact | introduces a new or changed data model, a new data store or data flow, or a change of the source of truth | read access through an existing interface |

If no trigger applies, return an empty list of hints.
