#!/usr/bin/env python3
"""
Lightweight stdio MCP server (JSON-RPC 2.0, Python stdlib only) for My HOI4 Mod (Prykarpattia).

Exposes read-only lookup & validation tools:
  - lookup_state
  - lookup_province
  - lookup_focus
  - find_missing_loc
  - read_hoi4_error_log
  - validate_mod
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = REPO_ROOT / "mod"
PARADOX_LOGS_DIR = Path.home() / ".local/share/Paradox Interactive/Hearts of Iron IV/logs"
VALIDATOR = REPO_ROOT / "tools" / "validate_mod.py"

SERVER_INFO = {
    "name": "prykarpattia-hoi4",
    "version": "1.0.0",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "lookup_state",
        "description": "Look up a HOI4 state by numeric state_id (file, owner, cores, manpower, provinces, victory points, localisation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state_id": {"type": "integer", "description": "Numeric HOI4 state ID (e.g. 574)."}
            },
            "required": ["state_id"],
        },
    },
    {
        "name": "lookup_province",
        "description": "Look up a HOI4 province by numeric province_id from definition.csv and find its owning state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "province_id": {"type": "integer", "description": "Numeric HOI4 province ID."}
            },
            "required": ["province_id"],
        },
    },
    {
        "name": "lookup_focus",
        "description": "Find a national focus definition by focus_id in mod/common/national_focus/ along with its English localisation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "focus_id": {"type": "string", "description": "Focus ID (e.g. HLS_defend_holoskiv)."}
            },
            "required": ["focus_id"],
        },
    },
    {
        "name": "find_missing_loc",
        "description": "Scan focuses and decisions prefixed with a country tag (e.g. HLS, STR, FRU) and report keys missing from mod/localisation/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tag": {"type": "string", "description": "Country tag or key prefix (e.g. HLS)."}
            },
            "required": ["tag"],
        },
    },
    {
        "name": "read_hoi4_error_log",
        "description": "Read the tail of Hearts of Iron IV logs/error.log with optional substring filter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tail": {"type": "integer", "description": "Number of trailing lines to return (default 80).", "default": 80},
                "filter_text": {"type": "string", "description": "Optional case-insensitive substring filter.", "default": ""},
            },
        },
    },
    {
        "name": "validate_mod",
        "description": "Run tools/validate_mod.py across the entire mod or for a single file path.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Optional file path for fast single-file validation.", "default": ""}
            },
        },
    },
]


def load_loc_map() -> dict[str, str]:
    loc: dict[str, str] = {}
    loc_dir = MOD_DIR / "localisation"
    if not loc_dir.exists():
        return loc
    key_re = re.compile(r'^\s*([A-Za-z0-9_.-]+):\d*\s+"(.*)"\s*$')
    for yml in sorted(loc_dir.rglob("*.yml")):
        try:
            text = yml.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            m = key_re.match(line)
            if m:
                loc[m.group(1)] = m.group(2)
    return loc


def tool_lookup_state(args: dict[str, Any]) -> dict[str, Any]:
    state_id = int(args["state_id"])
    states_dir = MOD_DIR / "history" / "states"
    matches = sorted(states_dir.glob(f"{state_id}-*.txt"))
    if not matches:
        matches = sorted(states_dir.glob(f"{state_id}.txt"))
    if not matches:
        return {"error": f"State {state_id} not found in mod/history/states/."}

    path = matches[0]
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    owner_m = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})\b", text)
    manpower_m = re.search(r"\bmanpower\s*=\s*(\d+)", text)
    cores = re.findall(r"\badd_core_of\s*=\s*([A-Z0-9]{3})\b", text)
    provs_m = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", text, re.DOTALL)
    provinces = [int(x) for x in re.findall(r"\d+", provs_m.group(1))] if provs_m else []
    vps = [
        {"province": int(p), "value": int(v)}
        for p, v in re.findall(r"\bvictory_points\s*=\s*\{\s*(\d+)\s+(\d+)\s*\}", text)
    ]
    loc = load_loc_map()
    return {
        "state_id": state_id,
        "file": str(path.relative_to(REPO_ROOT)),
        "name_loc": loc.get(f"STATE_{state_id}"),
        "owner": owner_m.group(1) if owner_m else None,
        "cores": cores,
        "manpower": int(manpower_m.group(1)) if manpower_m else None,
        "province_count": len(provinces),
        "provinces": provinces,
        "victory_points": vps,
    }


def tool_lookup_province(args: dict[str, Any]) -> dict[str, Any]:
    pid = int(args["province_id"])
    def_file = MOD_DIR / "map" / "definition.csv"
    row_info = None
    if def_file.exists():
        prefix = f"{pid};"
        for line in def_file.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if line.startswith(prefix):
                parts = line.split(";")
                if len(parts) >= 8:
                    row_info = {
                        "id": pid,
                        "rgb": [int(parts[1]), int(parts[2]), int(parts[3])],
                        "type": parts[4],
                        "coastal": parts[5] == "true",
                        "terrain": parts[6],
                        "continent": int(parts[7]),
                    }
                break

    owning_state = None
    states_dir = MOD_DIR / "history" / "states"
    if states_dir.exists():
        pid_pat = re.compile(rf"(?<!\d){pid}(?!\d)")
        for sf in sorted(states_dir.glob("*.txt")):
            text = sf.read_text(encoding="utf-8-sig", errors="replace")
            provs_m = re.search(r"\bprovinces\s*=\s*\{([^}]*)\}", text, re.DOTALL)
            if provs_m and pid_pat.search(provs_m.group(1)):
                id_m = re.search(r"\bid\s*=\s*(\d+)", text)
                owner_m = re.search(r"\bowner\s*=\s*([A-Z0-9]{3})\b", text)
                owning_state = {
                    "state_id": int(id_m.group(1)) if id_m else None,
                    "file": str(sf.relative_to(REPO_ROOT)),
                    "owner": owner_m.group(1) if owner_m else None,
                }
                break

    return {"province": row_info, "owning_state": owning_state}


def tool_lookup_focus(args: dict[str, Any]) -> dict[str, Any]:
    focus_id = str(args["focus_id"]).strip()
    nf_dir = MOD_DIR / "common" / "national_focus"
    pat = re.compile(rf"\bid\s*=\s*{re.escape(focus_id)}\b")
    for nf in sorted(nf_dir.glob("*.txt")):
        lines = nf.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        for idx, line in enumerate(lines):
            if pat.search(line.split("#", 1)[0]):
                start = max(0, idx - 2)
                end = min(len(lines), idx + 35)
                loc = load_loc_map()
                return {
                    "focus_id": focus_id,
                    "file": str(nf.relative_to(REPO_ROOT)),
                    "line": idx + 1,
                    "loc_title": loc.get(focus_id),
                    "loc_desc": loc.get(f"{focus_id}_desc"),
                    "snippet": "\n".join(lines[start:end]),
                }
    return {"error": f"Focus '{focus_id}' not found in mod/common/national_focus/."}


def tool_find_missing_loc(args: dict[str, Any]) -> dict[str, Any]:
    tag = str(args["tag"]).strip()
    prefix = f"{tag}_"
    loc = load_loc_map()
    missing_focuses: list[str] = []
    missing_decisions: list[str] = []

    nf_dir = MOD_DIR / "common" / "national_focus"
    if nf_dir.exists():
        for nf in sorted(nf_dir.glob("*.txt")):
            text = nf.read_text(encoding="utf-8-sig", errors="replace")
            for m in re.finditer(rf"\bid\s*=\s*({re.escape(prefix)}[A-Za-z0-9_]+)\b", text):
                fid = m.group(1)
                if fid not in loc and fid not in missing_focuses:
                    missing_focuses.append(fid)

    dec_dir = MOD_DIR / "common" / "decisions"
    if dec_dir.exists():
        for df in sorted(dec_dir.glob("*.txt")):
            text = df.read_text(encoding="utf-8-sig", errors="replace")
            for m in re.finditer(rf"^\t({re.escape(prefix)}[A-Za-z0-9_]+)\s*=\s*\{{", text, re.MULTILINE):
                did = m.group(1)
                if did not in loc and did not in missing_decisions:
                    missing_decisions.append(did)

    return {
        "tag": tag,
        "missing_focus_keys": missing_focuses,
        "missing_decision_keys": missing_decisions,
        "total_missing": len(missing_focuses) + len(missing_decisions),
    }


def tool_read_error_log(args: dict[str, Any]) -> dict[str, Any]:
    tail = int(args.get("tail", 80))
    filter_text = str(args.get("filter_text", "")).lower()
    log_path = PARADOX_LOGS_DIR / "error.log"
    if not log_path.exists():
        return {"error": f"Log file not found at {log_path}."}
    try:
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return {"error": f"Cannot read {log_path}: {exc}"}

    if filter_text:
        lines = [ln for ln in lines if filter_text in ln.lower()]
    return {
        "path": str(log_path),
        "total_matching_lines": len(lines),
        "lines": lines[-tail:] if tail > 0 else lines,
    }


def tool_validate_mod(args: dict[str, Any]) -> dict[str, Any]:
    cmd = [sys.executable, str(VALIDATOR), "--json"]
    fp = str(args.get("file_path") or "").strip()
    if fp:
        cmd.extend(["--file", fp])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "stdout": proc.stdout, "stderr": proc.stderr, "returncode": proc.returncode}


TOOL_DISPATCH = {
    "lookup_state": tool_lookup_state,
    "lookup_province": tool_lookup_province,
    "lookup_focus": tool_lookup_focus,
    "find_missing_loc": tool_find_missing_loc,
    "read_hoi4_error_log": tool_read_error_log,
    "validate_mod": tool_validate_mod,
}


def send_response(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_request(req: dict[str, Any]) -> None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        send_response({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        })
        return

    if method in {"notifications/initialized", "initialized"}:
        return

    if method == "ping":
        send_response({"jsonrpc": "2.0", "id": req_id, "result": {}})
        return

    if method == "tools/list":
        send_response({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS},
        })
        return

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        fn = TOOL_DISPATCH.get(name)
        if not fn:
            send_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            })
            return
        try:
            data = fn(arguments)
            send_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                },
            })
        except Exception as exc:
            send_response({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Tool error: {exc}"}],
                },
            })
        return

    if req_id is not None:
        send_response({
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        })


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle_request(req)
    return 0


if __name__ == "__main__":
    sys.exit(main())
