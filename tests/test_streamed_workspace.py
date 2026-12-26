import hashlib
import tracemalloc

import pytest

from olyder.workspace import WorkspaceViolation, tree


def test_hashing_large_files_uses_bounded_heap(tmp_path):
    asset = tmp_path / "asset.bin"
    block = b"fixture data" * 8192
    expected = hashlib.sha256()
    with asset.open("wb") as output:
        for _ in range(192):
            output.write(block)
            expected.update(block)

    tracemalloc.start()
    try:
        fingerprints = tree(tmp_path)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert fingerprints == {"asset.bin": expected.hexdigest()}
    assert peak < 3 * 1024 * 1024, f"fingerprint allocation peaked at {peak} bytes"


def test_snapshot_size_bound_is_aggregate(tmp_path):
    (tmp_path / "a").write_bytes(b"a" * 8)
    (tmp_path / "b").write_bytes(b"b" * 8)
    with pytest.raises(WorkspaceViolation, match="byte bound|snapshot exceeds"):
        tree(tmp_path, max_bytes=12)
