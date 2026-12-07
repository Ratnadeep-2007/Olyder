"""Optional requirement-scoped verification profiles.

Profiles organize evidence and keep designated checks in intermediate repair
attempts. They never confer permissions, create an approval, or narrow the
authoritative final suite. Planning is read-only and uses explicit mappings.
"""
from __future__ import annotations

import re

from .config import ConfigError
from .impact import select_checks

_PROFILE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _requirements(raw: dict) -> dict[str, list[str]]:
    if "requirements" in raw:
        return {
            item["id"]: list(item.get("acceptance_check_ids", []))
            for item in raw["requirements"]
        }
    return {check["id"]: [check["id"]] for check in raw["checks"]}


def validate_profiles(raw: dict) -> None:
    if "verification_profiles" not in raw:
        return
    profiles = raw["verification_profiles"]
    if not isinstance(profiles, dict) or not 1 <= len(profiles) <= 32:
        raise ConfigError("verification_profiles must contain 1 to 32 named profiles")
    requirements = _requirements(raw)
    for name, profile in profiles.items():
        if not isinstance(name, str) or not _PROFILE_ID.fullmatch(name):
            raise ConfigError("Invalid verification profile name")
        if not isinstance(profile, dict) or set(profile) - {"requirement_ids", "always_run"}:
            raise ConfigError(f"Profile {name}: expected requirement_ids and optional always_run")
        ids = profile.get("requirement_ids")
        if (not isinstance(ids, list) or not ids or
                any(not isinstance(identifier, str) for identifier in ids) or
                len(set(ids)) != len(ids) or not set(ids) <= requirements.keys()):
            raise ConfigError(f"Profile {name}: requirement_ids must be unique known requirement IDs")
        if type(profile.get("always_run", True)) is not bool:
            raise ConfigError(f"Profile {name}: always_run must be boolean")


def profile_groups(spec) -> dict:
    requirements = _requirements(spec.raw)
    return {
        name: {
            "requirement_ids": list(profile["requirement_ids"]),
            "check_ids": sorted({
                check for identifier in profile["requirement_ids"]
                for check in requirements[identifier]
            }),
            "always_run": profile.get("always_run", True),
        }
        for name, profile in spec.raw.get("verification_profiles", {}).items()
    }


def always_run_check_ids(spec) -> set[str]:
    return {
        check for group in profile_groups(spec).values() if group["always_run"]
        for check in group["check_ids"]
    }


def select_profile_checks(spec, changed, failed):
    """Reuse existing conservative selection, adding protected profile checks.

    No permission or final-gate changes. Unknown paths, missing mappings or
    invalid dependency graphs still use the full suite.
    """
    return select_checks(spec.checks, changed, set(failed) | always_run_check_ids(spec))


def plan_profiles(spec, *, changed_paths=(), failed_check_ids=()) -> dict:
    """Read-only preview, not an execution or approval decision."""
    paths = list(changed_paths)
    failed = set(failed_check_ids)
    all_ids = {check["id"] for check in spec.checks}
    if not failed <= all_ids:
        raise ConfigError("Unknown failed check ID")
    if any(not isinstance(path, str) or not path or path.startswith("/")
           or "\\" in path or ":" in path or
           any(part in ("", ".", "..") for part in path.split("/")) for path in paths):
        raise ConfigError("Changed paths must be normalized repository-relative paths")
    if paths:
        selected, reason = select_profile_checks(spec, set(paths), failed)
    else:
        selected, reason = all_ids, "full_suite_no_change_information"
    groups = profile_groups(spec)
    assigned = {identifier for group in groups.values() for identifier in group["requirement_ids"]}
    return {
        "status": "planned_not_verified",
        "verification_performed": False,
        "spec_sha256": spec.digest,
        "selection_reason": reason,
        "selected_checks": sorted(selected),
        "final_required_checks": sorted(all_ids),
        "always_run_checks": sorted(always_run_check_ids(spec)),
        "unassigned_requirements": sorted(_requirements(spec.raw).keys() - assigned),
        "profiles": {
            name: {**group, "selected_checks": sorted(set(group["check_ids"]) & selected)}
            for name, group in groups.items()
        },
    }


def profile_evidence(spec, results: list[dict], coverage: dict) -> dict:
    """Summarize scoped evidence from this attempt only, never stale observations.

    A profile's passing evidence is not an independent approval, a security
    certification, or a statement that all relevant requirements were defined.
    """
    observed = {result["id"]: result["status"] for result in results}
    evidence = {}
    for name, group in profile_groups(spec).items():
        ids = group["check_ids"]
        missing = [identifier for identifier in ids if identifier not in observed]
        unresolved = [
            identifier for identifier in group["requirement_ids"]
            if coverage.get(identifier, {}).get("satisfied") is not True
        ]
        statuses = {observed.get(identifier) for identifier in ids}
        if "blocked" in statuses:
            status = "blocked"
        elif "fail" in statuses:
            status = "failed"
        elif missing or unresolved or not ids:
            status = "needs_review"
        else:
            status = "passed"
        evidence[name] = {
            **group,
            "evidence_status": status,
            "missing_check_ids": missing,
            "unresolved_requirement_ids": unresolved,
            "approval_authority": False,
        }
    return evidence
