"""Archive review rules run without packaging tools installed."""
from pathlib import Path
import re

import pytest

from scripts.verify_distribution import _assert_no_sensitive_entries


@pytest.mark.parametrize("name", [
    "olyder/data/.env.local", "olyder/.netrc", "olyder/data/protected.key",
    "olyder-archive/tests/test_secret.py", "olyder/../outside.txt",
])
def test_archive_refuses_private_test_and_unsafe_entries(name):
    with pytest.raises(AssertionError):
        _assert_no_sensitive_entries({name})


def test_ci_actions_are_immutable():
    repo = Path(__file__).resolve().parents[1]
    workflow = (repo / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    actions = re.findall(r"uses:\s+actions/[\w-]+@([^\s]+)", workflow)
    assert actions and all(re.fullmatch(r"[a-f0-9]{40}", pin) for pin in actions)
