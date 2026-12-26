#!/usr/bin/env python3
"""PostToolUse validator hook for mod/ edits."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VALIDATOR = REPO_ROOT / "tools" / "validate_mod.py"
MOD_DIR = (REPO_ROOT / "mod").resolve()


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return 0

    if payload.get("error"):
        print("{}")
        return 0

    tool_call = payload.get("toolCall") or {}
    args = tool_call.get("args") or {}
    raw_path = str(args.get("Path") or args.get("path") or "")
    if not raw_path:
        print("{}")
        return 0

    target = Path(raw_path).resolve()
    try:
        target.relative_to(MOD_DIR)
    except ValueError:
        print("{}")
        return 0

    if not VALIDATOR.exists():
        print("{}")
        return 0

    try:
        proc = subprocess.run(
            [sys.executable, str(VALIDATOR), "--file", str(target), "--json"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        data = json.loads(proc.stdout)
    except Exception:
        print("{}")
        return 0

    errors = data.get("errors") or []
    if not errors:
        print("{}")
        return 0

    lines = [f"File saved, but HOI4 validator found {len(errors)} error(s) in {target.name}:"]
    for err in errors:
        lines.append(f"- [{err.get('check')}] {err.get('message')}")
    lines.append("Please fix these issues immediately.")

    print(json.dumps({"overwriteResult": "\n".join(lines)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
