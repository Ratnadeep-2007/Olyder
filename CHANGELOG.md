# Changelog

## Unreleased

## 0.6.0 - 2027-01-01

- Fixed a false PASS risk. Late report writes are rolled back and stale PASS exports are thrown away. (#50)
- Added security criteria to the skill approval step, so security checks are drafted before code is approved. (#33)
- Protected credentials in verification evidence and diagnostics. (#37)
- Made workspaces portable and rejected editor junctions that could point outside the workspace. (#38)
- Bounded workspace hashing and measured large verification runs. (#39)
- Kept verification evidence consistent when storage fails. (#40)
- Documented and tested legacy spec, report, and skill compatibility. (#41)
- Proved SDK, MCP, ACP, and reusable workflow integrations. (#42)
- Made wheel contents reproducible and pinned CI actions. (#43)
- Added correlated lifecycle events and clearer setup diagnostics. (#44)
- Defined and verified the enterprise readiness gate. (#45)
- Validated security boundaries and recorded local approvals. (#46)
- Added a code quality gate and made HTML reports readable offline. (#47)
- Proved fresh wheel onboarding and documented every command. (#48)
- Documented maintainer review and repository governance. (#49)
- Hardened Docker and repair checks. Launch errors are blocked, timeout exit codes are kept, and repair evidence, fake AI review, and Docker availability are verified. (#34, #35)
- Aligned guides and examples with observed verification. (#36)
- Documented environment-resolved executables in acceptance commands.
- Added the EGM bridge guide for plan review followed by Olyder verification.
- Added a runnable local version of the GitHub Actions starter and checked
  local links in the active guides.

## 0.5.3 — 2026-12-23

- Skill-first flow: the agent drafts acceptance checks from your task and gets one approval, instead of you hand-writing olyder.json. Reports now show each command check's raw exit code and an output tail as evidence (evidence schema v2).
- Closed a copy-time timing gap: a file mutated during the apply copy is now caught before unverified bytes reach your project, and the verification harness proves it holds exactly the validated proposal.
- GitHub Actions workflows updated to Node 24 majors.

## 0.5.2 — 2026-12-21

- SDK apply/resume is now bound to the exact verified revision: if the code changes after verification, resume refuses instead of applying against a different revision (PR #24).
- Release and CI workflows updated to the 0.5.2 artifact names.

## 0.5.1 — 2026-12-08

- Includes the adaptive verification fix (squash-merged from PR #22).
- PyPI listing rebuilt from the corrected README: stable install instructions, no beta wording.
- Release and CI workflows updated to the 0.5.1 artifact names.

## 0.5.0 — stable PyPI release, task coordination, and security checks

- Published **Olyder `0.5.0`** to PyPI (`v0.5.0`), updated docs and workflows to target `0.5.0`, and enabled stable release uploads via Trusted Publishing.
- Refreshed onboarding in `README.md` with the cart-pricing replay GIF, sanitized ClipVault case study, `.claude-plugin` metadata, portable replay launch paths, and Evidence summary sections near the top of HTML and Markdown reports.
- Added local security verification checks (`olyder.security.json`, `docs/SECURITY_CHECKS.md`) and JSON credential redaction in reports.
- Added detached task coordination (`olyder task`), workspace agent registry/delivery and optional Herdr integration (`olyder agent`), and offline paired agent evaluations (`olyder bench`).

## 0.5.0b2 — simpler setup and pull request checks (historical prerelease)

- Install from PyPI and run Olyder with `python -m olyder`. The Codex and
  Antigravity guides show how to check that your editor found the workspace skill.
- Replay a broken cart discount and its fix with the same tests. Olyder writes
  a report for each result and makes zero model calls.
- Add Olyder to a pull request with a reusable GitHub Actions workflow. The
  run summary shows the verdict and failing checks, and the full report is
  available to download. File checks work by default. Command checks are opt-in.

## 0.5.0b1 — first PyPI beta

- Published to PyPI under the name **Olyder**.
- Offline pass/fail demo with real verification reports, exercised from the built wheel.
- Antigravity setup guide and a GitHub Actions starter with verdict summaries
  and downloadable acceptance evidence.
- Protected test inputs reject new conventional acceptance files and preserve root pytest configuration.
- Managed subprocesses and Chromium exclude Olyder's verifier and local API tokens.
- One-command editor skill setup, including project and global native skill
  locations, conflict-safe repeated installs, and correct `description` metadata.
- GitHub Actions builds/checks wheel and sdist and clean-installs the wheel
  across Windows, Ubuntu and macOS.
- Release-tag and version consistency validation, content/secret checks,
  and PyPI Trusted Publishing through an approval-gated GitHub environment.
- All previously documented limitations remain: no real paid vendor benchmark,
  no provider-enforced quota cap, and no complete ACP TCK. Experimental ACP
  external-client support remains **unmerged** in a separate draft PR.
- First public upload requires the package owner's PyPI account and publisher
  authorization; committing this candidate alone does not publish it.


## Development history before 0.5.0

### v0.5 foundations

- Explicit schema-2 requirement coverage and subset/critic completion guards.
- Decimal ledger library and opt-in progress-aware retry modes.
- Conservative adapter flags and evidence in all report formats.
- At this checkpoint, runtime monetary integration, the detached harness, durable recovery, and paired benchmarks were still planned.

### Universal engine

- Versioned adapter/backend/model/verifier/event interfaces and protected SDK orchestration.
- Detached acceptance snapshots, source application checks and explicit plugin permissions.
- Runtime Decimal admission, verifier reserves, usage provenance, dated pricing and manual receipt reconciliation.
- Transactional run IDs/checkpoints, cancellation, restricted recovery and retention controls.
- Dependency-aware intermediate selection with mandatory final full verification; no result cache.
- CLI diagnostics/state/report/benchmark commands, SDK, server-granted local MCP execution and read-only loopback API.
- Windows/Ubuntu/macOS matrix, Docker SDK smoke, executable paired pilot and new adversarial tests.
- No production tag, hard quota, live paid-vendor benchmark or exhaustive-security claim.
