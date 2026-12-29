"""Human and machine-readable reports. Escape all untrusted text in HTML."""
from __future__ import annotations

import html
import json
import re
import shutil
import time
from tempfile import TemporaryDirectory
from collections import Counter
from pathlib import Path

from .privacy import redact, redact_values


def _safe_values(value):
    return redact_values(value)


def _md(value):
    return re.sub(r'([\\`*_{}\[\]()#+.!|>])',r'\\\1',html.escape(str(value)))


def _evidence_summary(checks: list, metrics: dict, requirements: dict) -> list[str]:
    outcomes = Counter(check["status"] for check in checks)
    declared = metrics.get("declared_checks")
    counts = f"{outcomes['pass']} passed, {outcomes['fail']} failed, {outcomes['blocked']} blocked"
    other = len(checks) - outcomes["pass"] - outcomes["fail"] - outcomes["blocked"]
    if other:
        counts += f", {other} other"
    if type(declared) is int and declared >= len(checks):
        summary = [f"Checks selected: {len(checks)} of {declared} ({counts})"]
    else:
        summary = [f"Check outcomes: {counts}" if checks else "No check results recorded."]

    if requirements:
        satisfied = sum(requirement.get("satisfied") is True for requirement in requirements.values())
        summary.append(f"Requirements with passing evidence: {satisfied} of {len(requirements)}")
    mandatory = [requirement for requirement in requirements.values() if requirement.get("mandatory", True)]
    if mandatory:
        satisfied = sum(requirement.get("satisfied") is True for requirement in mandatory)
        summary.append(f"Mandatory requirements with passing evidence: {satisfied} of {len(mandatory)}")
    return summary


class ReportDeadlineExceeded(TimeoutError):
    """The acceptance report was not published before the deadline."""


def save_report(report: dict, output_dir: Path, *, exported: dict[str, str] | None = None,
                deadline: float | None = None, discard_exports: tuple[str, ...] = ()) -> dict[str, str]:
    report=_safe_values(report)
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    json_path, md_path, html_path = (output_dir / n for n in ("report.json", "report.md", "report.html"))
    metadata = {k: report[k] for k in (
        "requirement_coverage", "verification_profile_evidence", "independent_critic_status", "selected_checks",
        "full_suite_selected", "full_suite_executed", "policy", "stop_reason", "acceptance_integrity",
        "run_id", "functional_verdict", "budget_verdict", "accounting",
        "wall_seconds", "environment", "verification_selection", "resource_usage", "warnings",
        "artifact_refs", "verification_target", "application_status", "repaired_check_ids", "checker_sha256"
    ) if k in report}
    checks = report["checks"] if isinstance(report.get("checks"), list) else []
    metrics = report["metrics"] if isinstance(report.get("metrics"), dict) else {}
    coverage = report.get("requirement_coverage")
    requirements = {
        key: value for key, value in coverage.items() if isinstance(value, dict)
    } if isinstance(coverage, dict) else {}
    summary = _evidence_summary(checks, metrics, requirements)
    unresolved = [
        (identifier, "No checks linked" if requirement.get("check_ids") == [] else "Passing evidence is incomplete")
        for identifier, requirement in requirements.items()
        if requirement.get("mandatory", True) and requirement.get("satisfied") is not True
    ]
    coverage_note = ""
    if "execution_coverage_percent" in metrics:
        coverage_note = (
            "Execution coverage is the share of declared checks reported as passed or failed. "
            "A command may exit before its assertions run."
        )
    md = ["# Olyder Verification Report", "", f"**Goal:** {_md(report.get('goal',''))}", f"**Status:** {report.get('status','unknown')}", f"**Spec SHA-256:** `{report.get('spec_sha256','')}`", f"**Attempts:** {report.get('attempts',0)}", "", "## Evidence summary", ""]
    md.extend(f"- {line}" for line in summary)
    if unresolved:
        md.extend(["", "### Unresolved mandatory requirements", ""])
        md.extend(f"- {_md(' '.join(identifier.splitlines()))}: {reason}" for identifier, reason in unresolved)
    md.extend(["", "## Acceptance checks", ""])
    for c in checks:
        exit_note = f", exit code {c['exit_code']}" if type(c.get("exit_code")) is int else ""
        md.append(f"- **{_md(c['id'])}** — {c['status'].upper()} ({_md(c['type'])}{exit_note}, {c['duration_ms']}ms)")
        # Full raw evidence (already capped and redacted upstream), not a
        # flattened excerpt: exit code and output tail are the proof.
        evidence = str(c.get("details", "")).replace("```", "` ` `")
        md.extend(["", "  ```text", *[f"  {line}" for line in evidence.splitlines() or [""]], "  ```", ""])
    md.extend(["", "## Detailed metrics", ""])
    if coverage_note:
        md.extend([coverage_note, ""])
    md.extend(["```json", json.dumps(metrics, indent=2), "```", "", "## Verification", "", _md(report.get("verifier_note", "Not requested")), "", "## Budget", "", "```json", json.dumps(report.get("budget", {}), indent=2), "```", "", "## External evidence", ""])
    for src in report.get("sources", []):
        md.append(f"- {src['url']} — {src['status']} ({src.get('reason','')})")
    md.extend(["", "## Limitations", "", "A passing report proves only the declared checks ran and passed in the observed environment. It does not prove that all possible real-world requirements are satisfied."])
    if "agent_usage" in report:
        md.extend(["", "## Coding-agent telemetry (observed, not enforced)", "", "```json",
                   json.dumps(report["agent_usage"], indent=2), "```"])
    if "execution_isolation" in report:
        md.extend(["", "## Execution isolation", "", "```json",
                   json.dumps(report["execution_isolation"], indent=2), "```"])
    md.extend(["", "## Acceptance and policy evidence", "", "```json", json.dumps(metadata, indent=2), "```"])
    e = html.escape
    rows = "\n".join(f"<tr><td>{e(str(c['id']))}</td><td class='{e(c['status'])}'>{e(c['status'])}</td><td>{e(str(c['type']))}</td><td class='mono'>{e(str(c['exit_code'])) if type(c.get('exit_code')) is int else '—'}</td><td>{e(str(c['duration_ms']))} ms</td><td><pre>{e(str(c['details']))}</pre></td></tr>" for c in checks)
    summary_rows = "".join(f"<li>{e(line)}</li>" for line in summary)
    unresolved_section = ""
    if unresolved:
        unresolved_rows = "".join(f"<li>{e(identifier)}: {e(reason)}</li>" for identifier, reason in unresolved)
        unresolved_section = f"<h3>Unresolved mandatory requirements</h3><ul>{unresolved_rows}</ul>"
    metrics_text = e(json.dumps(metrics, indent=2))
    metrics_note = f"<p>{e(coverage_note)}</p>" if coverage_note else ""
    source_rows = "".join(f"<li>{e(s['url'])}: {e(s['status'])}</li>" for s in report.get("sources", []))
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olyder Verification Report</title><style>
:root {{
  color-scheme: light;
  --page: #ffffff; --text: #172033; --muted: #435168;
  --pass: #12633b; --fail: #a22527; --blocked: #765000;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    color-scheme: dark;
    --page: #141922; --text: #f3f6fa; --muted: #bdc8d9;
    --pass: #8ee8af; --fail: #ffa8ad; --blocked: #f9d078;
  }}
}}
body {{
  background: var(--page); color: var(--text);
  font: 15px/1.55 system-ui, -apple-system, sans-serif;
  max-width: 1100px; margin: 36px auto; padding: 0 20px; overflow-wrap: anywhere;
}}
h1 {{ font-size: 1.9rem }}
.subtle, small {{ color: var(--muted) }}
.stat {{
  display: inline-block; padding: 10px 18px;
  border: 1px solid #8886; border-radius: 8px; margin-right: 8px;
}}
.table-scroll {{ overflow-x: auto }}
.table-scroll:focus-visible {{ outline: 2px solid var(--text); outline-offset: 2px }}
table {{ border-collapse: collapse; width: 100%; min-width: 36rem; margin-top: 18px }}
th, td {{ border-bottom: 1px solid #8885; padding: 10px; text-align: left; vertical-align: top }}
.pass, .fail, .blocked {{ font-weight: 700 }}
.pass {{ color: var(--pass) }}
.fail {{ color: var(--fail) }}
.blocked {{ color: var(--blocked) }}
pre {{ white-space: pre-wrap; overflow-wrap: anywhere; margin: 0 }}
.mono {{ font-family: ui-monospace, monospace }}
</style></head><body><h1>Olyder</h1><p class="subtle">Independent, evidence-based verification report</p><h2>{e(report.get('goal',''))}</h2><p><span class="stat">Status: <strong>{e(report.get('status',''))}</strong></span><span class="stat">Attempts: {e(str(report.get('attempts',0)))}</span><span class="stat">Model tokens: {e(str(report.get('budget',{}).get('spent',0)))}</span></p><p><small>Acceptance specification: {e(report.get('spec_sha256',''))}</small></p>
<h2>Evidence summary</h2><ul>{summary_rows}</ul>{unresolved_section}
<h2 id="acceptance-tests">Acceptance tests</h2><div class="table-scroll" role="region" aria-labelledby="acceptance-tests" tabindex="0"><table><thead><tr><th>Scenario</th><th>Status</th><th>Type</th><th>Exit code</th><th>Duration</th><th>Evidence (raw output tail)</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>Detailed metrics</h2>{metrics_note}<pre>{metrics_text}</pre>
<h2>Independent verifier</h2><p>{e(report.get('verifier_note',''))}</p><h2>Source evidence</h2><ul>{source_rows}</ul><h2>Coding-agent usage (post-hoc, not a provider quota)</h2><pre>{e(json.dumps(report.get("agent_usage", {}), indent=2))}</pre><h2>Execution isolation</h2><pre>{e(json.dumps(report.get("execution_isolation", {}), indent=2))}</pre><h2>Acceptance and policy evidence</h2><pre>{e(json.dumps(metadata, indent=2))}</pre><h2>Scope</h2><p>Only defined acceptance checks are covered. This report does not establish production security or full real-world correctness.</p></body></html>'''
    exports = exported or {}
    for name in (*exports, *discard_exports):
        if not name.replace("-", "_").isidentifier():
            raise ValueError("Invalid exporter name")
    export_paths = {name: output_dir / (name + ".txt") for name in exports}
    payloads = {
        **{path: redact(exports[name]) for name, path in export_paths.items()},
        md_path: "\n".join(line.rstrip() for line in md) + "\n",
        html_path: page,
        json_path: json.dumps(report, indent=2, ensure_ascii=False) + "\n",
    }
    # Complete every write before replacing the previous reports. Publish the
    # machine-readable report last so readers can use it as the completion record.
    with TemporaryDirectory(prefix=".olyder-report-", dir=output_dir) as temporary:
        staging = Path(temporary)
        previous = staging / "previous"
        previous.mkdir()
        for destination, payload in payloads.items():
            (staging / destination.name).write_text(payload, encoding="utf-8")
            if destination.exists() or destination.is_symlink():
                shutil.copy2(destination, previous / destination.name, follow_symlinks=False)

        def check_deadline():
            if deadline is not None and time.monotonic() >= deadline:
                raise ReportDeadlineExceeded("Report publication exceeded the verification deadline")

        published = []
        try:
            # Retire stale exports with the same rollback protection as replacements.
            for name in discard_exports:
                destination = output_dir / (name + ".txt")
                if destination.is_file() or destination.is_symlink():
                    destination.replace(previous / destination.name)
                    published.append(destination)
            for destination in payloads:
                check_deadline()
                (staging / destination.name).replace(destination)
                published.append(destination)
            # The final JSON replacement can itself cross the deadline.
            check_deadline()
        except OSError:
            for destination in reversed(published):
                backup = previous / destination.name
                if backup.exists() or backup.is_symlink():
                    backup.replace(destination)
                else:
                    destination.unlink()
            raise
    return {"json": str(json_path), "markdown": str(md_path), "html": str(html_path),
            **{name: str(path) for name, path in export_paths.items()}}
