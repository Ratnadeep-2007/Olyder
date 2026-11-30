# Olyder evaluation on ClipVault

29 November 2026

## Verdict

**Olyder made a concrete impact on ClipVault’s verification workflow.** Across five recorded pilot runs, it produced a requirement-level record of what passed, what could not run, and when an integrity guard stopped verification before the checks started. An early run passed both commands while the overall verdict stayed at `needs_review`. Later runs confirmed that the GUI build still passed while Windows Application Control blocked the lifecycle executable. A contributor could use that evidence to identify the next diagnostic step without treating a successful build as release approval.

The pilot supports Olyder as an acceptance verifier around existing tests. The lifecycle assertions supply the behavior checks. Olyder supplies the contract, detached execution, integrity checks, and evidence trail. The pilot measured neither time saved nor production defects prevented. Developer virality is a testable hypothesis with a credible demo and limited public traction.

## What was evaluated

ClipVault is a Windows clipboard utility with timed vault sessions. The current contract specifies activation with Ctrl+Alt+Shift+Space. It defines seven requirements, six linked to two automated commands and one requiring desktop evidence. The historical evidence comes from ClipVault’s local Olyder run database and latest saved report. The follow-up used the locally installed Olyder **0.4.0** with a temporary copy of the current source, including working-tree changes. Public documentation for the newer beta describes distribution and integrations. Those beta capabilities were outside the ClipVault test. [Acceptance contract](olyder.json) · [Implementation plan](IMPLEMENTATION.md) · [Public package release](https://pypi.org/project/Olyder/0.5.0b2/)

## How the workflow worked

1. The project defined the requirements, stable check IDs, commands, expected output, and protected paths in `olyder.json`. `olyder plan` resolved the mappings deterministically and printed a contract hash.
2. `olyder verify --allow-exec` ran the commands using a detached copy of the project on Windows. It kept trusted verification inputs, including `Acceptance.cs` and `build.ps1`, separate from the candidate files. The default host execution mode ran commands with the invoking Windows user’s permissions.
3. `windows-build` compiled the WinForms executable and checked that its PE header identified the Windows GUI subsystem. `lifecycle` compiled the controller and its fake-host test harness, ran it, and required exit code zero and the expected pass message. Both commands had a 60-second limit.
4. Olyder linked each result to its requirement IDs and recorded the run ID, check details, timings, coverage, and verdict. The CLI wrote HTML, Markdown, and JSON reports under the ignored `.olyder/` directory. The recorded verification-only runs used zero model calls. [Contract](olyder.json) · [Build script](build.ps1) · [Lifecycle harness](Acceptance.cs)

The lifecycle suite covers standby inactivity, explicit saves and retrievals, simulated shortcut conflicts, partial activation failure, cleanup, and recovery. The fake host gives the suite control over simulated clipboard, hotkey, and timer behavior. Actual desktop behavior requires Windows evidence. The current `desktop` requirement is mandatory and has an empty check list, so two passing commands alone cannot produce a full contract `PASS`. [Lifecycle harness](Acceptance.cs#L81) · [Manual desktop check](README.md#verify)

## Original pilot results

The database contained five completed records on 28 November 2026. Run IDs are shortened below. The latest saved reports correspond to `cdc11c61`.

| Run | Verdict | Observed evidence |
|---|---|---|
| `36e21a8b` | `needs_review` | Both commands passed. The build took 735 ms and lifecycle took 5,437 ms. The goal in this earlier contract named a different activation shortcut. |
| `238a4d05` | `blocked` | Olyder recorded `integrity_violation` before any check result. |
| `10cc2aa6` | `blocked` | Olyder again recorded `integrity_violation` before any check result. |
| `de8a7c1d` | `failed` | GUI build passed. Windows Application Control prevented the generated `Acceptance.exe` from running. |
| `cdc11c61` | `failed` | GUI build passed again in 703 ms. Windows Application Control again prevented `Acceptance.exe` from running. |

The integrity records establish that a guard fired. The evidence reviewed here establishes neither which files triggered those records nor the cause of the integrity mismatch. The Windows Application Control output identifies an execution problem before the lifecycle assertions could run. Olyder 0.4.0 classified both occurrences as a check failure and preserved the diagnostic in the output tail. The original artifacts are in `.olyder/runs/runs.sqlite3` and `.olyder/report.json`.

## Follow-up validation

| Experiment | Result | What it establishes |
|---|---|---|
| Unmodified contract with Olyder 0.4.0, run `d4d27982` | `failed`, exit 1. Both PowerShell invocations rejected `build.ps1` under the execution policy. | The current contract hits an environment-dependent failure before compilation in this session. This is distinct from the pilot’s restriction on launching the compiled executable. |
| Direct compiler runs on the same source snapshot | GUI build passed with PE subsystem 2. `Acceptance.cs` and `BackgroundChecks.cs` both compiled and printed their pass messages. | The two suites and the GUI flag were independently confirmed for the snapshot. The Olyder verdict still describes the failed invocation of the original contract. |
| Deliberate regression on a temporary source copy | Removed the timed-session deactivation after retrieval. The lifecycle executable exited nonzero with “Retrieval did not write, release resources, and return to standby.” | The existing test detects a concrete behavioral regression. This control was run directly, so it demonstrates the test suite’s sensitivity and does not establish unique defect detection by Olyder. |

The fresh report called the two rejected invocations **100% execution coverage** because both declared command processes were attempted. A reader must inspect the check details to know whether any assertions actually ran. The follow-up required no changes to ClipVault source or Windows policies.

## Skill assessment

| Area | Evaluation |
|---|---|
| Acceptance criteria and traceability | Demonstrated. The contract identifies the expected behavior and reports which evidence satisfies it. The early run shows the value of a review state when both commands return success. |
| Integrity and audit trail | Demonstrated at the workflow level. Two runs stopped before execution and the other three retained check outcomes and diagnostics. The pilot provides no adversarial validation of the integrity model. |
| Failure diagnosis | Useful with friction. The saved output distinguishes a Windows policy problem from an assertion failure. A top-level `failed` badge and “100% execution coverage” can obscure that distinction. |
| Coverage of today’s product | Incomplete. CI calls the two existing checks directly and also runs `BackgroundChecks.cs`. The Olyder contract never calls that third suite, which exercises save hotkeys and the nine-slot persistent controller. Live tray, actual shortcut conflicts, focused-app copy and paste, and app exit still require desktop evidence. [CI workflow](.github/workflows/ci.yml#L22) · [Background tests](BackgroundChecks.cs#L165) · [Current app behavior](README.md#use-the-vault) |
| Agent skill behavior and ROI | Partially evidenced. The workflow ran the real CLI and retained deterministic evidence. The history cannot establish how consistently different editors discover or follow the skill, or whether Olyder reduced review time, model cost, or escaped defects compared with the same tests in CI. Automated repair and AI review were outside the pilot. |

## Developer adoption and viral potential

The strongest audience is developers who already use coding agents and have build or test commands but want a reviewable answer to **“Which requirements did this change actually satisfy?”** In Stack Overflow’s 2026 survey, 48% of respondents to its AI trust question said they trust AI when they can easily verify the output. The public Olyder repository documents multiple editor entry points, a GitHub Actions starter, and an HTML evidence report. These support the distribution hypothesis. The public GitHub page as checked on 29 November showed **0 stars and 0 forks**, and this evaluation found no evidence of repeat usage across independent teams. [Stack Overflow Developer Survey](https://survey.stackoverflow.co/2026/ai/data#trust-in-ai-tools) · [Olyder repository](https://github.com/Ratnadeep-2007/Olyder)

The shareable part is the evidence. A short demo can run an existing acceptance check, show a known regression fail, and open a report that ties the result to a product requirement. A separate frame can show a missing desktop requirement or an environment block. For a fair comparison, run the same tests in plain CI and show what Olyder adds to the review, such as the requirement mapping and run history. Use a sanitized report for public sharing because the raw report includes local paths and command output.

To test adoption, run a small external pilot with projects that already have tests. Measure time from install to a meaningful first report, completion without maintainer help, repeat verification on a second change, whether a teammate uses the report in review, and new trials attributable to a shared report. Pair the plain-CI and Olyder-assisted runs on the same changes and measure time to identify a missing requirement or diagnose a blocked test. Repeat use and teammate referrals are stronger evidence than downloads or stars alone.

## Highest-priority follow-ups

1. Report an environmental block separately from an assertion failure. Show commands attempted, checks completed, and requirements with passing evidence as distinct counts.
2. Bring the contract up to date with `BackgroundChecks.cs` and the persistent indicator behavior. Define how real desktop evidence is recorded so a reviewer can see exactly what remains open.
3. Reproduce the original pilot’s outcomes on a reviewed Windows setup where signed or approved test binaries can run. Use a deterministic public demo with a known failing revision, a passing revision, and an example of incomplete coverage.

## Claim supported for public use

> We used Olyder to verify ClipVault, a Windows clipboard utility. It tied executable checks to product requirements, recorded a passing GUI build separately from a Windows policy block on the lifecycle test, and kept the overall verdict open when more evidence was needed. The verification used zero model calls.
