"""Olyder CLI: explicitly opt into code execution, network, and model use."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import DEFAULT, ConfigError, load_spec
from .engine import plan
from .models import ModelError
from .privacy import redact, redact_values
from .quota import Budget, QuotaExceeded


def _json(value, *args, **kwargs):
    return json.dumps(redact_values(value), *args, **kwargs)


def _print_event(event):
    fields = ("schema_version", "type", "run_id", "timestamp", "pid", "returncode", "event_type", "status")
    print(_json({key: event[key] for key in fields if key in event}), file=sys.stderr, flush=True)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="olyder", description="Independent verification and bounded AI repair loops",
                                epilog="Example: olyder demo")
    p.add_argument("--version", action="version", version=f"Olyder {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    diagnostics = sub.add_parser("doctor", help="Read-only setup and capability diagnostics")
    diagnostics.add_argument("--workspace", default=".", help="Project directory to diagnose")
    demo = sub.add_parser("demo", help="Run a built-in offline verification example")
    demo.add_argument("--fail", action="store_true", help="Show an intentionally failing example")
    demo.add_argument("--output", type=Path, help="Write reports to this directory")
    bench=sub.add_parser('bench', epilog="Example: olyder bench --repetitions 1",help='Run offline paired executable fixtures; never calls paid agents')
    bench.add_argument('--output',default='.olyder/benchmark.json')
    bench.add_argument('--repetitions',type=int,default=3)
    bench.add_argument('--repository',default='.',help='Olyder Git clone containing the pinned v0.4 commit')
    reconcile=sub.add_parser('reconcile', epilog="Example: olyder reconcile RUN_ID REQUEST_ID --amount-usd 1.00 --reference RECEIPT",help='Record an explicit user-provided billing receipt')
    reconcile.add_argument('run_id');reconcile.add_argument('request_id')
    reconcile.add_argument('--workspace',default='.')
    reconcile.add_argument('--amount-usd',required=True)
    reconcile.add_argument('--reference',required=True)
    prune=sub.add_parser('prune', epilog="Example: olyder prune --older-than-days 30",help='List expired completed run artifacts; deletion needs --apply')
    prune.add_argument('--workspace',default='.')
    prune.add_argument('--older-than-days',type=int,default=30)
    prune.add_argument('--apply',action='store_true')
    for command in ('status','resume','cancel','report'):
        c=sub.add_parser(command, epilog=f"Example: olyder {command} RUN_ID")
        c.add_argument('run_id')
        c.add_argument('--workspace',default='.')
        if command=='resume':
            c.add_argument('--allow-exec',action='store_true')
            c.add_argument('--recover',action='store_true',help='Reverify a checkpointed completed proposal; never replay a builder')
    api=sub.add_parser('serve', epilog="Example: olyder serve --workspace . --port 8765",help='Optional authenticated loopback read API')
    api.add_argument('--workspace',default='.')
    api.add_argument('--port',type=int,default=8765)
    init = sub.add_parser("init", epilog="Example: olyder init .", help="Generate a starter acceptance specification")
    init.add_argument("directory", nargs="?", default=".")
    init.add_argument("--force", action="store_true")
    profile_plan = sub.add_parser("profile-plan", epilog="Example: olyder profile-plan --changed-path app.py", help="Preview requirement profiles and intermediate check selection without execution")
    profile_plan.add_argument("--spec", default="olyder.json")
    profile_plan.add_argument("--changed-path", action="append", default=[], help="Explicit normalized repository-relative changed path; repeatable")
    profile_plan.add_argument("--failed-check", action="append", default=[], help="Previously failed check ID; repeatable")
    approve = sub.add_parser("approve", help="Record an already approved acceptance specification",
                             epilog='Example: olyder approve --by "QA Operator"')
    approve.add_argument("--by", required=True, help="Local operator label")
    approve.add_argument("--spec", default="olyder.json")
    for name in ("plan", "idea", "verify", "run"):
        s = sub.add_parser(name, epilog=f"Example: olyder {name} --spec olyder.json")
        s.add_argument("--spec", default="olyder.json")
        s.add_argument("--output", default=".olyder",
                       help="Report directory relative to the current directory (default: .olyder)")
        if name in ("plan", "idea", "verify", "run"):
            s.add_argument("--ai", action="store_true", help="Explicit opt-in: send limited evidence to configured model endpoint")
        if name in ("idea", "verify", "run"):
            s.add_argument("--allow-network", action="store_true", help="Allow approved research URLs")
        if name in ("verify", "run"):
            s.add_argument("--allow-exec", action="store_true", help="Allow user-configured check commands / HTTP / browser execution")
            s.add_argument("--sandbox", choices=["host", "docker"], default="host",
                           help="Docker isolates builder/check commands; host is NOT a sandbox")
            s.add_argument("--docker-image", default="python:3.13-slim",
                           help="Reviewed image with needed tools, used only with --sandbox docker")
            s.add_argument("--events", action="store_true",
                           help="Write metadata-only lifecycle JSON lines to stderr")
            s.add_argument("--trace-browser", action="store_true",
                           help="Opt-in: save browser failure traces (can contain sensitive data)")
        if name == "run":
            s.add_argument('--plugin',action='append',default=[],help='Explicit executable agent manifest')
            s.add_argument('--grant-plugin',action='append',default=[],help='Authorize a named manifest; backend permissions still apply')
            s.add_argument("--mode", choices=["economy", "balanced", "thorough"], default=None, help="Retry policy; every mode runs all acceptance checks")
            s.add_argument("--execute-builder", action="store_true", help="Allow configured agent CLI to edit the workspace")
            s.add_argument("--max-iterations", type=int, default=None)
            s.add_argument("--agent", default=None,
                           help="Agent CLI with structured usage telemetry")
            s.add_argument("--unsafe-host", action="store_true",
                           help="Explicitly permit a builder to run on the host without OS isolation")
            s.add_argument("--docker-network", choices=["none", "bridge"], default="none",
                           help="Container egress: bridge is unrestricted (requires --allow-network)")
    skill = sub.add_parser("install-skill", epilog="Example: olyder install-skill --target codex", help="Install Olyder skill locally or globally")
    skill.add_argument("--target", choices=["claude", "codex", "opencode", "antigravity", "gemini", "both", "all"], default="both")
    skill.add_argument("--project", default=".")
    skill.add_argument("--global", "-g", dest="global_scope", action="store_true", help="Make the skill available in all projects")
    skill.add_argument("--force", action="store_true", help="Overwrite a customized existing skill")
    setup = sub.add_parser("setup", epilog="Example: olyder setup codex", help="Set up Olyder skills for one or every coding editor")
    setup.add_argument("editor", nargs="?", choices=["antigravity", "gemini", "opencode", "codex", "claude", "all"], default="all")
    setup.add_argument("--project", default=".")
    setup.add_argument("--global", "-g", dest="global_scope", action="store_true", help="Install once for all your projects")
    setup.add_argument("--force", action="store_true", help="Overwrite a customized existing skill")
    acp = sub.add_parser("acp", epilog="Example: olyder acp --workspace .", help="Run optional read-only ACP v1 editor bridge over stdio")
    acp.add_argument("--workspace", default=".")
    mcp = sub.add_parser("mcp", epilog="Example: olyder mcp --workspace .", help="Run read-only-by-default MCP JSON-RPC server over stdio")
    mcp.add_argument("--workspace", default=".")
    mcp.add_argument("--task-agent")
    mcp.add_argument("--task-session")
    mcp.add_argument("--task-auto-verify", action="store_true",
                     help="Allow a bound session to trigger reviewed verification")
    mcp.add_argument('--allow-exec',action='store_true')
    mcp.add_argument('--execute-builder',action='store_true',help='Expose olyder_run only with explicit server-side execution grant')
    mcp.add_argument('--unsafe-host',action='store_true')
    mcp.add_argument('--sandbox',choices=['host','docker'],default='host')
    mcp.add_argument('--docker-image',default='python:3.13-slim')
    agents = sub.add_parser("agent", epilog="Example: olyder agent list", help="Manage workspace agent sessions and task delivery")
    agent_ops = agents.add_subparsers(dest="agent_operation", required=True)
    agent_examples = {
        "list": "", "register": "BUILDER --session SESSION",
        "role": "BUILDER --role builder", "disconnect": "BUILDER",
        "route": "--role builder", "inbox": "BUILDER --session SESSION",
        "ack": "BUILDER MESSAGE_ID --session SESSION",
        "discover-herdr": "--herdr-workspace WORKSPACE_ID",
        "enroll-herdr": "BUILDER --herdr-workspace WORKSPACE_ID --pane PANE_ID",
        "push-herdr": "BUILDER",
    }
    for name in ("list", "register", "role", "disconnect", "route", "inbox", "ack",
                 "discover-herdr", "enroll-herdr", "push-herdr"):
        operation = agent_ops.add_parser(name, epilog=f"Example: olyder agent {name} {agent_examples[name]}".rstrip())
        operation.add_argument("--workspace", default=".")
        if name not in ("list", "route", "discover-herdr"):
            operation.add_argument("agent_id")
        if name in ("register", "inbox", "ack"):
            operation.add_argument("--session", required=True)
        if name in ("register", "role", "enroll-herdr", "route"):
            operation.add_argument("--role", default="builder")
        if name in ("register", "enroll-herdr", "route"):
            operation.add_argument("--capability", action="append", default=[])
        if name == "register":
            operation.add_argument("--provider", default="external")
        if name == "ack":
            operation.add_argument("message_id")
        if name in ("discover-herdr", "enroll-herdr"):
            operation.add_argument("--herdr-workspace", required=True)
        if name == "enroll-herdr":
            operation.add_argument("--pane", required=True)
        if name.endswith("-herdr"):
            operation.add_argument("--herdr-bin", default="herdr")
    task = sub.add_parser("task", epilog="Example: olyder task status RUN_ID", help="Coordinate a detached task with an existing coding agent")
    operations = task.add_subparsers(dest="task_operation", required=True)
    opened = operations.add_parser("open", epilog="Example: olyder task open --agent-id BUILDER", help="Freeze acceptance inputs and assign a proposal")
    opened.add_argument("--spec", default="olyder.json")
    assignment = opened.add_mutually_exclusive_group(required=True)
    assignment.add_argument("--agent-id")
    assignment.add_argument("--route", action="store_true", help="Assign an available registered builder")
    opened.add_argument("--capability", action="append", default=[])
    opened.add_argument("--sandbox", choices=["host", "docker"], default="host")
    opened.add_argument("--docker-image", default="python:3.13-slim")
    task_examples = {
        "status": "RUN_ID", "submit": "RUN_ID --revision REVISION --agent-id BUILDER",
        "verify": "RUN_ID", "complete": "RUN_ID --revision REVISION",
        "gate": "RUN_ID --revision REVISION",
    }
    for name, help_text in (
        ("status", "Read task state and the current proposal revision"),
        ("submit", "Record a proposal revision for verification"),
        ("verify", "Verify the submitted revision as the controller"),
        ("complete", "Approve the verified revision as the controller"),
        ("gate", "Check a current approval without changing task state"),
    ):
        operation = operations.add_parser(name, help=help_text, epilog=f"Example: olyder task {name} {task_examples[name]}")
        operation.add_argument("run_id")
        operation.add_argument("--workspace", default=".")
        if name in ("submit", "complete", "gate"):
            operation.add_argument("--revision", required=True)
        if name == "submit":
            operation.add_argument("--agent-id", required=True)
            operation.add_argument("--session")
        if name == "verify":
            operation.add_argument("--allow-exec", action="store_true")
            operation.add_argument("--allow-network", action="store_true")
    sub.choices["doctor"].epilog = "Example: olyder doctor"
    demo.epilog = "Example: olyder demo --fail"
    for command in (opened, operations.choices["verify"], operations.choices["complete"]):
        command.add_argument("--notify-herdr", action="store_true", help="Push a pending message through Herdr")
        command.add_argument("--herdr-bin", default="herdr")
    return p


def _agent_operation(args):
    from . import communication as comm
    from .herdr_transport import HerdrTransport

    workspace, operation = args.workspace, args.agent_operation
    if operation == "list":
        return comm.list_agents(workspace)
    if operation == "route":
        return comm.route(workspace, args.capability, role=args.role)
    if operation == "register":
        return comm.register(workspace, args.agent_id, args.session, role=args.role,
                             capabilities=args.capability, provider=args.provider)
    if operation == "role":
        return comm.change_role(workspace, args.agent_id, args.role)
    if operation == "disconnect":
        return comm.disconnect(workspace, args.agent_id)
    if operation == "inbox":
        return {"messages": comm.inbox(workspace, args.agent_id, args.session)}
    if operation == "ack":
        return comm.acknowledge(workspace, args.agent_id, args.session, args.message_id)

    transport = HerdrTransport(args.herdr_bin)
    if operation == "discover-herdr":
        return transport.discover(args.herdr_workspace)
    if operation == "enroll-herdr":
        return transport.enroll(workspace, args.agent_id, workspace_id=args.herdr_workspace,
                                pane=args.pane, role=args.role, capabilities=args.capability)
    return transport.push(workspace, args.agent_id)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "agent":
            result = _agent_operation(args)
            print(_json(result, indent=2))
            return 1 if isinstance(result, dict) and result.get("status") == "uncertain" else 0
        if args.command == "task":
            import os

            from . import coordination
            from .sdk import Permissions

            operation = args.task_operation
            key = os.getenv("OLYDER_TASK_CONTROLLER_KEY")
            if operation == "open":
                result = coordination.open_task(
                    args.spec, agent_id=args.agent_id, controller_key=key, required_capabilities=args.capability,
                    backend=args.sandbox, docker_image=args.docker_image,
                )
            elif operation == "status":
                result = coordination.task_status(args.workspace, args.run_id)
            elif operation == "submit":
                result = coordination.submit_task(args.workspace, args.run_id, args.revision,
                                                  agent_id=args.agent_id, agent_session=args.session)
            elif operation == "verify":
                result = coordination.verify_task(
                    args.workspace, args.run_id, controller_key=key,
                    permissions=Permissions(allow_exec=args.allow_exec, allow_network=args.allow_network),
                )
            elif operation == "gate":
                try:
                    approval = coordination.task_gate(args.workspace, args.run_id, args.revision)
                except (OSError, RuntimeError, ValueError) as exc:
                    print(_json({"gate": "closed", "reason": str(exc)}, indent=2))
                    return 1
                print(_json({"gate": "open", "approval": approval}, indent=2))
                return 0
            else:
                result = coordination.complete_task(args.workspace, args.run_id, args.revision,
                                                    controller_key=key)
            if getattr(args, "notify_herdr", False):
                from .communication import CommunicationError
                from .herdr_transport import HerdrTransport

                workspace = Path(args.spec).resolve().parent if operation == "open" else args.workspace
                try:
                    result["delivery"] = HerdrTransport(args.herdr_bin).push(workspace, result["agent_id"])
                except (CommunicationError, OSError) as exc:
                    result["delivery"] = {"status": "deferred", "reason": str(exc)}
            print(_json(result, indent=2))
            return 1 if operation == "verify" and result["phase"] != "verified" else 0
        if args.command == "demo":
            from .demo import run_demo
            output = args.output or Path(".olyder", "demo", "fail" if args.fail else "pass")
            result = run_demo(fail=args.fail, output=output)
            print(_json({key: result[key] for key in ("status", "budget", "paths")}, indent=2))
            return 0 if result["status"] == "passed" else 1
        if args.command=='prune':
            from .state import RunStore
            result=RunStore(Path(args.workspace).resolve()/'.olyder'/'runs').prune(
                older_than_days=args.older_than_days,apply=args.apply)
            print(_json(result,indent=2));return 0
        if args.command=='reconcile':
            from .state import RunStore
            state=RunStore(Path(args.workspace).resolve()/'.olyder'/'runs').reconcile(
                args.run_id,args.request_id,args.amount_usd,args.reference)
            print(_json(state['accounting'],indent=2));return 0
        if args.command=='bench':
            from .benchmark import benchmark
            result=benchmark(args.output,repetitions=args.repetitions,repository=args.repository)
            print(_json(result['summary'],indent=2));return 0
        if args.command=='doctor':
            from .diagnostics import doctor
            print(_json(doctor(args.workspace),indent=2));return 0
        if args.command=='serve':
            import os

            from .api import serve
            serve(args.workspace,token=os.getenv('OLYDER_LOCAL_API_TOKEN',''),port=args.port)
            return 0
        if args.command in ('status','cancel','resume','report'):
            from .sdk import Permissions, resume
            from .state import RunStore
            store=RunStore(Path(args.workspace).resolve()/'.olyder'/'runs')
            if args.command=='cancel':
                result=store.cancel(args.run_id)
            elif args.command=='resume':
                result=resume(args.run_id,args.workspace,permissions=Permissions(allow_exec=args.allow_exec),recover=args.recover)
            else:
                state=store.read(args.run_id)
                result=state.get('result',state) if args.command=='report' else state
            print(_json(result,indent=2))
            return 1 if args.command=='resume' and result['status']!='passed' else 0
        if args.command == "acp":
            try:
                from .acp_bridge import serve as serve_acp
            except ImportError as exc:
                raise ConfigError("ACP bridge requires: pip install 'olyder[acp]'") from exc
            return serve_acp(Path(args.workspace).resolve())
        if args.command == "mcp":
            import os

            from .communication import bound_agent
            from .mcp import serve
            from .sdk import Permissions
            if args.execute_builder and (not args.allow_exec or args.sandbox=='host' and not args.unsafe_host):
                raise ConfigError('MCP builder grant needs --allow-exec and --sandbox docker or --unsafe-host')
            workspace = Path(args.workspace).resolve()
            if bool(args.task_agent) != bool(args.task_session):
                raise ConfigError("Task MCP requires both --task-agent and --task-session")
            if args.task_agent and args.execute_builder:
                raise ConfigError("A bound task server cannot grant managed builder execution")
            binding = (args.task_agent, args.task_session) if args.task_agent else None
            if binding:
                bound_agent(workspace, *binding)
            key = None
            if args.task_auto_verify:
                key = os.getenv("OLYDER_TASK_CONTROLLER_KEY")
                if binding is None or key is None or not 32 <= len(key) <= 256:
                    raise ConfigError("Automatic verification needs a bound session and a controller key")
            return serve(workspace, run_permissions=Permissions(
                allow_exec=args.allow_exec, execute_builder=args.execute_builder, unsafe_host=args.unsafe_host),
                sandbox=args.sandbox, docker_image=args.docker_image, task_agent=binding,
                task_controller_key=key, task_permissions=Permissions(allow_exec=args.allow_exec))
        if args.command in ("install-skill", "setup"):
            from .skill_install import install_skill
            target = args.editor if args.command == "setup" else args.target
            installs = install_skill(target, args.project, global_scope=args.global_scope,
                                     force=args.force, repeatable=args.command == "setup")
            for status, file in installs:
                print(f"{status}: {file}")
            if args.command == "setup":
                scope = "every project (global)" if args.global_scope else "this project"
                print(f"Ready for {target} in {scope}. Restart or reload your editor's skills.")
                print("No AI model was called; no project code or acceptance checks were executed.")
            return 0
        if args.command == "approve":
            from .approval import record_approval

            print(_json(record_approval(args.spec, args.by), indent=2))
            return 0
        if args.command == "init":
            file = Path(args.directory).expanduser().resolve() / "olyder.json"
            if file.exists() and not args.force:
                print(f"Refusing to overwrite {file}; use --force", file=sys.stderr)
                return 2
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(_json(DEFAULT, indent=2) + "\n", encoding="utf-8")
            print(f"Created {file}. Review all configured commands before running with --allow-exec.")
            return 0
        if args.command=='run':
            from .plugins import load_agent_manifest
            for manifest in args.plugin:
                load_agent_manifest(manifest,grants=set(args.grant_plugin))
        try:
            spec = load_spec(args.spec)
        except FileNotFoundError as exc:
            message = f"Specification {args.spec!r} was not found. Supply an existing file with --spec PATH."
            if args.spec == "olyder.json":
                message += " Run 'olyder init' to create a starter spec here."
            raise ConfigError(message) from exc
        if args.command == "profile-plan":
            from .profiles import plan_profiles
            print(_json(plan_profiles(spec, changed_paths=args.changed_path,
                                      failed_check_ids=args.failed_check), indent=2))
            return 0
        budget = Budget(int(spec.raw.get("limits", {}).get("max_tokens", 30000)))
        if args.command == "plan":
            if args.ai:
                from .analysis import run_analysis
                result=run_analysis('plan',spec.path,use_ai=True)
            else:
                result = plan(spec, budget, use_ai=False)
            print(_json(result, indent=2, ensure_ascii=False))
            return 1 if result.get('status') in ('blocked','budget_exhausted','cancelled') else 0
        if args.command == "idea":
            from .analysis import run_analysis
            result = run_analysis('idea',spec.path,allow_network=args.allow_network,use_ai=args.ai)
            out = Path(args.output)
            out.mkdir(parents=True, exist_ok=True)
            (out / "idea-research.json").write_text(_json(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(_json(result, indent=2, ensure_ascii=False))
            return 1 if result.get('status') in ('blocked','budget_exhausted','cancelled') else 0
        if args.command == "verify":
            from .sdk import Permissions, run
            result = run(spec.path, permissions=Permissions(allow_exec=args.allow_exec,
                allow_network=args.allow_network), use_ai=args.ai,backend=args.sandbox,
                docker_image=args.docker_image,output=Path(args.output),sink=_print_event if args.events else None,
                trace_dir=Path(args.output)/'browser-traces' if args.trace_browser else None)
        else:
            if args.max_iterations is not None and not 1 <= args.max_iterations <= 20:
                raise ConfigError("--max-iterations must be from 1 to 20")
            if args.execute_builder and not args.allow_exec:
                raise ConfigError("--execute-builder also requires --allow-exec")
            if args.execute_builder and args.sandbox == "host" and not args.unsafe_host:
                raise ConfigError("Builder requires --sandbox docker or explicit --unsafe-host")
            if args.docker_network == "bridge" and not args.allow_network:
                raise ConfigError("Docker bridge networking requires --allow-network")
            from .sdk import Permissions, run
            result = run(spec.path, mode=args.mode,
                permissions=Permissions(allow_exec=args.allow_exec,
                    execute_builder=args.execute_builder, allow_network=args.allow_network,
                    unsafe_host=args.unsafe_host), use_ai=args.ai, output=Path(args.output),
                max_iterations=args.max_iterations, backend=args.sandbox,
                docker_image=args.docker_image, docker_network=args.docker_network,
                agent=args.agent,sink=_print_event if args.events else None,
                trace_dir=Path(args.output)/'browser-traces' if args.trace_browser else None)
        print(_json({"status": result["status"], "attempts": result["attempts"], "budget": result["budget"],
            "run_id":result.get('run_id'),'functional_verdict':result.get('functional_verdict'),
            'budget_verdict':result.get('budget_verdict'),'stop_reason':result.get('stop_reason'),
            'artifact_status':result.get('artifact_status'),"agent_usage": result.get("agent_usage"), "paths": result["paths"]}, indent=2))
        return 0 if result["status"] == "passed" else 1
    except (ConfigError, FileNotFoundError, ModelError, QuotaExceeded, ValueError, OSError, RuntimeError) as exc:
        print(f"Olyder error: {redact(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
