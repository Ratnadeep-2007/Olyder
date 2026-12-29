# Security audit and local approvals

Use `python -m olyder approve --by "QA Operator" --spec olyder.json` after reviewing the acceptance checks with the operator. The receipt records the supplied operator label, timestamp in Unix seconds, SHA-256 of the exact spec bytes, and accepted check IDs in local run storage. Retrieve it with `python -m olyder report RUN_ID`. The command executes no checks and grants no subprocess, network, or builder privileges. Changes to an approved contract require renewed approval. The label is self-asserted and local operators can edit the store. The receipt has no proposal to resume. Olyder's completed-run pruning keeps these receipts. Apply your organization's retention policy to approval records.

## Audit evidence

- Static lint checks syntax and undefined names. Bandit at medium severity and above exited 1 with one B108 finding in the Docker argument builder. The `/tmp` argument names a bounded tmpfs mounted inside the container. It is not a predictable host temporary file. The existing Docker policy tests cover the mount and isolation flags.
- Pip-audit exited 0 for eight resolved Python packages from the ACP and browser extras. The direct versions in that resolution were agent-client-protocol 0.12.1 and Playwright 1.66.1. The audit covers Python advisories for that resolution. Vendor executables and browser binaries need their own audit.
- The bounded credential scan checks tracked files plus review-selected local JSON, Markdown, and HTML reports. It looks for GitHub token, AWS key ID, and private-key signatures. Matches print rule names and paths only. This scope is the checked-out content and selected reports.

## Owner review

For production use, review the chosen container image, vendor executables, dependency resolution, and required audit retention. Keep signed or centrally retained approval records if policy requires authenticated identities or independent retention. Host execution and trusted Python callbacks have the caller's privileges. Docker egress and host credentials depend on the selected backend and permissions. See the [threat model](THREAT_MODEL.md) and [security checks](SECURITY_CHECKS.md).
