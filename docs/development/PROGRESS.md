# Olyder development ledger

## Adaptive verification P0 baseline

Audited [`686080c`](https://github.com/Ratnadeep-2007/Olyder/commit/686080c66e85d225113c49ccdd52e6cc42068562) on `feat/adaptive-verification` for [draft PR #22](https://github.com/Ratnadeep-2007/Olyder/pull/22). The branch added nine files or file changes over the source tagged `v0.5.0` (`d7d617a`). Package metadata still identifies both as 0.5.0, so record the source revision and checker digest when comparing runs.

- `git diff v0.5.0..686080c` and source inspection covered configuration and requirement mapping, CLI and SDK entry points, MCP permissions, the check registry, impact selection, the detached workspace, reports and external task coordination.
- Native Windows Python 3.11.15, pytest 9.1.1. `python -m pytest -p no:cacheprovider -q tests/test_verification_profiles.py` passed 15 tests. The full check, `python -m pytest -p no:cacheprovider -q -rs`, returned 419 passed, 8 skipped and two fixture failures. Both failed at Windows symlink creation with WinError 1314 before reaching verification. An earlier restricted process could not create pytest temporary fixtures.
- [GitHub Actions baseline](https://github.com/Ratnadeep-2007/Olyder/actions/runs/47887212403) reported failure overall. Six Python matrix jobs, package builds, Docker isolation, reusable acceptance and the Linux/Windows ACP jobs passed. The macOS ACP job was cancelled with no recorded steps. The reusable acceptance job uses the pinned released runtime. The matrix tests install the branch.
- The tagged release ignores profile metadata and has no `profile-plan` command. Existing profile-free specifications keep their existing semantics. Checker digest changes require starting a new external task or SDK run and independently verifying again.
- Profiles use existing check grants and attempt-local evidence. The independent reviewer confirmed that profiles cannot grant execution or network access. The shared engine requires full selection and mandatory evidence for a passing result. External task completion additionally checks the submitted revision, report digest and controller approval.
- The reviewer identified SDK harness reuse on a final rerun, incomplete SDK apply/resume binding to the exact verified proposal, repeated traversal of shared dependency edges, and missing distinctions in profile evidence. The implementation milestone below addresses the final rerun first. The other findings remain tracked for follow-up.

### Final harness isolation after incremental verification

**Decision.** A passing intermediate subset earns a full run in a fresh harness. The SDK checks the captured inputs after the subset, verifies matching starting files, modes and directories in the rebuilt harness, and checks the full run's inputs before recording its result. The existing permissions and final verdict rules still govern execution and acceptance.

| Candidate | Value / reliability / alignment / feasibility / maintainability / efficiency | Weighted | Decision |
| --- | --- | ---: | --- |
| Rebuild and validate the final harness | 5 / 5 / 5 / 5 / 4 / 4 | 4.85 | Implement. One extra bounded snapshot only at the subset-to-full transition. |
| Deep-copy the already-used harness | 2 / 1 / 2 / 4 / 3 / 3 | 2.10 | Reject. It carries intermediate outputs forward. |
| Disable adaptive selection | 2 / 4 / 3 / 5 / 5 / 2 | 3.30 | Reject. Existing fallback and a fresh final harness preserve the intended repair flow. |
| Unify immutable SDK apply and resume revision binding | 5 / 5 / 5 / 2 / 3 / 3 | 4.40 | Defer to a dedicated P0 change covering capture, checkpoint and application together. |
| Add inventory or a native scanner | 4 / 3 / 4 / 3 / 3 / 3 | 3.50 | Defer until P0 integrity and controlled evaluation are ready. |

**Validation.** The lifecycle assertions in `tests/test_impact_recovery.py` failed on both baseline variants at the missing fresh harness and passed after applying the SDK change. The variants retain existing checks for the passing repair and the regression caught by the full suite. The focused pytest run over impact/recovery, profiles, workspace, protected harness, verdict, agent communication and MCP passed 96 tests in 83.71 s on Windows. The full Windows rerun returned 419 passed, 8 skipped and the same two symlink fixture failures in 261.64 s. The Linux cross-check with Python 3.14.4 and pytest 9.2.0 passed 149 tests in 7.49 s, including the full 99-scenario file and both symlink cases. After installing the patched checkout with `pip install -e '.[acp]' pytest`, the full Linux `python -B -m pytest -p no:cacheprovider -q -rs` passed 425 tests in 20.97 s, with four opt-in Docker/browser tests skipped. Earlier source-only Linux invocations failed to resolve Olyder in subprocesses. These aggregate timings are test-run measurements. The documentation-only example returned a read-only preview and a file-check pass with zero model calls.

**Independent review.** A separate Codex reviewer confirmed both phase validations and found no blocking issue in the scoped patch. The review also noted that validation of full deterministic evidence could move before a paid critic call. SDK snapshot/application binding remains a separate integrity gap. Herdr inventory showed an Antigravity session and two OpenCode sessions, one with a prior free-quota exhaustion notice. The command environment lacked Herdr managed-pane context for dispatch. The implementation, independent review and evaluation research used separate Codex agents. Transport and MCP evidence here comes from regression fixtures.

**Comparative evaluation readiness.** Reuse the current preregistration, trial records and holdout hash. The current two-arm scaffold compares conventional public checks with Olyder coordination. The command `python -m olyder.evals offline FRESH_OUTPUT` completed 30 scripted trials, 15 per arm. Each arm had 5 false completions, a 68.75% hidden check pass rate, zero evaluator errors, and zero missing submissions. It cannot establish the comparative value of adaptive selection or scanner coverage. For a live study, freeze one fixture, starting revision, prompt, tools, model settings and budgets across A (ordinary coding agent), B (public tests and a scanner), and C (the same tests and scanner under Olyder). Counterbalance repeated triplets. Capture contemporaneous completion signals and interventions, keep hidden scoring in a separately isolated controller, and record unknown usage explicitly. Require evidence of an intermediate subset and an independent full suite in C. No live trial was authorized with a provider budget. Compare the independent verifier environments described by [Harbor](https://github.com/harbor-framework/harbor/blob/main/docs-mintlify/tasks/verifier.mdx) and the frozen patch evaluation approach in [SWE-bench](https://www.swebench.com/SWE-bench/guides/evaluation/).

**Limits.** Fresh harness validation covers the transition between verification phases. SDK apply and resume revision binding, planner resource bounds, and evidence-state and redaction semantics remain open. Host execution has no OS containment. A representative measurement of harness rebuild overhead and live A/B/C developer outcomes remains pending.


2026-11-27. Baseline is GitHub `main` at `5f594d0` (0.5.0b2).
Development is on `feat/verification-reliability` in a separate worktree.
Security controls and redaction work are tracked in [PR #14](https://github.com/Ratnadeep-2007/Olyder/pull/14), which was open at baseline.

## Capability audit

These states apply to the cited paths and tests. A line marked VERIFIED covers the tested scope.
Review [architecture](../ARCHITECTURE_V05.md), the [threat model](../THREAT_MODEL.md),
[limitations](../KNOWN_LIMITATIONS.md), and the existing [interoperability roadmap](../INTEROPERABILITY_ROADMAP.md)
before changing their guarantees.

| Area | State and evidence | Gaps and follow-up |
| --- | --- | --- |
| A. Core | VERIFIED for CLI/SDK deterministic verdicts, mandatory coverage, blocked checks, and beta version consistency. See `tests/test_sdk.py`, `test_v05_verdict.py`, and `test_release_metadata.py`. IMPLEMENTED for versioned specs and plugin contracts in `config.py`, `contracts.py`, and `interfaces.py`. | PARTIAL for unified execution and capability diagnostics. The legacy engine has a weaker trust boundary. Built-in and registered plugin types share dispatch. Check evidence v1 covers the existing result rows. A scanner findings contract is MISSING. |
| B. Repository context | PARTIAL. `impact.py` selects checks from explicit path mappings and falls back to the full suite. `workspace.py` applies bounded snapshots and sensitive-file exclusions. | MISSING for automatic language/framework/package-manager/lockfile/test discovery, Git diff and changed-symbol analysis, import graph, related source and test selection, AGENTS.md context indexing, automatic requirement mapping, and an invalidatable incremental index. Start with Git and local parsers. Defer Tree-sitter until a language-specific need is demonstrated. |
| C. Before development | VERIFIED for deterministic planning, spec validation, hashed requirements and protected acceptance inputs. IMPLEMENTED for optional AI planning, manual requirements and user-reviewed executable checks. | PARTIAL for semantic ambiguity, edge-case, security and missing-test suggestions. Contract revision history is MISSING. |
| D. Agents | IMPLEMENTED for CLI, skills, SDK, MCP, structured verification outputs, report retrieval, Codex/OpenCode/Claude and custom adapters, capabilities, timers, cancellation, recovery and usage observation. VERIFIED with synthetic adapters and installed OpenCode help. | BLOCKED for a live OpenCode run by its quota. Claude and Codex live managed runs and Antigravity desktop are unverified here. A managed Antigravity adapter is DEFERRED pending a documented integration and test. |
| E. Correction loop | VERIFIED by synthetic SDK tests for independent checks, feedback, targeted repair, regressions, protected inputs and final coverage. IMPLEMENTED for attempt, time and usage limits, checkpoint recovery, repeated signatures and stall handling. | PARTIAL for longer oscillation cycles and recovery after uncertain provider execution. Agent output stays separate from deterministic verdicts. |
| F. Security scanners | PARTIAL. Command and registered plugin checks can invoke reviewed tools with explicit grants. Report redaction exists. | MISSING for a scanner contract, detection of tool versions and DB freshness, normalized severity/CVE/CWE/location/fingerprints, deduplication, baselines and reviewed suppressions, offline compatibility, SARIF, and scanner-aware repair rescans. Evaluate Gitleaks, OSV-Scanner and Semgrep before wider tooling. |
| G. Review framework | VERIFIED for command-based tests/builds and API checks in local fixtures. IMPLEMENTED for optional browser scenarios and custom quality checks. | PARTIAL for requirement and regression reports. Native reporting for lint/types/complexity/duplication/architecture, performance/memory, mutation/property/flaky-test analysis, licenses, SBOM and provenance is MISSING. Integrate tools as demand becomes concrete. |
| H. Optional AI | IMPLEMENTED for advisory review of criteria and evidence, model endpoints, context/budget limits and unavailable-review handling. VERIFIED that an AI reply cannot override an observed failure. | PARTIAL for configurable review policy and privacy. Diff/context findings with locations, deduplication, focused corroboration, existing-agent review, and independent local/cloud live validation remain open. |
| I. CLI | VERIFIED for example workflows, JSON, policy modes, permission gating, release metadata, help and offline operation. IMPLEMENTED for doctor, status/report/resume/cancel, setup and budget options. | PARTIAL for automatic project inference, diagnostics of callable vendor launchers and conventional terminal presentation. Dedicated security/review commands are DEFERRED until their shared contracts exist. |
| J. Interoperability | IMPLEMENTED for MCP stdio, read-only ACP v1, Python SDK, reusable GitHub Actions and scoped HTTP. Bounded inputs, server permissions, structured errors and run IDs are covered by protocol tests. | PARTIAL for protocol conformance, versioned artifacts and independent real clients. The new MCP handshake, ACP TCK and vendor editor tests remain open. |
| K. Reporting | IMPLEMENTED for JSON, Markdown, HTML, PR summaries, coverage, expected/observed details, checker/spec hashes, run identifiers, environment, duration, usage and attempts. VERIFIED for blocked and passed outcomes in this iteration. | PARTIAL for revision identity, reproduction details, cross-run history and distinct policy statuses. Dedicated findings/SARIF, scanner versions, stable evidence IDs and graphical coverage are MISSING. |
| L. Own security | IMPLEMENTED for threat model, explicit API permissions, credential filtering, path containment, no-network Docker by default and protected acceptance inputs. Existing tests cover report privacy, local API access, symlinks, tampering and resource bounds. | PARTIAL for Windows reparse-point, untrusted instruction and network enforcement evidence. Review and adopt PR #14 through the owner workflow. A tracked SECURITY.md and dependency update configuration are MISSING. |
| M. Efficiency | IMPLEMENTED for reproducible paired fixtures, bounds, explicit incremental selection and no mandatory model cost. Existing results are described in [benchmark notes](../BENCHMARK_V05.md). | PARTIAL for measured startup/verification cost. Measure installation size, memory and context overhead before claiming improvements. Scanner/cache reuse and parallel execution are DEFERRED pending evidence. |
| N. Documentation | IMPLEMENTED for README quickstart, specs, CLI, agents, MCP, CI, examples and limits. Prior CI covers install outside the source tree. | PARTIAL for migration guidance, scanner documentation, fresh editor validation and sustained use on real pull requests. |

## Iteration 1 — OpenCode usage integrity

**Problem.** A `step_finish` with a missing part or token object could be ignored after another step reported counts. Olyder could then present the partial observation as complete and price it.

Scores use the mission weights for developer value, reliability, alignment, feasibility, maintainability, and efficiency, in that order.

| Candidate | Scores | Weighted | Decision |
| --- | --- | ---: | --- |
| Preserve incomplete OpenCode usage | 4/5/5/5/5/5 | 4.70 | Implement. Local repro and existing budget API cover the failure. |
| Add detached Git initialization for OpenCode | 3/4/4/4/3/4 | 3.60 | Defer. Antigravity raised parent Git discovery. Verify with the real CLI and test non-Git compatibility before requiring Git. |
| Accept additional finish reasons | 3/3/4/4/4/5 | 3.50 | Defer. A provider-level reason is insufficient evidence for the format emitted by supported OpenCode releases. |
| Replace CLI supervision with an ACP client | 3/3/3/2/2/3 | 2.80 | Defer. Session and permission negotiation can help future clients. The existing CLI adapter only needs conservative observation today. |

**Acceptance.** Missing or invalid core token counts in any observed finish event keep
`usage_complete` false. Preserve valid observations and the separate completion status.
Complete and duplicate events keep their existing behavior. Incomplete usage has no
price estimate. No new dependency, CLI flag, or report field.

**Change and evidence.** `src/olyder/agents.py` and `tests/test_universal_review.py`.
Four regression cases failed before the fix. One malformed-count case already passed.
After the fix, the affected suites passed 61 tests and the full Linux suite passed
388 with four opt-in checks skipped (three Docker, one Chromium). The native Linux
baseline was 383 passed and four skipped. The first WSL attempt used a Windows
linked worktree and failed the Git-history benchmark check because Linux Git could
not resolve the Windows gitdir path. A Linux-native QA checkout resolved that.

## Iteration 2 — Self-verification and release documentation

**Acceptance.** Keep the development checks in a versioned spec with explicit
requirements and protected test paths. Running the spec with execution permission
must run both check groups. Without permission both groups must remain blocked.
Both runs must use the same contract hash and make zero model calls. The current
limitations page must agree with the release metadata.

**Change and evidence.** `olyder.dev.json` and `docs/KNOWN_LIMITATIONS.md`.
The named spec passed on Linux. Its report contained 67 verification tests and
70 agent tests. With no execution grant it reported both checks blocked and
returned exit 1. Both runs used SHA-256
`448acd089b6c1c4f6efa69cb917fcbf957cb5e17ebd2b4266bf05904d21af743` and zero model calls.
Beta 2 is published on PyPI and matches the checked-in version. [PyPI Beta 2](https://pypi.org/project/Olyder/0.5.0b2/)

Run from the repository root using an environment with the source checkout and pytest available.

```sh
python -m olyder plan --spec olyder.dev.json
python -m olyder verify --spec olyder.dev.json --allow-exec --output .olyder/dogfood
```

The conventional full suite remains a separate validation step. The spec does
not exercise live provider accounts, Docker, or browsers.

## Iteration 3 — Correct MCP server version

**Problem and decision.** MCP initialization identified Olyder as `0.4.0`
even though the CLI and distribution identify themselves as `0.5.0b2`.
Read the version from the shared package constant. Preserve the existing
protocol revision, capability data, and response shape.
[MCP 2025-03-26 lifecycle](https://modelcontextprotocol.io/specification/2025-03-26/basic/lifecycle)

**Change and evidence.** `src/olyder/mcp.py` and `tests/test_release_metadata.py`.
The new test failed against the hardcoded version and passed after the fix.
The final Linux run used Python 3.14.4 and passed 390 tests, including live local
Chromium. Three Docker tests were skipped. The installed Docker client could
not reach the Docker Desktop daemon. The final development-spec report passed
with the same contract hash, two executed checks, and zero model calls.
It contains 68 verification tests and 70 agent tests. Local HTML and JSON
artifacts are under `.olyder/mission-evidence/`.
No new runtime dependencies or performance claims.

## Research and independent review

Sources checked 2026-11-27.

- OpenCode documents newline-delimited JSON for `run --format json`, explicit model
  selection and a separate ACP transport. Local OpenCode 2.3.2 confirmed `--format`,
  `--model` and `--agent` through help. High confidence in the invocation, limited
  confidence in event compatibility across releases without live captures.
  [OpenCode CLI](https://opencode.ai/docs/cli/commands/) · [OpenCode ACP](https://opencode.ai/docs/cli/acp/)
- Upstream tracked a stream that omitted a final finish event. The issue is marked
  closed with a linked patch. It does not establish behavior for the installed
  binary or make missing usage safe to estimate.
  [OpenCode issue 53207](https://github.com/anomalyco/opencode/issues/53207)
- CodeRabbit documents scoped guidance and explicit checks. That supports the
  decision to record concrete requirements separately from advisory guidance.
  The inference is about product design, independent of its internal implementation.
  [CodeRabbit review instructions](https://docs.coderabbit.ai/pr-reviews/review-instructions)
- Antigravity read the absolute worktree and reported Gravitas available. Its review
  raised Git-root discovery and alternate finish reasons as follow-up hypotheses.
  It reported no actionable findings in the accounting change, development spec,
  or MCP version change after inspecting their diffs and tests.
  Both OpenCode panes displayed DeepSeek V4.1 Flash Free and hit their daily limit.
  No OpenCode research reply or live model-backed compatibility evidence was available.

## Ordered roadmap

| Priority | Implementation | Current state |
| --- | --- | --- |
| P0 | Reliable, structured builder–verifier communication | VERIFIED for the versioned retry message, executable handoff, and incremental repair scenarios. |
| P0 | Unified check registry and evidence schema | VERIFIED for built-in and registered-plugin dispatch and evidence v1 across the four tested entry points. Scanner-specific fields remain future work. |
| P0 | Real agent repair-loop validation | VERIFIED with an externally managed coding agent on the cart fixture. PARTIAL for vendor CLI supervision. |
| P1 | Repository context engine | PARTIAL. Start with a read-only Git and file inventory. Keep existing explicit impact mappings conservative. |
| P1 | Semgrep, OSV-Scanner and Gitleaks | MISSING. Compare tool contracts and choose one adapter before adding others. |
| P1 | Automatic acceptance-contract generation | PARTIAL. Deterministic planning exists. Generated checks need user review before execution or use as an oracle. |
| P2 | Contextual AI reviewer | PARTIAL. The current optional critic reviews declared requirements and observations. |
| P2 | Advanced review categories and optimization | DEFERRED until performance baselines and integration demand justify them. |

## Iteration 4 — Builder handoff and incremental repair

**Decision.** Keep the existing JSON string field and version the outer message. A
native nested feedback object would simplify new clients but break consumers of
the string field. A sidecar adds mount, cleanup, and change-tracking work.
Antigravity independently preferred the inline envelope over a sidecar. Its
nested-object proposal was deferred for compatibility with current executables.

**Acceptance.** Oversized feedback remains valid JSON with accurate omission
counts and bounded excerpts. Each included check maps to its requirements.
Literal prompt data survives argv interpolation. Old executable templates still
receive their workspace path. A claimed pass from a builder does not affect the
verdict. Intermediate check selection must not be mistaken for a regression.
The full final suite still detects a regression and prevents application.

**Evidence.** The previous code stopped during the subprocess retry when the
builder tried to parse truncated feedback. It also stopped a three-attempt
incremental fixture after two attempts because an omitted passing check was
counted as a regression. Regression tests cover both issues and the literal
workspace placeholder. A fresh coding agent received actual structured Olyder
findings for a synthetic cart and edited only the implementation. An independent
reverification changed both checks from fail to pass under SHA-256
`2cb4af0f22e21eb021cb7cbf4747b589f65a2ec8de5852c5a1ef134f26231370`.
The verifier used zero model calls. Local reports are under
`.olyder/live-repair-p0/.olyder/`. Antigravity found no actionable issues in its
first implementation review.

## Iteration 5 — Check dispatch and evidence

**Acceptance.** Spec loading and execution resolve built-in and registered
plugin types through the same dispatch. Existing checks and execution grants
preserve behavior. A trusted plugin is callable only with the existing grant.
CLI JSON, SDK, MCP, and local HTTP must report the same pass, fail, and blocked
check rows and coverage under the same contract. Timing and entry-point metadata
can differ.

**Change.** Separate built-in handlers share one dispatch resolver with spec
loading. Existing per-type validators remain in configuration. Add the evidence
version alongside existing check rows and verify the contract with a
cross-entry-point test. The Linux Python 3.14.4 regression suite passed 395 tests,
including live Chromium. Three Docker checks were skipped with the daemon unavailable.
The original development contract passed its 69 verification and 70 agent
tests under the same hash with zero model calls. Antigravity reported no actionable
findings in its second review. No dependencies were added and no performance gains
were measured. A fresh tester also launched the MCP stdio server and CLI against
the same disposable fixture with execution disabled. Both reported a passing
file check, a blocked command check, and evidence schema v1. The command
marker was absent from the fixture and the CLI's detached workspace.
[Builder and evidence contract](../UNIVERSAL_GUIDE.md#builder-messages-and-check-evidence)

**Research for iterations 4 and 5.** Sources checked 2026-11-27.
RFC 8259 permits bounds and requires conforming output. Inline messages can drop
whole entries before serialization. JSON Schema distinguishes bounded string
fields from structured objects. ACP defines a separate session protocol with
streamed updates. It does not define Olyder's portable feedback or evidence
fields. The reliability conclusions are based on local tests. The sources
establish format and protocol, with no guarantee about specific vendor behavior.
[RFC 8259, December 2017](https://www.rfc-editor.org/rfc/rfc8259)
[JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12/json-schema-validation)
[ACP prompt turn](https://agentclientprotocol.com/protocol/v1/prompt-turn)

## Iterations 6 and 7 — External tasks and revision-bound approval

**Baseline.** The implementation branch was at `0a9202b`, three commits ahead of
the fetched GitHub main. The original checkout held uncommitted edits and was
left in place. A clean Linux baseline passed 395 tests, including Chromium.
Three live Docker checks were skipped.

**Audit and decision.** The CLI and SDK already manage subprocess builders and
store lifecycle checkpoints in `RunStore`. The engine owns deterministic
verdicts, `contracts.py` maps evidence to requirements, and `report.py` writes
the artifacts. `workspace.py` captures the trusted inputs, while the execution
and backend modules own containment and grants. The agent adapters and telemetry
parsers address subprocesses. MCP and ACP provide read-oriented agent entry
points. None of those paths had a task that an existing agent could submit and
repair across sessions. The packaged and repository skills now describe that
handoff.

Antigravity compared a local gate with a queue and confirmed the repository root.
Reusing the same state store and protected verifier was feasible without a
migration. A generic queue and provider-specific messaging adapter are deferred
until an integration needs delivery and reconnect behavior. A spec hash alone
does not identify the implementation, so the gate also binds the captured files,
modes, directory paths, policy and report digest.

**Primary research checked 2026-11-27.** Herdr documents agent discovery, prompt,
waiting, and transcript reads. Local Herdr 0.9.5 exposed those commands. Waits
observe agent lifecycle and can settle without proving a particular turn's
outcome. CodeRabbit documents status checks and configurable merge enforcement.
Its review status has skipped and rate-limited cases. The design inference is
to keep transport state separate from deterministic acceptance and let the
calling orchestrator enforce the final result.
[Herdr automation](https://herdr.dev/tui/docs/agent-automation/)
[CodeRabbit status check](https://docs.coderabbit.ai/pr-reviews/status-check)

**Acceptance and results.** A submission supplies only the assigned identifier
and observed revision. Missing execution permission blocks command checks.
Failed tests produce structured repair evidence. A controller approval is a
separate transition and can only authorize the fully verified revision. Stale
revisions, changed reports, unapproved submissions and cancelled tasks close the
gate. The public CLI covers open, status, submit, verify, completion and gate.
The local command suite tests credential filtering and concurrent verification
and cancellation.

The final Linux suite passed 399 tests, including live Chromium, with three
Docker checks skipped. Antigravity found no actionable issues in its defensive
review. A fresh externally managed agent repaired a synthetic cart from a real
`repair.requested` message. The controller reverified the new revision, recorded
approval on attempt two, and opened the keyless gate for that revision only.
Both attempts used the same locked spec and the verifier made zero model calls.
Those local reports are under `.olyder/coordination-live/.olyder/`.
[Coordination guide](../COORDINATION.md)

**Limits.** The first external task flow is local and pull-based. The agent ID
routes work and the controller key authorizes verification and approval within
protected local state. Isolate the controller and run store from agents that
should not have access to them. The gate does not apply the proposal, control
agent lifecycles, or set repository merge policy. Multi-agent registration,
capability-based routing, persistent delivery and native Herdr, MCP, and ACP
task transports remain open.

## Iterations 8–10 — Agent registry, durable delivery, and transports

**Baseline.** The branch `feat/agent-communication` starts at the external task
PR head `3fc002b`. The baseline passed 399 Linux tests with live Chromium.
Three local Docker checks were skipped.

**Design.** Keep the agent records and task delivery rows in RunStore's SQLite
database. Event insertion shares the task transition transaction. This avoids
a second queue and the gap between committing a verdict and publishing it.
Persisted message IDs make acknowledgement idempotent. A session replacement
does not inherit the old session's tasks or messages. Role and declared
capabilities affect new routing, while approval remains a controller operation.

**Transports.** The opt-in bound MCP server exposes inbox, acknowledgement,
task status, and submission. Its controller can grant automatic verification
of submitted revisions. Repeating a handled revision returns the same attempt.
The Herdr adapter discovers native sessions through the documented CLI,
checks the enrolled pane before sending, and pushes an inbox pointer.
Timeouts remain uncertain and are not automatically retried. An agent can
always pull an unacknowledged message through its bound session.

**Research checked 2026-11-27.** Antigravity independently compared an outbox
with a separate queue and native Herdr push with scoped MCP pull. SQLite
documents transaction behavior. MCP documents tool schemas and tool result
errors. Herdr distinguishes a pane from a native agent session. A Herdr wait
can settle without identifying a specific turn, and a timeout can follow
delivery. The outbox, scoped binding, and pointer design are Olyder decisions
based on these boundaries. Local Herdr 0.9.5 supported the tested commands.
[SQLite transactions](https://sqlite.org/lang_transaction.html)
[MCP tools, 2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26/server/tools)
[Herdr automation](https://herdr.dev/tui/docs/agent-automation/)

**Validation.** The Linux suite passed 405 tests, including live Chromium,
with three Docker smoke tests skipped. Tests cover atomic outbox rollback, role and availability
routing, session replacement, acknowledgement and reconnect, MCP authority
boundaries, and uncertain Herdr delivery without retry. Antigravity found no
actionable issues in its implementation review.

**Live handoff.** The adapter discovered four Herdr panes in `w1`. A real
stdio MCP client submitted a synthetic cart proposal, received a failure, and
reconnected with the same pending repair ID and attempt number. Herdr notified
Antigravity, which pulled and acknowledged the record, repaired the proposal,
and submitted the new revision. A fresh MCP process verified attempt two.
The controller then approved the exact revision. Replaying the submission
left the attempt count at two and the verifier used zero model calls.
Local evidence is under `.olyder/agent-communication-live/.olyder/`.

**Local measurements.** On WSL Linux with Python 3.14.4, 20 paired runs used
a two-file synthetic repository and one file check. Median open → submit →
verify was 461.99 ms for unregistered tasks and 459.64 ms for registered tasks.
A separate run measured about 200 ms for both paths, so the absolute time
varied across runs. Median inbox read plus two acknowledgements in the final
run was 1.85 ms. All 40 expected messages were acknowledged. Process peak RSS
was 28,852 KiB and median
registered run database size was 36,864 bytes. These are fixture observations
with zero model calls. They do not measure hosted provider or Herdr wait time.
[Coordination guide](../COORDINATION.md)

## Iteration 11 — Paired agent evaluation

On 2026-11-28, the evaluation branch started at `2fd3a7b`, the head used by
PR #16. OpenCode researched primary benchmark sources and Antigravity reviewed
the design and implementation. Keeping development and scoring separate avoids
exposing the held-out oracle during development. The new runner uses normal
public tests in A and the existing protected Olyder task verifier and gate
in B. Unlike the older benchmark, it compares workflows with and without
Olyder and preserves a separate scoring phase. A third arm remains optional.
[Harbor task environments](https://github.com/harbor-framework/harbor/blob/main/docs-mintlify/tasks/environment.mdx)

The initial checkout pilot established equal starting bytes and detected
a public-example-only solution. It then expanded to checkout, authorization,
attendance, inventory and refactoring. Thirty scripted runs covered three
pairs per task. Both arms solved 10/15, passed 33/48 held-out assertions and
had five false completion signals. Separate private scoring used 15 cases
written by an independent reviewer after submission. Both arms passed 31/45
assertions on that oracle. The private oracle is kept outside the repository.
Candidate exceptions count as failed checks, distinct from runner errors.

The scripted run used zero model calls. Median public-check time delta was
231.88 ms on this WSL fixture run, and Linux runner peak RSS was 29,008 KiB.
These observations describe the harness and Olyder bookkeeping on these small
tasks. A live study still requires budget authorization for the chosen
provider and an available isolated runner. The local Docker daemon was
unavailable, so no live trials were run.
[Evaluation guide](../../evaluations/README.md)

## Continuation checkpoint

1. Extend the transport layer with operator-approved reassignment of an existing
   task to a replacement session and higher-volume inbox delivery controls.
   Keep the task gate as the authority. Review agent session scopes before
   introducing any background dispatch service.
2. Validate the managed OpenCode and Codex repair adapters using an approved live
   provider or a local model and a disposable project. OpenCode's configured
   free pane still showed a quota block. This session did not exercise a
   model-backed vendor CLI through Olyder's managed backend.
3. Implement a small read-only repository context inventory. Capture languages,
   build and test declarations and changed files before adding indexing or
   inferred test selection. The Git docs checked 2026-11-27 describe stable
   machine-oriented status output and standard ignore rules.
   [Git status](https://git-scm.com/docs/git-status) · [Git ls-files](https://git-scm.com/docs/git-ls-files)
4. Compare official Semgrep, OSV-Scanner and Gitleaks contracts, then pick one
   scanner with reproducible local fixtures. Protect severity and suppression
   policy. Validate blocked and malformed-output cases before exposing verdicts.
5. Recheck against PR #14 after owner review and merge.
