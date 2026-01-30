from __future__ import annotations

from .core import ToolResult, FailurePolicy


def run(command: str, policy: FailurePolicy) -> ToolResult:
    if policy.should_fail():
        return ToolResult(ok=False, error="(simulated) shell blocked / denied", meta={"command": command})

    # stub output; does not execute anything
    return ToolResult(ok=True, output=f"(stub) Would run: {command}", meta={"command": command, "executed": False})

