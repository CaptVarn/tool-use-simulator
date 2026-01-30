from __future__ import annotations

import os
from .core import ToolResult


def write_text(path: str, content: str, overwrite: bool = True) -> ToolResult:
    try:
        if (not overwrite) and os.path.exists(path):
            return ToolResult(ok=False, error="File already exists", meta={"path": path})

        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        return ToolResult(ok=True, output=f"Wrote {len(content)} chars", meta={"path": path})
    except Exception as e:
        return ToolResult(ok=False, error=f"{type(e).__name__}: {e}", meta={"path": path})

