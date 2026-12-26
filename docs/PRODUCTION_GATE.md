# Production readiness gate

Unresolved required evidence blocks a readiness claim. Record the exact source
revision or candidate tree, operating system, Python interpreter, reviewed
spec hash, Olyder run ID and raw check exit codes on the pull request.

| Area | Evidence before sign-off |
| --- | --- |
| User workflow | CLI, SDK and stdio clients run with representative local fixtures, including failure and recovery. |
| Verdict integrity | Mandatory command checks, protected proposal revision, staged apply, and a critic that cannot override deterministic failure. |
| Security | Reviewed permission boundaries and a repeat run of the defensive regressions. See [security checks](SECURITY_CHECKS.md) and the [threat model](THREAT_MODEL.md). |
| Compatibility | Windows, Linux, and macOS CI evidence, byte-identical skill copies, legacy spec and report handling. |
| Packaging | Verified package contents and clean wheel install. See the [release runbook](PYPI_RELEASE.md). |
| Documentation | Active links and runnable examples checked against the candidate behavior. |

Use a local integration candidate to test a set of unmerged pull requests.
Keep this evidence tied to the candidate tree. The separate branches remain
reviewable against main. Hosted results from one branch do not prove a
different integrated tree.

QA records PASS, FAIL, or BLOCKED from the executed checks. An independent
reviewer tests the feature when authorized and reports findings for QA to
reproduce. The Release Manager checks outstanding risk, platform and evidence
gaps before any readiness decision. The owner approves any merge or release.

A skipped runtime is unverified unless another run supplies the required
evidence. Report observed test coverage and the [known limits](KNOWN_LIMITATIONS.md)
alongside the verdict. Review reports before sharing them.
