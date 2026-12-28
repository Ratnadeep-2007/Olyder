"""Execute reproducible acceptance checks with observed evidence, not AI assertions."""
from __future__ import annotations

import ipaddress
import os
import re
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib import error, parse, request

from .config import ConfigError, safe_path
from .execution import ExecutionError, docker_argv, managed_run, workload_environment
from .privacy import redact

CHECK_EVIDENCE_SCHEMA_VERSION = 2


@dataclass
class Result:
    id: str
    status: str  # pass | fail | blocked
    type: str
    duration_ms: int
    details: str
    # Raw process exit code for command checks when observed, including cleanup.
    # The verdict comes from status independently of this evidence.
    exit_code: int | None = None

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


def _run_command(check: dict, root: Path, options: _CheckOptions) -> tuple[bool | None, str, int | None]:
    # None indicates the command check was blocked.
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
                sandbox = control.check_backend.name
                command = control.check_backend.prepare(command, root, writable=False)
            elif sandbox == "docker":
                command = docker_argv(command, root, image=docker_image, writable=False)
            elif sandbox != "host":
                raise ExecutionError("Unknown execution isolation mode")
            outcome = managed_run(command, cwd=root, stdout=captured, timeout=timeout)
            length = captured.tell()
            offset = max(0, length - 3000)
            captured.seek(offset)
            output = redact(captured.read(), truncated_start=offset > 0)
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
        if outcome.timed_out:
            return False, f"Timed out: command process tree terminated after {timeout:.2f}s", outcome.returncode
        if sandbox == "docker" and outcome.returncode in (125, 126, 127):
            # Docker uses these codes for daemon and command launch errors.
            return None, f"Docker exit {outcome.returncode}: command execution unconfirmed; tail: {output}", outcome.returncode
        success = outcome.returncode == check.get("exit_code", 0)
        if "contains" in check:
            success = success and matched
        return success, f"Exit {outcome.returncode}; output condition {'matched' if 'contains' in check and matched else 'not matched' if 'contains' in check else 'not configured'}; tail: {output}", outcome.returncode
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


_BUILTIN_CHECKS = {
    "file": _run_file,
    "command": _run_command,
    "http": _run_http,
    "browser": _run_browser,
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
         trace_dir: Path | None = None) -> tuple[bool, str] | tuple[bool | None, str, int | None]:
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
        exit_code = None
        try:
            if deadline is not None and start >= deadline:
                raise PermissionError("Verification deadline exhausted; remaining checks were not executed")
            outcome = _run(check, root, allow_exec, allow_network=allow_network,
                               deadline=deadline, sandbox=sandbox, docker_image=docker_image,
                               trace_dir=trace_dir)
            ok, details = outcome[0], outcome[1]
            if len(outcome) > 2 and type(outcome[2]) is int:
                exit_code = outcome[2]
            status = "blocked" if ok is None else ("pass" if ok else "fail")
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
        out.append(Result(check["id"], status, check["type"], round((time.monotonic()-start)*1000), redact(details[:3000]), exit_code))
    return out
