"""Record explicit local consent for a reviewed acceptance contract."""
import re

from .config import ConfigError, load_spec
from .state import RunStore


def record_approval(spec_path, actor):
    actor = actor.strip()
    if not re.fullmatch(r"[\w][\w .@-]{0,119}", actor):
        raise ConfigError("Approval needs a short operator label with no control characters")
    spec = load_spec(spec_path)
    store = RunStore(spec.root / ".olyder" / "runs")
    return store.create({
        "phase": "contract_approved",
        "actor": actor,
        "spec_sha256": spec.digest,
        "check_ids": [check["id"] for check in spec.checks],
    })
