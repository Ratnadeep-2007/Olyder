"""Execute reproducible acceptance checks with observed evidence, not AI assertions."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib import error, parse, request

from .config import ConfigError, safe_path
from .execution import ExecutionError, docker_argv, managed_run, workload_environment
from .privacy import redact

CHECK_EVIDENCE_SCHEMA_VERSION = 1


@dataclass
class Result:
    id: str
    status: str  # pass | fail | blocked
    type: str
    duration_ms: int
    details: str

    def json(self):
        return asdict(self)


def _is_local_url(url: str) -> bool:
    """Only literal loopback hosts count as local (never trust hostnames that resolve privately)."""
    parsed = parse.urlparse(url)
    hostname = parsed.hostname or ""
    if hostname == "localhost":
        return True
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


def _require_network(url: str, allow_network: bool) -> None:
    if not allow_network and not _is_local_url(url):
        raise PermissionError("Non-local network access disabled; pass --allow-network after reviewing the URLs")


@dataclass(frozen=True)
class _CheckOptions:
    allow_exec: bool
    allow_network: bool
    deadline: float | None
    sandbox: str
    docker_image: str
    trace_dir: Path | None


def _run_plugin(check: dict, root: Path, options: _CheckOptions) -> tuple[bool, str]:
    allow_exec, allow_network = options.allow_exec, options.allow_network
    if not allow_exec:
        raise PermissionError('Verifier plugins require explicit execution permission')
    from .plugins import verify_plugin
    return verify_plugin(check,root,{'allow_exec':allow_exec,'allow_network':allow_network})


def _run_file(check: dict, root: Path, _options: _CheckOptions) -> tuple[bool, str]:
    p = safe_path(root, check["path"])
    expected = check.get("exists", True)
    if type(expected) is not bool:
        raise ConfigError("file exists must be boolean")
    if (p.exists() == expected) is False:
        return False, f"Expected exists={expected} for {check['path']}"
    if "contains" in check:
        if not p.is_file():
            return False, f"Expected a regular file for the text assertion at {check['path']!r}"
        with p.open("rb") as source:
            data = source.read(1_000_000).decode("utf-8", errors="replace")
        matched = check["contains"] in data
        detail = "matched" if matched else "did not match"
        return matched, f"Text assertion {detail} in {check['path']!r} (first 1000000 bytes)"
    return True, "File existence assertion"


def _run_command(check: dict, root: Path, options: _CheckOptions) -> tuple[bool, str]:
    allow_exec, deadline = options.allow_exec, options.deadline
    sandbox, docker_image = options.sandbox, options.docker_image
    if not allow_exec:
        raise PermissionError("Command execution disabled; pass --allow-exec after reviewing spec")
    timeout = min(300, max(1, int(check.get("timeout", 60))))
    if deadline is not None:
        timeout = min(timeout, max(0.01, deadline - time.monotonic()))
    try:
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as captured:
            command = check["argv"]
            from .control import current
            control = current.get()
            if control and control.check_backend is not None:
                command = control.check_backend.prepare(command, root, writable=False)
            elif sandbox == "docker":
                command = docker_argv(command, root, image=docker_image, writable=False)
            elif sandbox != "host":
                raise ExecutionError("Unknown execution isolation mode")
            outcome = managed_run(command, cwd=root, stdout=captured, timeout=timeout)
            length = captured.tell()
            captured.seek(max(0, length - 3000))
            output = captured.read()
            if "contains" in check:
                captured.seek(0)
                target = check["contains"]
                matched = target == ""
                previous = ""
                while not matched:
                    chunk = captured.read(65536)
                    if not chunk:
                        break
                    matched = target in previous + chunk
                    previous = chunk[-max(0, len(target) - 1):] if len(target) > 1 else ""
        output = redact(output)
        if outcome.timed_out:
            return False, f"Timed out: command process tree terminated after {timeout:.2f}s"
        success = outcome.returncode == check.get("exit_code", 0)
        if "contains" in check:
            success = success and matched
        return success, f"Exit {outcome.returncode}; output condition {'matched' if 'contains' in check and matched else 'not matched' if 'contains' in check else 'not configured'}; tail: {output}"
    except ExecutionError as exc:
        raise PermissionError(str(exc)) from exc


def _run_http(check: dict, _root: Path, options: _CheckOptions) -> tuple[bool, str]:
    allow_exec, allow_network = options.allow_exec, options.allow_network
    deadline = options.deadline
    if not allow_exec:
        raise PermissionError("HTTP checks disabled; pass --allow-exec after reviewing spec")
    _require_network(check["url"], allow_network)
    # GET only: no credentials, no arbitrary headers, no POST side effects.
    req = request.Request(check["url"], headers={"User-Agent": "Olyder/0.1"}, method="GET")
    class NoRedirects(request.HTTPRedirectHandler):
        # Never follow a redirect to a different or internal address implicitly.
        # Verify the redirect code explicitly, or declare the final URL as a new check.
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = request.build_opener(NoRedirects)
    try:
        timeout = min(30, int(check.get("timeout", 10)))
        if deadline is not None:
            timeout = min(timeout, max(0.001, deadline - time.monotonic()))
        try:
            response = opener.open(req, timeout=timeout)
        except error.HTTPError as exc:
            # HTTP 4xx/5xx is an observable response, not a transport failure.
            response = exc
        with response:
            status = response.status
            body = response.read(100_000).decode(errors="replace")
        ok = status == int(check.get("status", 200))
        if "contains" in check:
            ok = ok and check["contains"] in body
        return ok, f"HTTP status {status}; content condition {'checked' if 'contains' in check else 'not configured'}"
    except (error.URLError, TimeoutError) as exc:
        return False, f"HTTP failed: {type(exc).__name__}"


def _run_browser(check: dict, _root: Path, options: _CheckOptions) -> tuple[bool, str]:
    allow_exec, allow_network = options.allow_exec, options.allow_network
    trace_dir = options.trace_dir
    if not allow_exec:
        raise PermissionError("Browser checks disabled; pass --allow-exec after reviewing spec")
    _require_network(check["url"], allow_network)
    for step in check.get("steps", []):
        if step.get("action") == "navigate":
            _require_network(step["url"], allow_network)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError("Browser tests need: pip install 'olyder[browser]' and playwright install chromium")
    with sync_playwright() as pw:
        # Optional executable path permits a system Chromium install; by default
        # Playwright uses its managed browser binary.
        executable = os.getenv("OLYDER_CHROMIUM_PATH")
        browser = pw.chromium.launch(
            headless=True, executable_path=executable or None, env=workload_environment()
        )
        context = browser.new_context()
        trace_active = trace_dir is not None
        trace_ok = False
        if trace_active:
            context.tracing.start(screenshots=True, snapshots=True)
        if not allow_network:
            # Block subresource requests to non-loopback addresses in the browser.
            context.route("**/*", lambda route: route.continue_() if _is_local_url(route.request.url) else route.abort())
        page = context.new_page()
        try:
            timeout_ms = min(int(check.get("timeout", 30)) * 1000, 20000)
            page.goto(check["url"], timeout=timeout_ms)
            for step in check.get("steps", []):
                action = step.get("action")
                if action == "click":
                    page.locator(step["selector"]).click(timeout=5000)
                elif action == "fill":
                    page.locator(step["selector"]).fill(str(step["value"]), timeout=5000)
                elif action == "expect_text":
                    if str(step["text"]) not in page.locator(step.get("selector", "body")).inner_text(timeout=5000):
                        return False, f"Expected text not found: {str(step['text'])[:120]}"
                elif action == "expect_url":
                    if not re.search(step["pattern"], page.url):
                        return False, f"URL did not match pattern {step['pattern']}"
                elif action == "navigate":
                    page.goto(step["url"], timeout=timeout_ms)
                else:
                    raise ConfigError(f"Unsupported browser action: {action}")
            trace_ok = True
            return True, f"Browser scenario completed; final URL {page.url}"
        finally:
            if trace_active:
                if not trace_ok:
                    from hashlib import sha256
                    trace_dir.mkdir(parents=True, exist_ok=True)
                    name = sha256(check["id"].encode()).hexdigest()[:16] + "-browser-trace.zip"
                    context.tracing.stop(path=str(trace_dir / name))
                else:
                    context.tracing.stop()
            context.close()
            browser.close()


def _build_security_argv(check: dict) -> tuple[str, list[str]]:
    tool = check["tool"]
    exe = check.get("executable") or tool
    target = check.get("target", ".")
    if tool == "gitleaks":
        return exe, [exe, "detect", "--source", target, "--no-banner", "--no-git",
                     "--redact", "--report-format", "json", "--report-path", "-"]
    if tool == "osv-scanner":
        argv = [exe, "scan", "source", "--format", "json"]
        if check.get("offline"):
            argv.append("--offline")
        argv.append(target)
        return exe, argv
    if tool == "semgrep":
        cfg = check.get("config", "auto")
        return exe, [exe, "scan", "--config", cfg, "--json", "--quiet", target]
    raise ConfigError(f"Unsupported security scanner: {tool}")


def _parse_security_findings(tool: str, raw: str) -> list[dict]:
    text = raw.strip()
    if not text:
        raise RuntimeError(f"Malformed security scanner output from {tool}: empty output")
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise RuntimeError(f"Malformed security scanner output from {tool}: invalid JSON") from exc
    findings: list[dict] = []
    if tool == "gitleaks":
        if payload is None:
            return []
        if not isinstance(payload, list):
            raise RuntimeError("Malformed security scanner output from gitleaks: expected JSON array")
        for item in payload:
            if not isinstance(item, dict):
                raise RuntimeError("Malformed security scanner output from gitleaks: expected object item")
            findings.append({
                "rule_id": str(item.get("RuleID", "unknown"))[:100],
                "path": str(item.get("File", ""))[:240],
                "line": item.get("StartLine"),
                "severity": "HIGH",
                "message": redact(str(item.get("Description", "Secret detected")))[:200],
            })
        return findings
    if tool == "osv-scanner":
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise RuntimeError("Malformed security scanner output from osv-scanner: expected results list")
        for entry in payload["results"]:
            if not isinstance(entry, dict):
                raise RuntimeError("Malformed security scanner output from osv-scanner: invalid result entry")
            source_path = str((entry.get("source") or {}).get("path", ""))[:240]
            packages = entry.get("packages", [])
            if not isinstance(packages, list):
                raise RuntimeError("Malformed security scanner output from osv-scanner: invalid packages list")
            for pkg in packages:
                if not isinstance(pkg, dict):
                    raise RuntimeError("Malformed security scanner output from osv-scanner: invalid package entry")
                pkg_meta = pkg.get("package") or {}
                pkg_label = f"{pkg_meta.get('name', 'unknown')}@{pkg_meta.get('version', '?')}"
                vulns = pkg.get("vulnerabilities", [])
                if not isinstance(vulns, list):
                    raise RuntimeError("Malformed security scanner output from osv-scanner: invalid vulnerabilities list")
                for vuln in vulns:
                    if not isinstance(vuln, dict):
                        raise RuntimeError("Malformed security scanner output from osv-scanner: invalid vulnerability")
                    findings.append({
                        "rule_id": str(vuln.get("id", "unknown"))[:100],
                        "path": source_path,
                        "line": None,
                        "severity": "HIGH",
                        "message": redact(f"{pkg_label}: {vuln.get('summary', 'Vulnerability reported')}")[:200],
                    })
        return findings
    if tool == "semgrep":
        if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
            raise RuntimeError("Malformed security scanner output from semgrep: expected results list")
        for item in payload["results"]:
            if not isinstance(item, dict):
                raise RuntimeError("Malformed security scanner output from semgrep: invalid result entry")
            extra = item.get("extra") if isinstance(item.get("extra"), dict) else {}
            start = item.get("start") if isinstance(item.get("start"), dict) else {}
            findings.append({
                "rule_id": str(item.get("check_id", "unknown"))[:100],
                "path": str(item.get("path", ""))[:240],
                "line": start.get("line"),
                "severity": str(extra.get("severity", "WARNING"))[:32],
                "message": redact(str(extra.get("message", "Finding reported")))[:200],
            })
        return findings
    raise ConfigError(f"Unsupported security scanner: {tool}")


def _run_security(check: dict, root: Path, options: _CheckOptions) -> tuple[bool, str]:
    from .integrity import is_remote_security_config

    if not options.allow_exec:
        raise PermissionError("Security scanner checks disabled; pass --allow-exec after reviewing spec")
    tool = check["tool"]
    if tool == "osv-scanner" and not check.get("offline") and not options.allow_network:
        raise PermissionError("osv-scanner requires --allow-network unless offline=true")
    if tool == "semgrep" and is_remote_security_config(check.get("config", "auto")) and not options.allow_network:
        raise PermissionError("Remote semgrep config requires --allow-network; supply a local rule file or grant network")
    exe, command = _build_security_argv(check)
    from .control import current
    control = current.get()
    use_docker = options.sandbox == "docker"
    if not use_docker and not Path(exe).is_file() and shutil.which(exe) is None:
        raise RuntimeError(f"Security scanner unavailable: {tool} ({exe})")
    timeout = min(300, max(1, int(check.get("timeout", 60))))
    if options.deadline is not None:
        timeout = min(timeout, max(0.01, options.deadline - time.monotonic()))
    try:
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as captured:
            if control and control.check_backend is not None:
                command = control.check_backend.prepare(command, root, writable=False)
            elif options.sandbox == "docker":
                command = docker_argv(command, root, image=options.docker_image, writable=False)
            elif options.sandbox != "host":
                raise ExecutionError("Unknown execution isolation mode")
            try:
                outcome = managed_run(command, cwd=root, stdout=captured, timeout=timeout)
            except FileNotFoundError as exc:
                raise RuntimeError(f"Security scanner unavailable: {tool}") from exc
            captured.seek(0)
            raw = captured.read(2_000_001)
            if len(raw) > 2_000_000:
                raise RuntimeError(f"Security scanner output exceeded bound: {tool}")
    except ExecutionError as exc:
        raise PermissionError(str(exc)) from exc
    if outcome.timed_out:
        raise RuntimeError(f"Security scanner timed out after {timeout:.2f}s: {tool}")
    if outcome.returncode not in (0, 1):
        raise RuntimeError(f"Security scanner {tool} failed with exit {outcome.returncode}")
    findings = _parse_security_findings(tool, raw)
    max_findings = check.get("max_findings", 0)
    passed = len(findings) <= max_findings
    summary = {
        "tool": tool,
        "finding_count": len(findings),
        "max_findings": max_findings,
        "findings": findings[:20],
    }
    return passed, redact(json.dumps(summary, ensure_ascii=False))


_BUILTIN_CHECKS = {
    "file": _run_file,
    "command": _run_command,
    "http": _run_http,
    "browser": _run_browser,
    "security": _run_security,
}


def _check_handler(kind: object):
    if not isinstance(kind, str):
        return None
    if kind.startswith("plugin:"):
        from .plugins import is_registered_verifier
        return _run_plugin if is_registered_verifier(kind.removeprefix("plugin:")) else None
    return _BUILTIN_CHECKS.get(kind)


def is_registered_check(kind: object) -> bool:
    return _check_handler(kind) is not None


def _run(check: dict, root: Path, allow_exec: bool, allow_network: bool = False,
         deadline: float | None = None, sandbox: str = "host", docker_image: str = "python:3.13-slim",
         trace_dir: Path | None = None) -> tuple[bool, str]:
    handler = _check_handler(check["type"])
    if handler is None:
        raise ConfigError(f"Unsupported check type: {check['type']}")
    options = _CheckOptions(allow_exec, allow_network, deadline, sandbox, docker_image, trace_dir)
    return handler(check, root, options)


def run_checks(checks: list[dict], root: Path, allow_exec: bool = False, only: set[str] | None = None, allow_network: bool = False, deadline: float | None = None, sandbox: str = "host", docker_image: str = "python:3.13-slim", trace_dir: Path | None = None) -> list[Result]:
    out = []
    for check in checks:
        if only is not None and check["id"] not in only:
            continue
        start = time.monotonic()
        try:
            if deadline is not None and start >= deadline:
                raise PermissionError("Verification deadline exhausted; remaining checks were not executed")
            ok, details = _run(check, root, allow_exec, allow_network=allow_network,
                               deadline=deadline, sandbox=sandbox, docker_image=docker_image,
                               trace_dir=trace_dir)
            status = "pass" if ok else "fail"
            if deadline is not None and time.monotonic() >= deadline:
                status = "blocked"
                details = "Verification deadline expired before the check could be accepted"
        except (PermissionError, RuntimeError) as exc:
            status, details = "blocked", str(exc)
        except (ConfigError, OSError, ValueError, KeyError, re.error) as exc:
            status, details = "fail", f"Invalid check or I/O: {type(exc).__name__}: {str(exc)[:250]}"
        except Exception as exc:  # noqa: BLE001 -- optional check plugins have third-party exception types.
            # Optional browser dependencies may raise provider-specific exceptions.
            # Treat these as failed checks rather than crashing the whole verification run.
            details = f"Unexpected check failure: {type(exc).__name__}"
            if check.get("type") == "browser":
                details += ": " + str(exc).splitlines()[0][:180]
            status = "fail"
        out.append(Result(check["id"], status, check["type"], round((time.monotonic()-start)*1000), redact(details[:3000])))
    return out
