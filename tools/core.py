from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional


@dataclass
class ToolResult:
    ok: bool
    output: Optional[str] = None
    error: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class FailurePolicy:
    """
    Simple failure injection:
    - always_fail: tool always fails
    - fail_first_n: tool fails the first N calls, then succeeds
    """

    def __init__(self, always_fail: bool = False, fail_first_n: int = 0) -> None:
        self.always_fail = bool(always_fail)
        self.fail_first_n = int(fail_first_n)
        self.calls = 0

    def should_fail(self) -> bool:
        self.calls += 1
        if self.always_fail:
            return True
        if self.calls <= self.fail_first_n:
            return True
        return False

