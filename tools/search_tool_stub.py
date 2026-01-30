from __future__ import annotations

from .core import ToolResult, FailurePolicy


def query(q: str, policy: FailurePolicy) -> ToolResult:
    if policy.should_fail():
        return ToolResult(ok=False, error="(simulated) search temporary failure", meta={"query": q})

    # deterministic fake results
    out = (
        f"Results for: {q}\n"
        "- Keep README short and runnable (install/run examples)\n"
        "- Document inputs/outputs and exit codes\n"
    )
    return ToolResult(ok=True, output=out, meta={"query": q, "provider": "stub"})

