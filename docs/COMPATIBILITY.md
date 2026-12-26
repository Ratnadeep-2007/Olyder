# Olyder compatibility and migration

## Acceptance specs

A spec without `schema_version` uses version 1. Existing version 1 checks still run and each check has implicit requirement coverage. Use version 2 for explicit requirements and mappings from those requirements to check IDs. Preserve the IDs when migrating and get fresh approval for changed checks. For a future format, use a verifier that supports it or migrate a copy before verification.

## Evidence and recovery

The verification JSON field `check_evidence_schema_version` is independent of the acceptance spec version. Evidence schema 2 adds raw command `exit_code` to check rows. Older reports may omit both fields. A consumer should display missing or `null` exit codes as unknown and use the row?s `status` for its verdict. `olyder report RUN_ID` can read stored legacy evidence. A checkpoint from a different verifier revision or an unsupported workspace schema needs a fresh verification with the original approved spec. Keep the old report for comparison.

## Installed skills

Run `python -m olyder setup codex` in the intended workspace, substituting your editor as needed. Setup preserves a different existing file and tells you when it needs attention. Review or back up local edits before using `--force`. Setup changes the installed skill only; it does not approve an acceptance spec.
