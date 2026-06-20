"""Nell — Greeter & KB intake orchestrator."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.agent_identity import get_greeting


def nell_greet(*, include_intake: bool = True) -> dict:
    return get_greeting("nell", include_intake=include_intake)
