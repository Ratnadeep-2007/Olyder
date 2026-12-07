# Experimental verification profiles

## Decision

Use one protected verification engine and one acceptance contract, not separate
long-running AI verifiers. Profiles group named requirements and their checks,
and can keep designated checks selected during an incremental repair attempt.
They do not have their own permissions or independent approval authority.

The first milestone is deliberately small. It reuses the existing requirement
coverage, explicit impact mappings, verification loop, evidence and revision
gate. No new runtime dependency, model call, scanner executable, service or
database is introduced.

## Configure

In a schema-version 2 specification, add a top-level field:

```json
{
  "verification_profiles": {
    "codebase": {
      "requirement_ids": ["functional", "regression"],
      "always_run": false
    },
    "security": {
      "requirement_ids": ["access-control"],
      "always_run": true
    },
    "ideation": {
      "requirement_ids": ["feasibility"],
      "always_run": false
    }
  }
}
```

These IDs must already exist in the contract. A profile cannot define commands,
permissions, additional acceptance semantics or a model. Schema-version 1
specifications can also group their implicit check-based requirements. Names
may use letters, numbers, underscores, dots and hyphens (up to 64 characters).
There may be up to 32 profiles; overlaps are allowed, and the engine still
executes each selected check only once per attempt. Unknown fields and invalid
or duplicate references are rejected. Unassigned requirements still apply.
The conservative default for always_run is true.

## Preview and execute

From the repository root, with the branch installed:

```sh
python -m olyder profile-plan --spec olyder.profiles.example.json
python -m olyder profile-plan --spec olyder.profiles.example.json --changed-path README.md
python -m olyder verify --spec olyder.profiles.example.json --output .olyder/profiles-demo
```

The preview performs no checks, model calls or repository writes. Paths are
explicit caller-supplied relative paths, not an inferred Git diff. Repeat
--changed-path or --failed-check as needed. The preview lists intermediate
selection, always-run checks, unassigned requirements and the full final suite.
Unknown or ambiguous impact mappings select the full suite; no supplied change
information also selects all checks in the preview. Actual intermediate
selection is opt-in through the existing incremental setting. Regular verify
and the external task verifier still run the full suite.

The JSON report contains verification_profile_evidence, also included in the
Markdown and HTML acceptance/policy metadata. Profile evidence is scoped to
the current attempt only. Omitted checks or unmapped requirements do not pass
a profile; blocked checks remain blocked. A profile pass is not a completion
approval, and an overall blocked/failed/needs_review verdict must not be
overridden by profile evidence. Mandatory requirements and the final full
suite retain their existing semantics. Optional requirements remain optional
even if a profile has incomplete evidence.

The example verifies two document-existence checks only. It does not verify
software correctness, security, or the commercial merits of an idea.
Feasibility is intentionally unverified. Use the existing idea command for
optional analysis; an idea or AI opinion is not executable proof.

## Security and compatibility

Review the original acceptance contract and keep it, test inputs, controller
state and any scanner configuration outside the builder's writable boundary.
Profiles never grant execution or network privileges. Host execution is not an
isolation boundary. The checker digest now includes profile/configuration and
impact code; previously recorded task approvals may require fresh verification
after upgrading to this branch.

Security checks can use reviewed existing command checks with explicit
execution permission. A command's exit code alone is not a comprehensive
vulnerability report. No native scanner adapter is added in this milestone.

## Remaining milestones and acceptance criteria

1. Run the existing full CI matrix and profile tests. Keep main unchanged until
   the draft is reviewed. Measure setup time and check overhead on an actual
   project; do not claim performance improvements from a planning preview.
2. Perform a live paired evaluation (same agent, input, public tests and budgets;
   independently protected holdout oracle). Record missed defects, false
   completion, wall time, interventions and actual observed consumption.
3. Choose one security scanner after comparing official contracts (e.g.
   Semgrep, OSV-Scanner, Gitleaks). Require pinned versions, protected policy,
   structured findings, explicit unavailable/malformed-output handling,
   and fixtures covering both clean and vulnerable code. No silent success.
4. Build read-only repository inventory and conservative automatic change
   detection. Include deletions, renames, configurations, and unknown paths.
   Require a full final run; compare against the full-suite baseline.
5. Improve profile findings and deduplication with stable evidence identities.
   Conflicting mandatory requirements must remain unresolved until a trusted
   controller changes the contract, not trigger an endless repair loop.
6. Consider architecture/ideation assessment only as advisory or linked to
   explicit observable evidence. No claims of optimality, market success or
   total security.

Out of scope: multiple engines, always-on agents, native scanner integration,
automatic requirement generation, automatic repository inference, dashboards,
untrusted plugin loading, parallel/distributed verification and new approval
mechanisms. These require separate evidence and review.
