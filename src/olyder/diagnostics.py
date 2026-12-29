"""Read-only setup diagnostics; availability is not a live integration test."""
import platform
import shutil
from importlib.util import find_spec
from pathlib import Path

from .adapters import agent_capabilities


def doctor(workspace=None):
    executables = {name: shutil.which(name) is not None
                   for name in ('codex', 'opencode', 'claude', 'docker', 'git')}
    acp_installed = find_spec("acp") is not None
    fixes = []
    if not executables["docker"]:
        fixes.append({"id": "docker-cli", "action": "Install Docker if you need isolation, then confirm docker info runs."})
    if not executables["git"]:
        fixes.append({"id": "git", "action": "Install Git if your builder or benchmark needs it."})
    if not acp_installed:
        fixes.append({"id": "acp", "action": "For ACP, run python -m pip install 'olyder[acp]'."})
    if workspace is not None:
        from .config import load_spec

        project = Path(workspace).expanduser().resolve()
        spec = project / "olyder.json"
        if not project.is_dir():
            fixes.append({"id": "workspace", "action": "Run doctor in your project or supply an existing --workspace."})
        elif not spec.is_file():
            fixes.append({"id": "missing-spec", "action": "Run olyder init in the project, or pass --spec to plan and verify."})
        else:
            try:
                if spec.resolve().parent != project:
                    raise ValueError("Spec resolves outside the selected project")
                load_spec(spec)
            except (OSError, ValueError):
                fixes.append({"id": "invalid-spec", "action": "Run olyder plan in the project to inspect the spec error."})
    return {'schema_version':1,'python':platform.python_version(),
            'platform':platform.system(),'agents':agent_capabilities(),
            'executables':executables,'fixes':fixes,
            'docker_daemon':'not_probed','provider_billing':'not_connected',
            'protocol_support': {
                'mcp': {'transport': 'stdio', 'protocol_version': '2025-03-26',
                        'mutation': 'explicit_server_grant'},
                'http_api': {'transport': 'authenticated_loopback', 'mutation': False},
                'acp': {'implemented': True, 'protocol_version': 1,
                        'transport': 'stdio', 'mode': 'read_only',
                        'optional_sdk_installed': acp_installed,
                        'conformance': 'official_sdk_stdio_integration',
                        'full_tck': 'not_run', 'live_editor': 'not_run'},
                'mcp_2026_07_28': {'implemented': False, 'conformance': 'not_run'},
            },
            'warnings':['Host execution is not OS isolation',
                        'CLI usage is post-hoc; billing may be unknown',
                        'Windows shell-script wrappers may require an explicit native argv adapter']}
