import json
from pathlib import Path

import pytest

from olyder.config import load_spec
from olyder.workspace import ProtectedWorkspace, WorkspaceViolation


def project(root):
    (root/'tests').mkdir()
    (root/'tests'/'oracle.py').write_text('assert True')
    (root/'app.py').write_text('value = 1')
    (root/'olyder.json').write_text(json.dumps({'goal':'two', 'checks':[
        {'id':'two','type':'file','path':'app.py','contains':'2'}]}))
    return load_spec(root/'olyder.json')


def test_detached_assets_and_proposal(tmp_path):
    root=tmp_path/'project'; root.mkdir()
    workspace=ProtectedWorkspace(project(root), tmp_path/'state')
    assert not (workspace.builder/'tests').exists()
    assert not (workspace.builder/'olyder.json').exists()
    (workspace.builder/'app.py').write_text('value = 2')
    harness=workspace.harness()
    assert (harness/'tests'/'oracle.py').read_text() == 'assert True'
    assert (harness/'app.py').read_text() == 'value = 2'
    assert (root/'app.py').read_text() == 'value = 1'
    workspace.apply()
    assert (root/'app.py').read_text() == 'value = 2'


@pytest.mark.parametrize('path', ['tests/oracle.py','olyder.json','tests/new.py','.env'])
def test_builder_cannot_supply_trusted_assets(tmp_path,path):
    root=tmp_path/'project';root.mkdir()
    workspace=ProtectedWorkspace(project(root),tmp_path/'state')
    target=workspace.builder/path;target.parent.mkdir(exist_ok=True,parents=True)
    target.write_text('spoof')
    with pytest.raises(WorkspaceViolation):
        workspace.harness()


def test_concurrent_original_edit_not_overwritten(tmp_path):
    root=tmp_path/'project';root.mkdir()
    workspace=ProtectedWorkspace(project(root),tmp_path/'state')
    (root/'app.py').write_text('user edit')
    with pytest.raises(WorkspaceViolation):
        workspace.apply()


def test_trusted_snapshot_tampering_blocks(tmp_path):
    root=tmp_path/'project';root.mkdir()
    workspace=ProtectedWorkspace(project(root),tmp_path/'state')
    (workspace.trusted/'tests'/'oracle.py').write_text('spoof')
    with pytest.raises(WorkspaceViolation):
        workspace.harness()


def test_case_variant_cannot_replace_oracle(tmp_path):
    root=tmp_path/'project';root.mkdir()
    workspace=ProtectedWorkspace(project(root),tmp_path/'state')
    (workspace.builder/'TESTS').mkdir()
    (workspace.builder/'TESTS'/'oracle.py').write_text('pass')
    with pytest.raises(WorkspaceViolation):
        workspace.harness()


def test_missing_oracle_cannot_be_manufactured(tmp_path):
    root=tmp_path/'project';root.mkdir()
    path=root/'olyder.json';path.write_text(json.dumps({'goal':'trust','checks':[
        {'id':'oracle','type':'command','argv':['python','acceptance_missing.py']}]}))
    with pytest.raises(WorkspaceViolation):
        ProtectedWorkspace(load_spec(path),tmp_path/'state')


def test_apply_binds_to_expected_verified_proposal(tmp_path):
    from olyder.workspace import directories, file_modes
    root=tmp_path/'project'; root.mkdir()
    workspace=ProtectedWorkspace(project(root), tmp_path/'state')
    (workspace.builder/'app.py').write_text('value = 2')
    workspace.harness()
    proposed=workspace.validate()
    expected=(proposed,file_modes(workspace.builder,proposed),directories(workspace.builder))
    (workspace.builder/'app.py').write_text('value = 3')
    with pytest.raises(WorkspaceViolation):
        workspace.apply(expected=expected)
    assert (root/'app.py').read_text()=='value = 1'
    (workspace.builder/'app.py').write_text('value = 2')
    workspace.apply(expected=expected)
    assert (root/'app.py').read_text()=='value = 2'


def _mutating_copy(monkeypatch, workspace):
    """Wrap _copy so the builder file changes while it is being copied."""
    import olyder.workspace as workspace_module
    real_copy=workspace_module._copy
    def copy(source, target, names):
        if Path(source)==workspace.builder:
            (workspace.builder/'app.py').write_text('value = 999')
        return real_copy(source, target, names)
    monkeypatch.setattr(workspace_module, '_copy', copy)


def test_harness_rejects_proposal_mutated_during_copy(tmp_path, monkeypatch):
    root=tmp_path/'project'; root.mkdir()
    workspace=ProtectedWorkspace(project(root), tmp_path/'state')
    (workspace.builder/'app.py').write_text('value = 2')
    _mutating_copy(monkeypatch, workspace)
    with pytest.raises(WorkspaceViolation):
        workspace.harness()


def test_apply_rejects_proposal_mutated_during_copy(tmp_path, monkeypatch):
    root=tmp_path/'project'; root.mkdir()
    workspace=ProtectedWorkspace(project(root), tmp_path/'state')
    (workspace.builder/'app.py').write_text('value = 2')
    workspace.harness()
    _mutating_copy(monkeypatch, workspace)
    with pytest.raises(WorkspaceViolation):
        workspace.apply()
    # The unverified bytes must never reach the original workspace.
    assert (root/'app.py').read_text()=='value = 1'
