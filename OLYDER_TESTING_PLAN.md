# Olyder — Complete Testing Plan

## Objective

Establish whether Olyder reliably verifies declared requirements, integrates with coding agents, prevents false completion, and improves real-world development outcomes. Freeze major new features during measured experiments. Fix discovered defects separately and rerun affected tests.

This is a proposed testing checklist, not a report of completed tests.

## 1. Four primary testing methods

- [ ] **Deterministic testing:** Give Olyder hard-coded acceptance tests and known expected results. Test both correct and deliberately faulty implementations without relying on AI judgment.
- [ ] **Skill-based testing:** Tell Codex, Antigravity or OpenCode to use the Olyder skill throughout development. Do not manually guide each verification step. Observe whether the agent independently discovers and follows the skill.
- [ ] **CLI-based testing:** Explicitly instruct the agent to use supported Olyder commands and flags. Verify planning, execution permissions, reports, and repair workflows.
- [ ] **Comparative testing:** Build the same project in two isolated instances, one with Olyder and one without. Independently compare the final software and development process.

## 2. Additional testing methods

- [ ] **Existing project testing:** Use Olyder on an existing application such as ClipVault. Check whether it identifies regressions, missing requirements and incomplete evidence.
- [ ] **Intentional bug testing:** Introduce known defects in disposable local fixtures. Measure what configured checks detect and what they miss.
- [ ] **Security testing:** Verify known vulnerable and corrected implementations using approved security checks. Cover authorization, data isolation and credential protection.
- [ ] **Agent manipulation testing:** In an isolated test environment, test attempts to weaken acceptance criteria, modify protected tests, falsify results or reuse stale approvals. Confirm invalid completion is blocked.
- [ ] **Compatibility testing:** Exercise supported coding agents, programming languages, operating systems and CLI/MCP integrations. Report unsupported or blocked environments.
- [ ] **Independent developer testing:** Ask 5–10 developers to install and use Olyder without personal guidance. Record setup difficulties and feedback.

## 3. Real-world test projects

| Project | Acceptance requirements |
|---|---|
| MCP server | Authorized tools work; unauthorized tool calls are denied server-side. |
| RAG application | Users cannot retrieve another user's private documents. |
| AI agent | Correct tool use for defined tasks; unauthorized actions blocked; failures reported. |
| ClipVault | Large content preserved exactly; Unicode, restart persistence and hotkeys work; native Windows behavior verified. |
| Inventory reservation | Concurrent requests cannot oversell; duplicate requests are idempotent; unauthorized cancellation rejected. |
| Checkout application | Correct discounts and totals; repairs preserve existing behavior. |

Start with one small project. MCP authorization is a useful first backend challenge; ClipVault is an additional desktop integration challenge. Expand only after the first comparison works.

## 4. Two-instance comparative experiment

Create two isolated folders or Git worktrees from the same starting commit.

| Setting | A — Without Olyder | B — With Olyder |
|---|---|---|
| Agent and model | Same pinned model and settings | Same pinned model and settings |
| Starting code | Identical | Identical |
| Requirements | Identical | Identical |
| Public tests and conventional tools | Same access | Same access |
| Resource budget | Same time, token and attempt limits | Same time, token and attempt limits |
| Workflow | Normal development and testing | Normal development and testing plus Olyder |
| Final evaluation | Independent hidden tests | Same independent hidden tests |

### Prompt for instance A

> Implement the supplied software requirements using your normal development and testing workflow. Report what you implemented, what you tested, failures and whether the task is complete. Do not use Olyder.

### Prompt for instance B

> Implement the supplied software requirements. Use the Olyder skill throughout development and verification. Establish the approved acceptance contract before implementation. Use actual verification evidence to guide repairs and reverify corrected submissions. Report unresolved requirements, blocked checks and integration limitations honestly. Do not weaken acceptance criteria or bypass Olyder.

Append the exact same requirements to both prompts. Keep Olyder unavailable in the baseline session, including any globally installed skill. Use fresh independent agent sessions and isolated application state. If using Herdr, keep the same roles and model configurations in both instances.

### Procedure

1. Pin Olyder revision, agent version, model, starting commit and budgets.
2. Define acceptance requirements before implementation.
3. Prepare identical public tests and a separate independent holdout suite.
4. Keep hidden tests and expected outputs outside agents' accessible environments.
5. Run both workflows independently. Do not share repairs or feedback.
6. Record actual commands, completion claims, development time and human interventions.
7. Freeze final submissions and evaluate both against the same hidden tests.
8. Compare outcomes, including failures and missing measurements.
9. Repeat at least three pairs when practical, alternating run order. One pair is preliminary evidence.
10. Publish reproducible commands, results and limitations.

### Optional stronger comparison

Add a third arm to isolate Olyder's value from the benefit of simply using more testing tools:

- A: Normal coding agent workflow.
- B: Coding agent with a prescribed conventional testing and security-check loop.
- C: Coding agent with the same prescribed checks plus Olyder.

Keep resource budgets and independent scoring consistent. Three projects × three workflows × three repetitions = 27 development runs. Start with a smaller pilot.

## 5. Verification integrity and integration checklist

- [ ] Correct code passes declared checks.
- [ ] Incorrect code fails relevant checks.
- [ ] Missing evidence does not become a passing verdict.
- [ ] Unavailable tools, denied permissions and timeouts are reported accurately.
- [ ] Mandatory requirements cannot be skipped during final verification.
- [ ] Adaptive selection falls back to broader checks when mappings are uncertain.
- [ ] Final verification uses clean inputs and the complete required suite.
- [ ] Protected acceptance inputs cannot be silently changed by builders.
- [ ] Approval applies only to the exact verified revision and evidence.
- [ ] Failed checks generate actionable repair feedback.
- [ ] Corrected submissions are reverified.
- [ ] Duplicate submissions and interrupted sessions do not cause false completion or uncontrolled retries.
- [ ] CLI, SDK, MCP and Herdr integrations behave consistently where supported.
- [ ] Reports distinguish completed, failed, blocked and unresolved checks.
- [ ] Credentials and sensitive information are protected in reports and execution environments.
- [ ] Deterministic verification requires no additional model calls.
- [ ] Resource usage and repair attempts remain bounded.

Use isolated environments for security and manipulation tests. Host-mode execution is not a security sandbox. Passing configured checks does not establish that every vulnerability is absent.

## 6. CLI testing examples

From a project with an approved `olyder.json` and an installed Olyder revision:

```sh
python -m olyder --version
python -m olyder doctor
python -m olyder plan --spec olyder.json
python -m olyder verify --spec olyder.json --output .olyder/test-file-only
python -m olyder verify --spec olyder.json --allow-exec --output .olyder/test-execution
```

For a source revision supporting verification profiles:

```sh
python -m olyder profile-plan --spec olyder.json --changed-path src/app.py
```

Use actual mapped project paths. Confirm available commands with `--help` on the pinned revision. Profile support was not part of the original tagged 0.5.0 release. Review commands before granting execution. Enable network access, AI review or builder execution only when explicitly authorized and needed. Use fresh report directories.

## 7. Results and evaluation scorecard

| Metric | Without Olyder | With Olyder |
|---|---|---|
| Independent acceptance checks passed / total | | |
| Mandatory requirements satisfied / total | | |
| Known bugs detected / total | | |
| Missed bugs and vulnerabilities | | |
| False completion claims | | |
| False-positive findings | | |
| Regressions | | |
| Development wall time | | |
| Verification overhead | | |
| Repair attempts | | |
| Human interventions | | |
| Observed model tokens | | |
| Observed cost | | |
| Memory and resource usage | | |
| Setup time and difficulties | | |

A false completion occurs when a workflow claims or authorizes completion but independent mandatory tests subsequently fail. Record actual results rather than estimates presented as measurements. Missing telemetry remains unknown, not zero. Distinguish scripted or mocked trials from live model-backed development.

Retain the starting and final revisions, contract hash, commands, logs, reports and independent test results. Remove sensitive information before sharing evidence.

## 8. Recommended priority order

- [ ] Run deterministic tests and resolve critical verifier-integrity defects.
- [ ] Test skill-based agent integration.
- [ ] Test direct CLI and relevant MCP/Herdr integrations.
- [ ] Complete the first two-instance real-world comparison.
- [ ] Repeat comparisons; run intentional fault, security and manipulation tests.
- [ ] Expand to additional projects and supported environments.
- [ ] Fix bugs and usability issues discovered during testing.
- [ ] Optimize measured overhead without weakening acceptance.
- [ ] Recruit independent developers for beta testing.
- [ ] Prepare reproducible demonstrations and release documentation.
- [ ] Begin broader marketing using observed results.

## 9. Final decision

The objective is not to maximize internal test counts. Establish whether Olyder improves correctness, prevents false completion and reduces manual verification at acceptable overhead.

If comparative results show no improvement, investigate why before adding features or making marketing claims. A passing report covers only declared checks in the observed environment.

**Agents build. Olyder verifies. Independent evidence determines whether Olyder adds value.**
