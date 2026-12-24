# Use with EGM: EGM reviews the plan. Olyder proves the code.

EGM (Google's Elephant-Goldfish Model) works before code is written: Elephant drafts a spec, Goldfish reviewers stress-test it in fresh contexts, you approve it, then the agent implements it. Its own README says a review does not replace tests or human judgment.

Olyder works after code is written: it runs the acceptance criteria in `olyder.json` deterministically and gives a PASS / FAIL / BLOCKED verdict with evidence, including each command check's raw exit code. They are not competitors. EGM is the upstream half, Olyder is the missing downstream half.

## The combined workflow

```
/egm-brainstorm  ->  /egm-draft  ->  /egm-review  ->  YOU approve
        |
  docs/designs/<feature>.md  (approved spec)
        |  extract only the testable acceptance criteria
  olyder.json
        |
  agent implements to the spec
        |
  python -m olyder verify          (deterministic, zero tokens)
        | FAIL -> evidence back to builder -> fix -> re-verify (bounded)
  PASS -> merge, with the report archived in CI
```

Run EGM's `/egm-drift-report` weekly for doc-vs-code drift (an LLM comparison); run Olyder on every PR for code-vs-acceptance proof (an executable check). Different tools, different guarantees.

## Worked example: EGM's own webhook case

EGM's README uses webhook delivery as its first design: what happens when a delivery fails, or the same event arrives twice? Suppose that design is approved. The testable part becomes an `olyder.json` like this (adapt paths and test commands to the real repo, do not copy blindly):

```json
{
  "goal": "Webhook delivery retries failed deliveries and never processes the same event twice",
  "checks": [
    {"id": "retry-on-failure", "type": "file", "path": "src/webhooks.py", "contains": "retry"},
    {"id": "idempotency-key", "type": "file", "path": "src/webhooks.py", "contains": "idempotency"},
    {"id": "webhook-tests", "type": "command", "argv": ["python", "-m", "pytest", "-q", "-k", "webhook"], "timeout": 60}
  ]
}
```

Rules for converting a design into checks:
1. One check per criterion. If a requirement cannot be turned into a file, command or HTTP check, it is not an acceptance check. Leave it out and let the AI reviewer (`olyder verify --ai`) comment on it instead. Never dress a vague requirement up as a passing check.
2. Prefer the project's existing test suite as a `command` check over inventing new assertions in the spec.
3. A blocked or missing check is unverified, never a PASS.

## Prompt to convert an approved EGM design

Give this to your coding agent after `/egm-review` and your approval:

> This approved design is at docs/designs/<feature>.md. Extract only its testable acceptance criteria into olyder.json, one check per criterion, using file checks and the project's existing test commands. Do not add criteria the design does not state. Do not invent file paths or test commands; use the real ones from the repo. Then run `python -m olyder verify` and show me the verdict, exit codes and report path.
