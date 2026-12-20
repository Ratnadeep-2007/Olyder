# Olyder development checklist

**Progress:** 0/34 for the next release candidate.

Check off an item when its evidence is linked in the PR or release notes. Record the commit, environment, outcome, and any skipped or blocked checks. Keep historical runs, simulated fixtures, and live runs identifiable. The repository already documents the [0.5.0 release](docs/KNOWN_LIMITATIONS.md), the [offline evaluation pilot](evaluations/README.md), and [experimental verification profiles](docs/VERIFICATION_PROFILES.md).

## P0 — Reliability and security

- [ ] Triage current CI results and resolve any outstanding failures. Require passing jobs for the candidate commit on each platform in the supported CI matrix. [CI workflow](.github/workflows/ci.yml)
- [ ] Run the complete pytest suite on native Windows and Linux for the same commit. Preserve the original tests and 99-scenario matrix, run the matrix again, and record the reason for each skip or environment block. [99-scenario matrix](docs/QA_99_MATRIX.md)
- [ ] Verify that the builder cannot alter the locked contract, acceptance tests, test configuration, or declared custom verifier inputs used to determine the verdict. Cover both ordinary and nested project layouts. [Threat model](docs/THREAT_MODEL.md)
- [ ] Validate evidence integrity and revision-specific approvals. Check that changed source, criteria, or evidence invalidate approval for the previous revision and trigger re-verification.
- [ ] Verify that adaptive checks cannot produce a final PASS with skipped, blocked, or partial mandatory coverage. Exercise the full verification gate and fallback for unmapped changes.
- [ ] Integrate one established security scanner with a pinned version and protected configuration. Verify clean findings, policy violations, and execution errors with controlled fixtures, and retain reviewable evidence. [Verification profiles](docs/VERIFICATION_PROFILES.md)
- [ ] Verify permission and isolation defaults across the CLI, SDK, local MCP, and optional HTTP API. Cover explicit execution grants, sandbox startup failures, and the default no-network Docker configuration. [Threat model](docs/THREAT_MODEL.md)
- [ ] Exercise timeout, cancellation, and interrupted-run recovery. Confirm the resulting run state reflects incomplete verification and that recovery re-verifies proposals without replaying paid or mutating work.
- [ ] Review report, trace, and CI artifact redaction with synthetic credentials. Verify default log retention and review evidence before publishing it.

## P1 — Real-world comparative testing

- [ ] Define the comparison before running it. Record pinned agent, model, and tool versions, matched starting revisions, shared public checks, equal budgets, repeated trials, and independently scored held-out acceptance cases. Keep held-out cases outside the agent workspaces. [Evaluation protocol](evaluations/README.md)
- [ ] Establish a baseline using a coding agent in its normal workflow.
- [ ] Establish a baseline using conventional testing and security tools, and document what this baseline measures.
- [ ] Repeat the same development tasks with the same coding agent and Olyder enabled. Use the same scoring rules and report the differences in available tooling.
- [ ] Verify that a controlled RAG application returns only documents and citations permitted for each test tenant.
- [ ] Verify that a controlled MCP fixture enforces configured tool permissions for permitted and denied requests. Check Olyder's local MCP grants separately.
- [ ] Verify agent tool calls in a controlled application using synthetic data. Check expected tool selection, argument validation, and handling of denied or failed calls.
- [ ] Verify authentication and authorization in a sample application using a documented matrix of expected outcomes for signed-out users and each supported role.
- [ ] Complete native Windows testing with ClipVault. Record build, lifecycle, background-suite, and real desktop results, including any Windows Application Control or other execution blocks. [ClipVault case study](docs/CLIPVAULT_CASE_STUDY.md)
- [ ] Measure held-out correctness, false completion, elapsed time, repair attempts, and cost. Report trial counts, failures, missing submissions, and unknown costs.
- [ ] Publish reproducible comparative results with fixture revisions, tool versions, commands, sanitized trial records, and the study's limitations.

## P2 — Developer experience

- [ ] Simplify installation and initial configuration. Verify a clean install and a first local verdict without provider credentials.
- [ ] Provide ready-to-use verification profiles with documented prerequisites. Verify their behavior in sample projects and label experimental options. [Verification profiles](docs/VERIFICATION_PROFILES.md)
- [ ] Simplify Codex and Antigravity integration and validate the documented setup and invocation on supported clients. [AI assistants](docs/AI_ASSISTANTS.md) · [Antigravity](docs/ANTIGRAVITY.md)
- [ ] Improve reports and error messages so users can distinguish assertion failures, execution failures, and missing evidence and identify their next action.
- [ ] Document supported Python versions, platforms, and optional dependencies. Check compatibility for existing specs and document any migration steps.
- [ ] Onboard 5–10 independent developers. Record time to first verdict, where setup required help, and whether participants could interpret the report.
- [ ] Fix usability issues found during onboarding and repeat the affected workflows to confirm the fixes.

## P3 — Release readiness

- [ ] Prepare the next stable release candidate. Build the wheel and source distribution, verify package contents and version metadata, and smoke-test both artifacts in clean environments. [PyPI release runbook](docs/PYPI_RELEASE.md)
- [ ] Simplify the GitHub README and quickstart. Run every quickstart command against the candidate artifacts.
- [ ] Create three reproducible real-world demonstrations with sample inputs, commands, expected verdicts, and evidence showing why each verdict was reached.
- [ ] Publish the security limitations and supported capabilities. State which environments and integrations have live evidence, fixture evidence, or unresolved coverage. [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [ ] Document benchmark results in the release materials and link to the full comparative evaluation. Identify the revision and scope of each result.
- [ ] Prepare release notes and a remediation plan for a faulty release, including when to yank a package and how to issue a fixed version.
- [ ] Obtain owner approval before tagging or publishing. Verify the package version, artifact provenance, and clean installation from PyPI after publication.
