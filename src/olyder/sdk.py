"""Version-1 local Python SDK and vendor-neutral protected orchestration.

No paid calls occur unless use_ai or an executable builder is explicitly enabled.
The legacy engine functions remain import-compatible; new integrations use this
module to get detached verification, permission checks and durable run metadata.
"""
from __future__ import annotations

import copy
import hashlib
import json
import platform
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .accounting import RuntimeAccounting
from .adapters import ExecutableAgent, bind_model, get_agent
from .backends import get_backend
from .checks import CHECK_EVIDENCE_SCHEMA_VERSION
from .config import Spec, load_spec
from .control import Cancelled, ResourceLimit, RunControl, activate, current
from .engine import _independent_review, plan, verify_once
from .execution import ExecutionError, managed_run
from .profiles import select_profile_checks
from .models import ModelError
from .policy import RunPolicy, progress
from .privacy import redact, redact_values
from .quota import Budget, QuotaExceeded
from .report import ReportDeadlineExceeded, save_report
from .research import collect
from .state import RunStore
from .workspace import ProtectedWorkspace, WorkspaceViolation, directories, file_modes, tree


MAX_REPAIR_FEEDBACK_CHARS = 8000


@dataclass(frozen=True)
class Permissions:
    allow_exec: bool = False
    execute_builder: bool = False
    allow_network: bool = False
    unsafe_host: bool = False

    def __post_init__(self):
        if any(type(v) is not bool for v in asdict(self).values()):
            raise ValueError('Permissions require explicit booleans')


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _checker_digest():
    digest=hashlib.sha256()
    for name in ('sdk.py','checks.py','contracts.py','engine.py','workspace.py','execution.py','coordination.py','policy.py','config.py','impact.py','profiles.py'):
        digest.update(name.encode());digest.update(Path(__file__).with_name(name).read_bytes())
    return digest.hexdigest()


def _verification_input(saved):
    """Describe exactly the files and metadata the harness must start with."""
    proposal = saved.validate()
    trusted = {name: sha for name, sha in saved.baseline.items() if saved.is_protected(name)}
    files = {**trusted, **proposal}
    modes = {**{name: saved.baseline_modes[name] for name in trusted}, **file_modes(saved.builder, proposal)}
    dirs = directories(saved.builder) | {name for name in saved.baseline_dirs if saved.is_protected(name)}
    dirs.update(parent.as_posix() for name in files.keys() | dirs
                for parent in Path(name).parents if parent != Path("."))
    return files, modes, dirs


def _revision(inputs):
    files, modes, dirs = inputs
    return hashlib.sha256(json.dumps([files, modes, sorted(dirs)], sort_keys=True).encode()).hexdigest()


def _require_revision(expected, current):
    if expected != current:
        raise WorkspaceViolation('Proposal changed since verification; exact verified revision required')


def _repair_feedback(spec: Spec, verification: dict) -> str:
    """Keep the legacy JSON string parseable by omitting whole records."""
    failures = [check for check in verification["checks"] if check["status"] == "fail"]
    declared_checks = {check["id"]: check for check in spec.checks}
    requirement_ids: dict[str, list[str]] = {}
    for identifier, requirement in verification["requirement_coverage"].items():
        for check_id in requirement["check_ids"]:
            requirement_ids.setdefault(check_id, []).append(identifier)

    payload = {
        "repair": [],
        "rule": "Do not weaken requirements or tests",
        "total_failures": len(failures),
        "omitted_failures": len(failures),
    }
    encoded = json.dumps(payload)
    for result in failures:
        check_id = result["id"]
        declared = declared_checks[check_id]
        payload["repair"].append(redact_values({
            "check_id": check_id,
            "status": result["status"],
            "type": result["type"],
            "evidence": result["details"][:1200],
            "affected_paths": declared.get("paths", []),
            "depends_on": declared.get("depends_on", []),
            "requirement_ids": requirement_ids.get(check_id, []),
        }))
        payload["omitted_failures"] -= 1
        candidate = json.dumps(payload)
        if len(candidate) > MAX_REPAIR_FEEDBACK_CHARS:
            break
        encoded = candidate
    return encoded


def _execute(adapter, backend, workspace, prompt, timeout):
    # Expand argv template placeholders outside the serialized prompt only.
    command = [
        prompt.join(part.replace("{workspace}", str(workspace)) for part in arg.split(prompt))
        for arg in adapter.command(prompt)
    ]
    if getattr(adapter.capabilities(),'requires_git',False) and not (workspace/'.git').exists():
        with tempfile.TemporaryFile(mode='w+t') as out:
            outcome = managed_run(['git','init','--quiet'], cwd=workspace, stdout=out, timeout=min(5,timeout))
            if outcome.returncode != 0:
                raise ExecutionError('Selected agent requires a Git workspace')
    preparation=getattr(backend,'prepare_detached',None)
    if preparation:
        preparation(workspace,writable=True)
    command = backend.prepare(command, workspace, writable=True)
    with (
        tempfile.TemporaryDirectory(prefix='olyder-private-log-') as logs,
        open(Path(logs)/'agent.log','w+',encoding='utf-8',errors='replace') as out,
        open(Path(logs)/'agent.log',encoding='utf-8',errors='replace') as reader,
    ):
        control=current.get()
        previous_poll=control.poll_output if control else None
        pending=''
        def poll():
            nonlocal pending
            pending+=reader.read(131072)
            while '\n' in pending:
                line,pending=pending.split('\n',1)
                try:
                    event=json.loads(line)
                    kind=event.get('type') if isinstance(event,dict) else None
                    if kind in ('turn.started','turn.completed','turn.failed','step_start','step_finish','result','error','text'):
                        control.emit('agent_event',event_type=kind)
                except (ValueError,TypeError):
                    continue
            if len(pending)>1_000_000:
                pending=''
        if control:
            control.poll_output=poll
        try:
            outcome = managed_run(command,cwd=workspace,stdout=out,timeout=timeout)
            usage = adapter.parse(out)
        finally:
            if control:
                control.poll_output=previous_poll
    usage.setdefault('origin', 'agent_jsonl')
    usage['elapsed_seconds'] = outcome.elapsed_seconds
    if outcome.timed_out:
        return usage, 'builder_timeout'
    if outcome.returncode != 0 or usage.get('status') == 'failed':
        return usage, 'builder_failed'
    return usage, None


def _prepare_harness(workspace, backend):
    root = workspace.harness()
    preparation = getattr(backend, "prepare_detached", None)
    if preparation:
        preparation(root, writable=False)
    files = tree(root)
    return root, (files, file_modes(root, files), directories(root))


def _validate_harness(workspace, root, inputs, spec):
    if _digest(spec.path) != spec.digest:
        raise WorkspaceViolation("Original contract changed during verification")
    workspace.validate()
    files, modes, dirs = inputs
    actual = tree(root)
    if ({name: value for name, value in files.items() if workspace.is_protected(name)}
            != {name: value for name, value in actual.items() if workspace.is_protected(name)}):
        raise WorkspaceViolation("Trusted acceptance assets changed during verification")
    if any(actual.get(name) != value for name, value in files.items()):
        raise WorkspaceViolation("Verifier modified implementation inputs; proposal was not verified unchanged")
    if file_modes(root, files) != modes:
        raise WorkspaceViolation("Verifier modified input file permissions")
    if not dirs <= directories(root):
        raise WorkspaceViolation("Verifier removed input directories")


def run(spec_path='olyder.json', *, permissions=None, backend='host', agent=None,
        mode=None, output=None, use_ai=False, docker_image='python:3.13-slim',
        docker_network='none', sink=None, model_provider=None, max_iterations=None,
        apply=True, trace_dir=None, exporters=()) -> dict:
    """Execute a bounded run; return structured uncertainty and artifact paths.

    Custom Python adapters/providers are trusted caller registrations. No plugin
    is discovered from the workspace implicitly. Docker is optional; unsafe host
    execution requires its own explicit grant, including when called from Python.
    """
    spec=load_spec(spec_path)
    permissions=permissions or Permissions()
    if not isinstance(permissions,Permissions) or type(use_ai) is not bool or type(apply) is not bool:
        raise ValueError('SDK permissions and consent flags require explicit typed values')
    if sink is not None and not callable(sink):
        raise ValueError('Event sink must be callable')
    limits=spec.raw.get('limits',{})
    iterations=max_iterations if max_iterations is not None else limits.get('max_iterations',3)
    if type(iterations) is not int or not 1 <= iterations <= 20:
        raise ValueError('max_iterations must be between 1 and 20')
    selected_mode=mode or spec.raw.get('policy',{}).get('mode','balanced')
    policy=RunPolicy(selected_mode)
    (spec.root/'.olyder').mkdir(mode=0o700,exist_ok=True)
    store=RunStore(spec.root/'.olyder'/'runs')
    state=store.create({'spec_sha256':spec.digest,'spec_path':str(spec.path),
                        'checker_sha256':_checker_digest(),
                        'phase':'initializing','cancel_requested':False})
    run_id=state['run_id']; run_dir=store.path(run_id)
    account=RuntimeAccounting(run_id,spec.raw.get('budget'))
    started=time.monotonic()
    deadline=started+limits.get('max_seconds',600)
    events=[]
    def emit(event):
        event = {**event, 'run_id': run_id}
        if len(events)<1000:
            events.append(event)
        if sink:
            sink(event)
    control=RunControl(deadline, cancelled=lambda: store.read(run_id).get('cancel_requested',False),
                       sink=emit, model_provider=model_provider)
    control.emit('run_started')
    result={'schema_version':2,'goal':spec.goal,'spec_sha256':spec.digest,'run_id':run_id,'status':'blocked',
            'checker_sha256':state['checker_sha256'],
            'check_evidence_schema_version': CHECK_EVIDENCE_SCHEMA_VERSION,
            'checks':[],'history':[],'stop_reason':'initialization_failed',
            'sources':[],'independent_critic_status':'not_requested', 'budget':{}}
    workspace=None
    application_status='not_attempted'
    def checkpoint(phase, **data):
        nonlocal state
        latest=store.read(run_id)
        state=store.update(run_id,latest['revision'],{'phase':phase,
            'accounting':account.snapshot(),'events':events,**data})
    try:
        with activate(control):
            if permissions.execute_builder and not permissions.allow_exec:
                raise PermissionError('Builder execution requires allow_exec')
            if docker_network != 'none' and not permissions.allow_network:
                raise PermissionError('Docker networking requires explicit network grant')
            if backend == 'host':
                execution=get_backend(backend,unsafe_authorized=permissions.unsafe_host)
            elif backend == 'docker':
                execution=get_backend(backend,image=docker_image,network=docker_network,
                    env_names=tuple(spec.raw.get('builder',{}).get('env',[])))
            else:
                execution=get_backend(backend)
            control.check_backend = get_backend('docker',image=docker_image) if backend == 'docker' else execution
            if permissions.execute_builder and not execution.capabilities().isolated and not permissions.unsafe_host:
                raise PermissionError('Unisolated builder requires explicit unsafe_host grant')
            if use_ai and permissions.execute_builder and account.ledger and money_zero(spec.raw.get('budget',{}).get('verifier_reserve_usd','0')):
                raise QuotaExceeded('Requested independent AI review needs a positive verifier reserve')
            control.check()
            workspace=ProtectedWorkspace(spec,run_dir/'workspace')
            contract=run_dir/'contract.json'
            contract.write_bytes(spec.path.read_bytes())
            if _digest(contract) != spec.digest:
                raise WorkspaceViolation('Contract changed during snapshot capture')
            manifest=workspace.evidence()
            checkpoint('ready',manifest_sha256=manifest['manifest_sha256'],contract_sha256=spec.digest,
                       execution_backend=backend,docker_image=docker_image,ai_review_required=use_ai)
            control.check()
            research_started=time.monotonic()
            sources=collect(spec.raw.get('sources',[]),network_allowed=permissions.allow_network)
            research_seconds=time.monotonic()-research_started
            control.check()
            builder=spec.raw.get('builder',{})
            name=agent or builder.get('provider')
            adapter=get_agent(name) if name else ExecutableAgent('generic',builder.get('argv') or ['false'])
            adapter=bind_model(adapter,builder.get('model'))
            feedback='Implement the original goal. Do not create or modify acceptance assets.'
            previous={}; stagnant=0; previous_tree={}; selections=[]; test_ms=0; executed_count=0
            token_budget=Budget(limits.get('max_tokens',30000))
            for number in range(1,iterations+1):
                control.check()
                if _digest(spec.path) != spec.digest:
                    raise WorkspaceViolation('Original contract changed')
                builder_stop=None
                reserve_only=permissions.execute_builder and not policy.admit_builder(deadline-time.monotonic())
                if permissions.execute_builder and not reserve_only:
                    ticket=account.admit('builder')
                    checkpoint('builder_started',attempt=number)
                    prompt = json.dumps({
                        "schema_version": 1,
                        "run_id": run_id,
                        "attempt": number,
                        "spec_sha256": spec.digest,
                        "goal": spec.goal,
                        "tasks": plan(spec)["tasks"],
                        "feedback_untrusted": feedback,
                        "rules": "Implementation files only. Verifier assets are detached.",
                    }, ensure_ascii=False)
                    usage=None
                    try:
                        usage,builder_stop=_execute(adapter,execution,workspace.builder,prompt,
                            max(.01,min(180,deadline-time.monotonic()-policy.final_seconds)))
                    finally:
                        account.settle(ticket,usage)
                        checkpoint('builder_completed',proposal_digest=tree(workspace.builder))
                    cap=limits.get('max_agent_tokens')
                    if cap is not None and (not usage or not usage.get('usage_complete') or
                        sum(o.get('observed_tokens') or 0 for o in account.observations if o['role']=='builder')>cap):
                        builder_stop='agent_token_soft_cap'
                # Capture the exact revision about to be verified; apply and
                # resume may only ever act on this revision, never a later edit.
                verified_input=_verification_input(workspace)
                verified_revision=_revision(verified_input)
                verified_proposal=workspace.validate()
                verified_apply=(verified_proposal,file_modes(workspace.builder,verified_proposal),
                                directories(workspace.builder))
                captured_tree=tree(workspace.builder)
                root, inputs = _prepare_harness(workspace, control.check_backend)
                verification_spec=Spec(contract,root,copy.deepcopy(spec.raw),spec.digest)
                # Preserve relative checks; absolute interpreter argv[0] is allowed.
                for check in verification_spec.checks:
                    if check['type']=='command':
                        for arg in check['argv'][1:]:
                            if Path(arg).is_absolute():
                                raise WorkspaceViolation('Protected checks require relative asset arguments')
                checkpoint('verifying',attempt=number,proposal_digest=captured_tree,
                           proposal_revision=verified_revision)
                critic_ticket=None
                request_critic=False
                observations_start=len(control.model_observations)
                try:
                    proposed_tree=captured_tree
                    changed={n for n in proposed_tree.keys()|previous_tree.keys() if proposed_tree.get(n)!=previous_tree.get(n)}
                    selected=None; selection_reason='full_suite_default'
                    if spec.raw.get('incremental') is True and number>1 and not request_critic:
                        selected,selection_reason=select_profile_checks(spec,changed,
                            {c['id'] for c in previous.values() if c['status']!='pass'})
                    selections.append({'attempt':number,'selected':sorted(selected) if selected is not None else [c['id'] for c in spec.checks],
                                       'reason':selection_reason,'changed_files':sorted(changed)})
                    item=verify_once(verification_spec,allow_exec=permissions.allow_exec,
                        allow_network=permissions.allow_network,use_ai=request_critic,
                        budget=token_budget,deadline=deadline,source_evidence=sources,
                        only=selected,
                        sandbox=backend if backend in ('host','docker') else 'host',docker_image=docker_image,
                        trace_dir=Path(trace_dir) if trace_dir else None)
                    test_ms+=item['metrics']['total_check_duration_ms']
                    executed_count+=item['metrics']['executed_checks']
                    if (item["status"] == "needs_review" and not item["full_suite_selected"]
                            and item["checks"] and all(check["status"] == "pass" for check in item["checks"])):
                        control.check()
                        _validate_harness(workspace, root, inputs, spec)
                        # Rebuild from the same proposal so intermediate outputs cannot enter the final suite.
                        root, final_inputs = _prepare_harness(workspace, control.check_backend)
                        if final_inputs != inputs:
                            raise WorkspaceViolation("Final harness inputs differ from the intermediate attempt")
                        verification_spec = Spec(contract, root, copy.deepcopy(spec.raw), spec.digest)
                        selections[-1]['final_full_suite']=[c['id'] for c in spec.checks]
                        item=verify_once(verification_spec,allow_exec=permissions.allow_exec,
                            allow_network=permissions.allow_network,budget=token_budget,
                            deadline=deadline,source_evidence=sources,sandbox=backend if backend in ('host','docker') else 'host',
                            docker_image=docker_image)
                        test_ms+=item['metrics']['total_check_duration_ms']
                        executed_count+=item['metrics']['executed_checks']
                    if use_ai and not builder_stop:
                        if item['status']=='passed':
                            try:
                                critic_ticket=account.admit('critic')
                            except QuotaExceeded:
                                item.update(status='needs_review',independent_critic_status='budget_unavailable',
                                    verifier_note='Mandatory tests passed; requested AI review has no admissible budget')
                            else:
                                checkpoint('critic_started',attempt=number)
                                observations_start=len(control.model_observations)
                                try:
                                    note,concerns=_independent_review(verification_spec,item['checks'],token_budget,ai=True)
                                    item.update(verifier_note=note,ai_concerns=concerns,independent_critic_status='completed')
                                    if concerns:
                                        item['status']='needs_review'
                                except (ModelError,QuotaExceeded):
                                    item.update(status='needs_review',independent_critic_status='unavailable',
                                        verifier_note='Requested AI review could not complete')
                        else:
                            item['independent_critic_status']='not_run_incomplete_verification'
                finally:
                    if critic_ticket:
                        observed=control.model_observations[observations_start:]
                        account.settle(critic_ticket,observed[-1] if observed else None)
                control.check()
                _validate_harness(workspace, root, inputs, spec)
                _require_revision(verified_revision,_revision(_verification_input(workspace)))
                # An omitted check keeps its last observation until it runs again.
                observed_before = [previous[c["id"]] for c in item["checks"] if c["id"] in previous]
                delta = progress(observed_before, item["checks"])
                delta.update(changed_files=sorted(changed),failure_signature=hashlib.sha256(
                    json.dumps([(c['id'],c['status'],redact(c['details'])) for c in item['checks'] if c['status']!='pass'],sort_keys=True).encode()).hexdigest())
                history=result['history']+[{'number':number,'status':item['status'],
                    'checks':item['checks'],'progress_delta':delta,'code_diff_hash':hashlib.sha256(
                        json.dumps(proposed_tree,sort_keys=True).encode()).hexdigest()}]
                result.update(item,history=history,proposal_revision=verified_revision,
                    verified_revision=verified_revision if item['status']=='passed' else None)
                checkpoint('verified',result=result,proposal_digest=captured_tree,
                           proposal_revision=verified_revision,
                           verified_revision=result['verified_revision'])
                if builder_stop:
                    result.update(status='blocked',stop_reason=builder_stop)
                    break
                if item['status']=='passed':
                    if apply and permissions.execute_builder:
                        control.check()
                        application_status='partial_or_failed'
                        workspace.apply(expected=verified_apply)
                        application_status='complete'
                        control.check()
                    result['stop_reason']='acceptance_passed'
                    break
                if reserve_only:
                    result['stop_reason']='final_verification_reserve';break
                if not permissions.execute_builder:
                    result['stop_reason']='verification_only';break
                if item['status'] in ('blocked','needs_review') or delta['regressions']:
                    result['stop_reason']='unresolved_verification';break
                stagnant=0 if delta['improved'] else stagnant+1
                if stagnant>policy.no_progress_limit:
                    result['stop_reason']='no_progress';break
                previous.update((check['id'], check) for check in item['checks'])
                previous_tree=proposed_tree
                feedback = _repair_feedback(spec, item)
            else:
                result['stop_reason']='iteration_limit'
    except QuotaExceeded as exc:
        result.update(status='budget_exhausted',stop_reason='budget_admission',verifier_note=redact(str(exc)))
    except WorkspaceViolation as exc:
        result.update(status='blocked',stop_reason='integrity_violation',verifier_note=redact(str(exc)))
    except ResourceLimit:
        result.update(status='blocked',stop_reason='resource_limit')
    except (Cancelled,KeyboardInterrupt):
        result.update(status='cancelled',stop_reason='user_cancelled')
    except TimeoutError:
        result.update(status='blocked',stop_reason='deadline_exhausted')
    except (OSError,RuntimeError,ValueError) as exc:
        result.update(status='blocked',stop_reason='execution_blocked',verifier_note=redact(str(exc))[:1000])
    agent_runs=[o for o in account.observations if o['role']=='builder']
    result.update(run_id=run_id,attempts=len(result['history']),accounting=account.snapshot(),
        task_plan=plan(spec),agent_usage={'runs':agent_runs,
            'observed_tokens':sum(o['observed_tokens'] for o in agent_runs) if agent_runs and all(o.get('usage_complete') and o.get('observed_tokens') is not None for o in agent_runs) else None,
            'complete':bool(agent_runs) and all(o.get('usage_complete',False) for o in agent_runs),
            'enforced_provider_quota':False},
        repaired_check_ids=sorted({identifier for attempt in result['history']
            for identifier in attempt.get('progress_delta',{}).get('newly_passing',[])}),
        budget_verdict=account.snapshot()['budget_verdict'],functional_verdict=result['status'],
        wall_seconds=time.monotonic()-started,policy={'mode':selected_mode,'full_final_suite_required':True,
            'selected_by':'explicit_override' if mode else 'spec_policy' if spec.raw.get('policy',{}).get('mode') else 'balanced_default',
            'final_time_reserve_seconds':policy.final_seconds,'enforcement_kind':'local_soft'},
        verification_selection=locals().get('selections',[]),
        resource_usage={'deterministic_check_ms':locals().get('test_ms',0),
                        'executed_checks':locals().get('executed_count',0),
                        'research_seconds':locals().get('research_seconds',0)},
        environment={'python':platform.python_version(),'platform':platform.system()},
        application_status=application_status,verification_target='detached_proposal',
        warnings=['Host execution has no OS containment'] if backend=='host' else [],
        execution_isolation={'mode':backend,'unsafe_host_authorized':permissions.unsafe_host,
                             'protected_assets_detached':workspace is not None,
                             'http_browser_checks':'host','trusted_python_callbacks':'host'})
    if workspace:
        result['acceptance_integrity']=workspace.evidence()
        result['artifact_refs']={'contract':str(run_dir/'contract.json'),
                                'manifest':str(workspace.state/'manifest.json'),
                                'proposal':str(workspace.builder),'harness':str(workspace.verify_root)}
    if control.observer_errors:
        result['warnings'].append('Event observer failures: '+', '.join(control.observer_errors))
    result['paths']={}
    try:
        report_output = Path(output) if output else spec.root / '.olyder'
        exported = {}
        for name in exporters:
            if not isinstance(name,str) or not name.replace('-','_').isidentifier() or name in ('json','markdown','html'):
                raise ValueError('Invalid or reserved exporter name')
            from .plugins import export
            exported[name] = export(name, result)
        try:
            result['paths'] = save_report(result, report_output, exported=exported,
                                          deadline=deadline if result['status'] == 'passed' else None)
        except ReportDeadlineExceeded:
            result.update(status='blocked',stop_reason='deadline_exhausted_during_artifacts')
            # Exporters saw the provisional PASS. Do not publish it or replay callbacks.
            result['paths'] = save_report(result, report_output, discard_exports=tuple(exported))
        result['artifact_status']='complete'
    except Exception as exc:  # noqa: BLE001 -- terminal execution evidence must survive exporter/IO failures
        result.update(artifact_status='failed',artifact_error=type(exc).__name__,
                      status='blocked',execution_stop_reason=result['stop_reason'],stop_reason='artifact_generation_failed',
                      verifier_note='Could not publish verification reports. Check output permissions and free disk space.')
    finally:
        result['wall_seconds']=time.monotonic()-started
        checkpoint('completed',result=result)
    control.emit('run_finished', status=result['status'])
    return result


def money_zero(value):
    from .ledger import money
    return money(value)==0


def _verify_saved_proposal(saved, contract_spec, permissions, control, *,
                           isolation, image, expected_input=None):
    """Run the shared verifier against a frozen oracle and a detached proposal."""
    root = saved.harness()
    spec = Spec(contract_spec.path, root, contract_spec.raw, contract_spec.digest)
    for check in spec.checks:
        if check["type"] == "command" and any(Path(arg).is_absolute() for arg in check["argv"][1:]):
            raise WorkspaceViolation("Protected checks require relative asset arguments")
    input_before = tree(root)
    modes_before = file_modes(root, input_before)
    dirs_before = directories(root)
    if expected_input is not None and (input_before, modes_before, dirs_before) != expected_input:
        raise WorkspaceViolation("Harness does not match submitted revision")
    control.check_backend = get_backend("docker", image=image) if isolation == "docker" else get_backend("host")
    with activate(control):
        control.check()
        preparation = getattr(control.check_backend, "prepare_detached", None)
        if preparation:
            preparation(root, writable=False)
        item = verify_once(spec, allow_exec=permissions.allow_exec,
                           allow_network=permissions.allow_network, sandbox=isolation,
                           docker_image=image, deadline=control.deadline)
        control.check()
    saved.validate()
    input_after = tree(root)
    if any(input_after.get(name) != digest for name, digest in input_before.items()):
        raise WorkspaceViolation("Verifier modified captured inputs")
    if file_modes(root, input_before) != modes_before or not dirs_before <= directories(root):
        raise WorkspaceViolation("Verifier modified captured input metadata")
    return item


def resume(run_id, workspace='.', *, permissions=None, output=None, recover=False):
    """Reverify a durable proposal; never replay a builder or a paid model call.

    In-flight builder/critic requests require external billing/process
    reconciliation and are deliberately not automatically resumed. Explicit
    recover permits a saved, completed proposal after an interrupted verifier.
    """
    resumed_started=time.monotonic()
    store=RunStore(Path(workspace).resolve()/'.olyder'/'runs')
    state=store.read(run_id)
    phase=state.get('phase')
    if phase=='contract_approved':
        return {'run_id':run_id,'status':'blocked','stop_reason':'approval_receipt',
                'verifier_note':'This ID records approval only. Use olyder report to read the receipt.',
                'replayed_builder':False}
    if phase!='completed' and not (
            recover and phase in ('builder_completed','verified','verifying')):
        return {'run_id':run_id,'status':'blocked','stop_reason':'uncertain_inflight_execution',
                'accounting':state.get('accounting'), 'replayed_builder':False}
    contract=store.path(run_id)/'contract.json'
    try:
        if state.get('checker_sha256')!=_checker_digest():
            raise WorkspaceViolation('Verifier implementation changed; start fresh verification')
        if _digest(contract)!=state.get('spec_sha256'):
            raise WorkspaceViolation('Contract digest changed')
        original=Path(state['spec_path'])
        if original.parent.resolve()!=Path(workspace).resolve():
            raise WorkspaceViolation('Saved specification escapes selected workspace')
        if _digest(original)!=state['spec_sha256']:
            raise WorkspaceViolation('Original requirements changed; start a new run')
        saved=ProtectedWorkspace.reopen(store.path(run_id)/'workspace',state['manifest_sha256'])
        if saved.root.resolve()!=Path(workspace).resolve():
            raise WorkspaceViolation('Saved proposal belongs to another workspace')
        if 'proposal_digest' not in state or tree(saved.builder)!=state['proposal_digest']:
            raise WorkspaceViolation('Saved proposal changed')
        verified_input=_verification_input(saved)
        current_revision=_revision(verified_input)
        if state.get('verified_revision') and state['verified_revision']!=current_revision:
            raise WorkspaceViolation('Saved proposal is not the exact verified revision')
        spec = load_spec(contract)
        permissions = permissions or Permissions()
        isolation = state.get("execution_backend", "host")
        if isolation not in ("host", "docker"):
            raise WorkspaceViolation("Custom backend recovery requires explicit integration")
        # Take the state checkpoint before assembling the mutable harness.
        state = store.update(run_id, state["revision"], {"phase": "resume_started", "cancel_requested": False})
        control = RunControl(resumed_started + spec.raw.get("limits", {}).get("max_seconds", 600),
                             cancelled=lambda: store.read(run_id).get("cancel_requested", False))
        item = _verify_saved_proposal(saved, spec, permissions, control, isolation=isolation,
                                      image=state.get("docker_image", "python:3.13-slim"),
                                      expected_input=verified_input)
        _require_revision(current_revision,_revision(_verification_input(saved)))
        if tree(saved.builder)!=state['proposal_digest']:
            raise WorkspaceViolation('Saved proposal changed during resume verification')
        item.update(run_id=run_id,resumed_verification_only=True,replayed_builder=False,
                    proposal_revision=current_revision,
                    verified_revision=current_revision if item['status']=='passed' else state.get('verified_revision'),
                    verification_target='checkpointed_proposal',application_status='not_attempted',
                    accounting=state.get('accounting'),stop_reason='resume_verification')
        if state.get('ai_review_required') and item['status']=='passed':
            item.update(status='needs_review',independent_critic_status='not_replayed_requires_review')
    except (Cancelled,KeyboardInterrupt):
        item={'run_id':run_id,'status':'cancelled','stop_reason':'user_cancelled'}
    except (OSError,ValueError,RuntimeError) as exc:
        item={'run_id':run_id,'status':'blocked','stop_reason':'resume_integrity_or_state',
              'verifier_note':redact(str(exc))[:1000]}
    item['paths']=save_report(item,Path(output) if output else store.path(run_id)/'resume-report')
    latest=store.read(run_id)
    update={'phase':'completed','last_resume_result':item}
    if item.get('status')=='passed' and item.get('verified_revision'):
        update['verified_revision']=item['verified_revision']
    store.update(run_id,latest['revision'],update)
    return item
