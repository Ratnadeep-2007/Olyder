# Maintainer review and release policy

## Branch protection

The repository owner configures protection for `main` in GitHub. Require pull requests, at least one eligible approving review, resolved conversations, and CI status checks observed on a trial pull request. Include the acceptance job and the supported-platform tests. Add quality and onboarding jobs as required once their unique names are confirmed. Disable force pushes and branch deletion. Require code-owner review once the owner confirms that an eligible independent reviewer is available. Record any emergency bypass and its follow-up review. These are proposed repository settings.

[GitHub branch protection reference](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## Review and changelog discipline

Each PR identifies its approved acceptance scope, full-suite evidence, relevant environment skips, and changes to permissions or dependencies. Add user-visible changes under Unreleased, or create that section above the latest release when it is absent. Use historical sections to record the behavior actually shipped. The owner reviews merge and release decisions separately.

## Deprecation and removal

Identify the exact CLI argument, API, or format affected. Document its replacement and migration steps. Keep supported behavior and regression tests through at least one public release containing the notice when a safe transition is possible. After that, an approved removal must return a migration diagnostic when the old entry point can still be recognized. A security-driven exception needs an owner-approved explanation, regression proof, and migration guidance in the changelog.

Evidence schema changes need format notes. Preserve a stable requirement ID through migration, and obtain fresh approval when an accepted check changes. Do not reinterpret missing historical exit codes.

## Security reports

Follow the [security policy](../SECURITY.md). The owner should enable GitHub private vulnerability reporting and confirm that the report button is available before inviting disclosures.
