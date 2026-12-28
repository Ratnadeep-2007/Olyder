"""Specification loading and strict validation. Specifications are intentionally small."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Spec:
    path: Path
    root: Path
    raw: dict
    digest: str

    @property
    def checks(self) -> list[dict]:
        return self.raw["checks"]

    @property
    def goal(self) -> str:
        return self.raw["goal"]


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ConfigError("Duplicate JSON field in specification")
        fields[key] = value
    return fields


def _valid_url(value, schemes):
    if not isinstance(value, str) or any(character.isspace() or ord(character) < 32 for character in value):
        return False
    try:
        parsed = urlparse(value)
        port = parsed.port
        return (parsed.scheme in schemes and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and (port is None or port > 0))
    except ValueError:
        return False


def _valid_argv(value):
    return (isinstance(value, list) and bool(value)
            and all(isinstance(arg, str) and arg and "\0" not in arg for arg in value)
            and bool(value[0].strip()))


def load_spec(path: str | Path) -> Spec:
    file = Path(path).expanduser().resolve(strict=True)
    if not file.is_file():
        raise ConfigError("Specification must be a file")
    content = file.read_bytes()
    if len(content) > 256_000:
        raise ConfigError("Specification too large (256 KB maximum)")
    try:
        obj = json.loads(content, object_pairs_hook=_unique_fields)
    except (ValueError, UnicodeError) as exc:
        raise ConfigError(f"Invalid JSON: {exc}") from exc
    if not isinstance(obj, dict) or not isinstance(obj.get("goal"), str) or not obj["goal"].strip():
        raise ConfigError("Specification must contain a nonempty string 'goal'")
    checks = obj.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ConfigError("Specify at least one acceptance check")
    from .checks import is_registered_check

    ids = set()
    for i, c in enumerate(checks):
        if not isinstance(c, dict):
            raise ConfigError(f"Check {i} must be an object")
        if not isinstance(c.get("id"), str) or not c["id"].strip() or c["id"] in ids:
            raise ConfigError(f"Check {i} has missing or duplicate id")
        ids.add(c["id"])
        kind = c.get("type")
        if not is_registered_check(kind):
            raise ConfigError(f"Check {c['id']}: type must be file, command, http or browser")
        if kind == "command":
            argv = c.get("argv")
            if not _valid_argv(argv):
                raise ConfigError(f"Check {c['id']}: argv must be a nonempty string list")
        if kind == "file":
            if not isinstance(c.get("path"), str) or not c["path"].strip() or "\0" in c["path"]:
                raise ConfigError(f"Check {c['id']}: nonempty file path required")
            if "exists" in c and type(c["exists"]) is not bool:
                raise ConfigError(f"Check {c['id']}: exists must be boolean")
        if "contains" in c and not isinstance(c["contains"], str):
            raise ConfigError(f"Check {c['id']}: contains must be a string")
        if kind in ("command", "http", "browser"):
            timeout = c.get("timeout", 60)
            if type(timeout) is not int or not 1 <= timeout <= 300:
                raise ConfigError(f"Check {c['id']}: timeout must be an integer from 1 to 300")
        if kind == "command" and "exit_code" in c and (type(c["exit_code"]) is not int or not 0 <= c["exit_code"] <= 255):
            raise ConfigError(f"Check {c['id']}: exit_code must be an integer from 0 to 255")
        if kind in ("http", "browser"):
            if not _valid_url(c.get("url"), ("http", "https")):
                raise ConfigError(f"Check {c['id']}: valid http(s) URL without embedded credentials required")
        if kind == "http" and "status" in c and (type(c["status"]) is not int or not 100 <= c["status"] <= 599):
            raise ConfigError(f"Check {c['id']}: status must be an HTTP status code")
        if kind == "browser":
            steps = c.get("steps", [])
            if not isinstance(steps, list) or len(steps) > 50:
                raise ConfigError(f"Check {c['id']}: steps must be a list of at most 50 actions")
            required = {
                "click": ("selector",), "fill": ("selector", "value"),
                "expect_text": ("text",), "expect_url": ("pattern",),
                "navigate": ("url",),
            }
            for step in steps:
                if not isinstance(step, dict) or not isinstance(step.get("action"), str) or step["action"] not in required:
                    raise ConfigError(f"Check {c['id']}: invalid browser step")
                if any(not isinstance(step.get(field), str) or not step[field] for field in required[step["action"]] if field != "value"):
                    raise ConfigError(f"Check {c['id']}: missing/invalid browser step value")
                if step["action"] == "fill" and not isinstance(step.get("value"), str):
                    raise ConfigError(f"Check {c['id']}: fill value must be a string")
                if step["action"] == "expect_url":
                    pattern = step["pattern"]
                    if len(pattern) > 300:
                        raise ConfigError(f"Check {c['id']}: URL regex too long")
                    try:
                        re.compile(pattern)
                    except re.error as exc:
                        raise ConfigError(f"Check {c['id']}: invalid URL regex") from exc
                if step["action"] == "navigate":
                    if not _valid_url(step["url"], ("http", "https")):
                        raise ConfigError(f"Check {c['id']}: invalid browser navigation URL")
    sources = obj.get("sources", [])
    if not isinstance(sources, list) or len(sources) > 12 or not all(
        _valid_url(source, ("https",)) for source in sources
    ):
        raise ConfigError("sources must be at most 12 HTTPS URLs without embedded credentials")
    builder = obj.get("builder", {})
    if not isinstance(builder, dict):
        raise ConfigError("builder must be an object")
    if "argv" in builder and not _valid_argv(builder["argv"]):
        raise ConfigError("builder.argv must be a nonempty string list")
    model = builder.get("model")
    if "model" in builder and (not isinstance(model, str) or not model.strip()
                               or len(model) > 512 or "\0" in model):
        raise ConfigError("builder.model must be a nonempty string of up to 512 characters without NUL")
    if "incremental" in obj and type(obj["incremental"]) is not bool:
        raise ConfigError("incremental must be boolean")
    if "provider" in builder:
        from .adapters import get_agent
        try:
            get_agent(builder["provider"])
        except (ValueError, TypeError) as exc:
            raise ConfigError("builder.provider must name an explicitly registered adapter") from exc
    env_names = builder.get("env", [])
    if not isinstance(env_names, list) or len(env_names) > 20 or not all(
        isinstance(name, str) and name.isidentifier() for name in env_names):
        raise ConfigError("builder.env must contain at most 20 environment variable names")
    protected = obj.get("protected_paths", [])
    if not isinstance(protected, list) or len(protected) > 50 or not all(isinstance(x, str) and x.strip() for x in protected):
        raise ConfigError("protected_paths must be a list of up to 50 relative paths")
    for value in protected:
        safe_path(file.parent, value)
    limits = obj.get("limits", {})
    if not isinstance(limits, dict):
        raise ConfigError("limits must be an object")
    for key in ("max_iterations", "max_tokens", "max_seconds", "max_agent_tokens"):
        if key in limits and (type(limits[key]) is not int or limits[key] <= 0):
            raise ConfigError(f"limits.{key} must be positive integer")
    if limits.get("max_iterations", 1) > 20:
        raise ConfigError("limits.max_iterations must be from 1 to 20")
    policy = obj.get("policy", {})
    if not isinstance(policy, dict) or ("mode" in policy and policy["mode"] not in ("economy", "balanced", "thorough")):
        raise ConfigError("policy.mode must be economy, balanced or thorough")
    monetary = obj.get('budget', {})
    if not isinstance(monetary, dict):
        raise ConfigError('budget must be an object')
    from .ledger import money
    for key in ('max_cost_usd','builder_upper_bound_usd','verifier_reserve_usd','planner_upper_bound_usd','research_upper_bound_usd'):
        if key in monetary:
            money(monetary[key], positive=key == 'max_cost_usd')
    if type(monetary.get('strict',False)) is not bool:
        raise ConfigError('budget.strict must be boolean')
    if monetary.get('strict') and 'max_cost_usd' not in monetary:
        raise ConfigError('Strict monetary admission requires max_cost_usd')
    if monetary.get('currency','USD')!='USD':
        raise ConfigError('Runtime monetary admission currently supports USD only')
    if 'max_cost_usd' in monetary:
        from .ledger import BudgetLedger
        BudgetLedger('configuration-validation',monetary['max_cost_usd'],
                     verifier_reserve=monetary.get('verifier_reserve_usd','0'))
    if 'pricing' in monetary:
        from .accounting import PricingSnapshot
        if not isinstance(monetary['pricing'],dict):
            raise ConfigError('budget.pricing must be a dated versioned pricing snapshot')
        try:
            PricingSnapshot(**monetary['pricing'])
        except (TypeError,ValueError) as exc:
            raise ConfigError('Invalid pricing snapshot') from exc
    from .contracts import validate_requirements
    validate_requirements(obj, ids)
    from .profiles import validate_profiles
    validate_profiles(obj)
    return Spec(file, file.parent, obj, hashlib.sha256(content).hexdigest())


def safe_path(root: Path, path: str) -> Path:
    """Prevent relative paths and symlinks escaping a selected root for file checks."""
    if not path or Path(path).is_absolute():
        raise ConfigError("File check paths must be relative to workspace")
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ConfigError(f"File check path escapes workspace: {path}")
    return candidate


DEFAULT = {
    "schema_version": 2,
    "policy": {"mode": "balanced"},
    "goal": "Describe the user-visible outcome and requirements here",
    "checks": [
        {"id": "readme-exists", "type": "file", "path": "README.md", "exists": True},
        {"id": "unit-tests", "type": "command", "argv": ["python", "-m", "unittest", "discover", "-s", "tests"], "timeout": 60}
    ],
    "sources": [],
    "builder": {"argv": ["opencode", "run", "{prompt}"]},
    "limits": {"max_iterations": 3, "max_tokens": 30000, "max_seconds": 600}
}
