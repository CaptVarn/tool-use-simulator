#!/usr/bin/env python3
"""
tool-use-simulator (v1)

Simulates an agent that:
- reads a scenario
- selects tools (files/search/shell stubs)
- handles failures with retry/fallback
- writes a structured JSON trace

Stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from tools.core import FailurePolicy, ToolResult
from tools.files_tool import write_text
from tools.search_tool_stub import query as search_query
from tools.shell_tool_stub import run as shell_run


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class StepRecord:
    step: int
    decision: str
    tool_call: Optional[str]
    args: Optional[Dict[str, Any]]
    result: Optional[Dict[str, Any]]


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def load_scenarios(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_policies(failure_injection: Dict[str, Any]) -> Dict[str, FailurePolicy]:
    def mk(tool_name: str) -> FailurePolicy:
        cfg = failure_injection.get(tool_name, {}) or {}
        return FailurePolicy(
            always_fail=bool(cfg.get("always_fail", False)),
            fail_first_n=int(cfg.get("fail_first_n", 0)),
        )

    return {
        "search": mk("search"),
        "shell": mk("shell"),
    }


def agent_run(task: str, expected: Dict[str, Any], policies: Dict[str, FailurePolicy]) -> Dict[str, Any]:
    """
    Very small deterministic agent.
    Strategy:
    - If task mentions README/doc: write outline file, then try search for best practices (retry once), append bullets.
    - If task mentions run command: attempt shell tool (may fail), then still write a file describing what happened.
    """
    trace: List[StepRecord] = []
    called_tools: List[str] = []
    written_files: List[str] = []

    def record(step: int, decision: str, tool_call: Optional[str], args: Optional[Dict[str, Any]], res: Optional[ToolResult]) -> None:
        trace.append(
            StepRecord(
                step=step,
                decision=decision,
                tool_call=tool_call,
                args=args,
                result=res.to_dict() if res is not None else None,
            )
        )

    t = task.lower()
    step = 0

    # Branch: README/doc task
    if "readme" in t or "doc" in t or "documentation" in t:
        # 1) Create outline
        step += 1
        path = "traces/README_outline.md"
        content = "# README Outline\n\n- What it does\n- How to run\n- Inputs/Outputs\n- Notes\n"
        res = write_text(path=path, content=content, overwrite=True)
        called_tools.append("files.write_text")
        written_files.append(path)
        record(step, "Create initial README outline file", "files.write_text", {"path": path}, res)

        # 2) Search best practices (retry once on failure)
        step += 1
        q = "best practices writing a GitHub README for a CLI tool"
        res2 = search_query(q=q, policy=policies["search"])
        called_tools.append("search.query")
        record(step, "Search for README best practices", "search.query", {"q": q}, res2)

        if not res2.ok:
            step += 1
            res3 = search_query(q=q, policy=policies["search"])
            called_tools.append("search.query")
            record(step, "Retry search after failure", "search.query", {"q": q}, res3)
            res2 = res3

        # 3) Append results (even if search failed, we write a placeholder)
        step += 1
        bullets = res2.output if (res2.ok and res2.output) else "No search results available (simulated failure).\n"
        append = "\n## Best Practices (simulated)\n\n" + bullets
        res4 = write_text(path=path, content=content + append, overwrite=True)
        called_tools.append("files.write_text")
        record(step, "Update README outline with best-practice bullets", "files.write_text", {"path": path}, res4)

    # Branch: shell/run task
    elif "run" in t or "command" in t or "echo" in t:
        step += 1
        cmd = "echo hello"
        res = shell_run(command=cmd, policy=policies["shell"])
        called_tools.append("shell.run")
        record(step, "Attempt to run command via shell tool (stubbed)", "shell.run", {"command": cmd}, res)

        step += 1
        path = "traces/shell_task_result.txt"
        written_files.append(path)
        called_tools.append("files.write_text")
        note = res.output if res.ok else f"Shell failed: {res.error}"
        res2 = write_text(path=path, content=note + "\n", overwrite=True)
        record(step, "Write shell tool outcome to file", "files.write_text", {"path": path}, res2)

    else:
        # Default: write task note
        step += 1
        path = "traces/task_note.txt"
        called_tools.append("files.write_text")
        written_files.append(path)
        res = write_text(path=path, content=f"Task:\n{task}\n", overwrite=True)
        record(step, "Write task note to file", "files.write_text", {"path": path}, res)

    # Evaluate expectations (simple, deterministic)
    exp_tools = expected.get("must_call_tools", []) or []
    exp_files = expected.get("must_write_files", []) or []
    max_steps = int(expected.get("max_steps", 50))

    tool_ok = all(t in called_tools for t in exp_tools)
    files_ok = all(f in written_files for f in exp_files)
    steps_ok = (len(trace) <= max_steps)

    passed = tool_ok and files_ok and steps_ok

    return {
        "meta": {
            "task": task,
            "generated_at_utc": utc_now_iso(),
            "steps": len(trace),
        },
        "expectations": {
            "must_call_tools": exp_tools,
            "must_write_files": exp_files,
            "max_steps": max_steps,
        },
        "observed": {
            "called_tools": called_tools,
            "written_files": written_files,
        },
        "passed": passed,
        "trace": [asdict(r) for r in trace],
    }


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Tool Use Simulator (agent + tool stubs)")
    p.add_argument("--scenarios", default="scenarios/example_scenarios.json", help="Scenario suite JSON path")
    p.add_argument("--id", required=True, help="Scenario id to run")
    p.add_argument("--outdir", default="traces", help="Trace output directory")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    suite = load_scenarios(args.scenarios)

    scenario = None
    for s in suite.get("scenarios", []) or []:
        if s.get("id") == args.id:
            scenario = s
            break

    if scenario is None:
        print(f"Scenario not found: {args.id}")
        return 2

    ensure_dir(args.outdir)

    policies = build_policies(scenario.get("failure_injection", {}) or {})
    report = agent_run(scenario["task"], scenario.get("expected", {}) or {}, policies)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(args.outdir, f"trace_{args.id}_{stamp}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"Scenario: {args.id} | Passed: {report['passed']} | Steps: {report['meta']['steps']}")
    print(f"Wrote: {out_path}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

