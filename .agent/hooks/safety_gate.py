#!/usr/bin/env python3
"""PreToolUse safety gate for My HOI4 Mod."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return 0

    tool_call = payload.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}

    if tool_name in {"write_file", "edit_file"}:
        raw_path = str(args.get("Path") or args.get("path") or "")
        if raw_path:
            norm = raw_path.replace("\\", "/")
            parts = Path(norm).parts
            if "backups" in parts:
                print(json.dumps({
                    "decision": "deny",
                    "reason": "Blocked: files under backups/ are read-only archives.",
                }))
                return 0
            lower = norm.lower()
            if lower.endswith(".osm.geojson") or lower.endswith(".psd"):
                print(json.dumps({
                    "decision": "ask",
                    "reason": f"Modifying raw source asset ({Path(norm).name}) requires confirmation.",
                }))
                return 0

    print(json.dumps({"decision": "allow"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
