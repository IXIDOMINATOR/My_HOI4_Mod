#!/usr/bin/env python3
"""
Deterministic HOI4 1.20 mod validator for My HOI4 Mod (Prykarpattia).

Usage:
  python3 tools/validate_mod.py                  # Full mod audit
  python3 tools/validate_mod.py --file <path>    # Fast single-file check (for hooks)
  python3 tools/validate_mod.py --json           # JSON output for MCP / tooling
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = REPO_ROOT / "mod"
PARADOX_MOD_FILE = Path.home() / ".local/share/Paradox Interactive/Hearts of Iron IV/mod/my_hoi4_mod.mod"

INDEXED_BMPS = {"rivers.bmp", "terrain.bmp", "cities.bmp", "trees.bmp"}
CLAUSEWITZ_EXTS = {".txt", ".gui", ".gfx"}
BRACE_CHECK_DIRS = {"common", "events", "history", "interface"}


class ValidationResult:
    def __init__(self) -> None:
        self.errors: list[dict[str, str]] = []
        self.warnings: list[dict[str, str]] = []
        self.checked_files: int = 0

    def add_error(self, file_path: Path | str, check: str, message: str) -> None:
        self.errors.append({
            "file": str(file_path),
            "check": check,
            "message": message,
        })

    def add_warning(self, file_path: Path | str, check: str, message: str) -> None:
        self.warnings.append({
            "file": str(file_path),
            "check": check,
            "message": message,
        })

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": len(self.errors) == 0,
            "checked_files": self.checked_files,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": self.errors,
            "warnings": self.warnings,
        }


def rel_path(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def check_yml_file(path: Path, result: ValidationResult) -> None:
    result.checked_files += 1
    rp = rel_path(path)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        result.add_error(rp, "yml_read", f"Cannot read file: {exc}")
        return

    if not raw.startswith(b"\xef\xbb\xbf"):
        result.add_error(rp, "utf8_bom", "Missing UTF-8 BOM (must be encoded as utf-8-sig).")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        result.add_error(rp, "utf8_decode", f"Invalid UTF-8 encoding: {exc}")
        return

    found_lang = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.match(r"^l_[a-z_]+:\s*$", stripped):
            found_lang = True
        break

    if not found_lang:
        result.add_error(rp, "yml_header", "First non-comment line must be a language header (e.g. 'l_english:').")


def check_braces(path: Path, result: ValidationResult) -> None:
    result.checked_files += 1
    rp = rel_path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as exc:
        result.add_error(rp, "txt_read", f"Cannot read file: {exc}")
        return

    depth = 0
    in_string = False
    escaped = False
    first_unmatched_close: int | None = None

    for lineno, line in enumerate(text.splitlines(), start=1):
        in_string = False
        escaped = False
        for ch in line:
            if escaped:
                escaped = False
                continue
            if ch == "\\" and in_string:
                escaped = True
                continue
            if ch == '"':
                in_string = not in_string
                continue
            if not in_string:
                if ch == "#":
                    break
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth < 0 and first_unmatched_close is None:
                        first_unmatched_close = lineno

    if first_unmatched_close is not None:
        result.add_error(rp, "brace_balance", f"Unmatched closing '}}' at line {first_unmatched_close}.")
    elif depth != 0:
        result.add_error(rp, "brace_balance", f"Unbalanced braces: {depth} unclosed '{{' at end of file.")


def check_manpower_file(path: Path, result: ValidationResult) -> None:
    rp = rel_path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return

    # Strip comments before invariant checks
    clean_lines = [line.split("#", 1)[0] for line in text.splitlines()]
    clean = "\n".join(clean_lines)

    if "mobilization_laws" in clean:
        if not re.search(r"\blaw\s*=\s*yes\b", clean):
            result.add_error(rp, "manpower_invariant", "Missing 'law = yes' in mobilization_laws.")
        if not re.search(r"\buse_list_view\s*=\s*yes\b", clean):
            result.add_error(rp, "manpower_invariant", "Missing 'use_list_view = yes' in mobilization_laws.")
        # Check standard mobilization laws do not have allowed = { always = no }
        for law_name in (
            "disarmed_nation",
            "volunteer_only",
            "limited_conscription",
            "extensive_conscription",
            "service_by_requirement",
            "all_adults_serve",
            "scraping_the_barrel",
        ):
            m = re.search(rf"\b{law_name}\s*=\s*\{{", clean)
            if not m:
                continue
            # Scan balanced block for this law
            start = m.end()
            depth = 1
            i = start
            while i < len(clean) and depth > 0:
                if clean[i] == "{":
                    depth += 1
                elif clean[i] == "}":
                    depth -= 1
                i += 1
            block = clean[start:i]
            if re.search(r"\ballowed\s*=\s*\{\s*always\s*=\s*no\s*\}", block):
                result.add_error(
                    rp,
                    "manpower_invariant",
                    f"Standard law '{law_name}' has 'allowed = {{ always = no }}' (causes 0% mobilization and division deletion).",
                )


def load_all_loc_keys() -> set[str]:
    keys: set[str] = set()
    loc_dir = MOD_DIR / "localisation"
    if not loc_dir.exists():
        return keys
    key_re = re.compile(r"^\s*([A-Za-z0-9_.-]+):\d*\s+\"")
    for yml in loc_dir.rglob("*.yml"):
        try:
            text = yml.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            m = key_re.match(line)
            if m:
                keys.add(m.group(1))
    return keys


VANILLA_COST_KEY_RE = re.compile(
    r"^decision_cost_(CP|PP|IE|army_xp|navy_xp|air_xp|civ_factory|convoys|manpower|political_power|command_power)_"
)


def check_custom_cost_text(path: Path, loc_keys: set[str], result: ValidationResult) -> None:
    rp = rel_path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return

    for lineno, line in enumerate(text.splitlines(), start=1):
        code = line.split("#", 1)[0]
        m = re.search(r"\bcustom_cost_text\s*=\s*([A-Za-z0-9_.-]+)", code)
        if not m:
            continue
        key = m.group(1)
        if VANILLA_COST_KEY_RE.match(key):
            continue
        if key not in loc_keys:
            result.add_error(rp, "custom_cost_text", f"Line {lineno}: missing localisation key '{key}'.")
        if f"{key}_blocked" not in loc_keys:
            result.add_error(
                rp,
                "custom_cost_text",
                f"Line {lineno}: missing localisation key '{key}_blocked' for custom_cost_text '{key}'.",
            )


def check_indexed_bmp(path: Path, result: ValidationResult) -> None:
    result.checked_files += 1
    rp = rel_path(path)
    try:
        header = path.read_bytes()[:54]
    except OSError as exc:
        result.add_error(rp, "bmp_read", f"Cannot read BMP header: {exc}")
        return

    if len(header) < 54 or header[:2] != b"BM":
        result.add_error(rp, "bmp_header", "Not a valid BMP file.")
        return

    bf_off_bits = struct.unpack_from("<I", header, 10)[0]
    bit_count = struct.unpack_from("<H", header, 28)[0]
    clr_used, clr_important = struct.unpack_from("<II", header, 46)

    if bit_count != 8:
        result.add_error(rp, "bmp_indexed", f"Expected 8-bit indexed BMP, got {bit_count}-bit.")
    if clr_used != 0 or clr_important != 0:
        result.add_error(
            rp,
            "bmp_clr_used",
            f"biClrUsed={clr_used}, biClrImportant={clr_important} (both must be 0 for HOI4).",
        )
    if bf_off_bits != 1078:
        result.add_warning(
            rp,
            "bmp_palette_offset",
            f"bfOffBits={bf_off_bits} (expected 1078 for full 256-color palette).",
        )


def check_no_trailing_blank_lines(path: Path, result: ValidationResult) -> None:
    result.checked_files += 1
    rp = rel_path(path)
    try:
        raw = path.read_bytes()
    except OSError:
        return
    if raw.endswith(b"\n\n") or raw.endswith(b"\r\n\r\n"):
        result.add_error(rp, "trailing_blank_line", "File has trailing blank lines (triggers HOI4 parse errors).")


def parse_replace_paths(mod_file: Path) -> set[str]:
    paths: set[str] = set()
    text = mod_file.read_text(encoding="utf-8-sig", errors="replace")
    for line in text.splitlines():
        code = line.split("#", 1)[0]
        m = re.search(r'replace_path\s*=\s*"([^"]+)"', code)
        if m:
            paths.add(m.group(1).strip())
    return paths


def check_replace_path_sync(result: ValidationResult) -> None:
    desc = MOD_DIR / "descriptor.mod"
    if not desc.exists():
        result.add_error("mod/descriptor.mod", "descriptor_missing", "mod/descriptor.mod not found.")
        return

    result.checked_files += 1
    desc_paths = parse_replace_paths(desc)

    try:
        if not PARADOX_MOD_FILE.exists():
            result.add_warning(
                "mod/descriptor.mod",
                "replace_path_sync",
                f"External descriptor not found at {PARADOX_MOD_FILE}; skipped sync check.",
            )
            return
        ext_paths = parse_replace_paths(PARADOX_MOD_FILE)
    except OSError:
        result.add_warning(
            "mod/descriptor.mod",
            "replace_path_sync",
            f"Cannot access {PARADOX_MOD_FILE} (sandboxed); skipped sync check.",
        )
        return

    only_desc = sorted(desc_paths - ext_paths)
    only_ext = sorted(ext_paths - desc_paths)
    if only_desc or only_ext:
        details = []
        if only_desc:
            details.append(f"only in descriptor.mod: {only_desc}")
        if only_ext:
            details.append(f"only in my_hoi4_mod.mod: {only_ext}")
        result.add_error(
            "mod/descriptor.mod",
            "replace_path_sync",
            "replace_path mismatch between mod/descriptor.mod and Paradox user data descriptor ("
            + "; ".join(details)
            + ").",
        )


def check_default_focus_tree(result: ValidationResult) -> None:
    nf_dir = MOD_DIR / "common" / "national_focus"
    if not nf_dir.exists():
        return
    for txt in nf_dir.glob("*.txt"):
        try:
            text = txt.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            code = line.split("#", 1)[0]
            if re.search(r"\bdefault\s*=\s*yes\b", code):
                return
    result.add_error(
        "mod/common/national_focus",
        "default_focus_tree",
        "No focus tree with 'default = yes' found (causes SIGSEGV on startup).",
    )


def validate_single_file(target: Path, result: ValidationResult) -> None:
    if not target.exists() or not target.is_file():
        return

    try:
        rel = target.resolve().relative_to(MOD_DIR.resolve())
    except ValueError:
        return  # File is outside mod/

    parts = rel.parts
    if not parts:
        return

    top = parts[0]
    name = target.name
    suffix = target.suffix.lower()

    if top == "localisation" and suffix == ".yml":
        check_yml_file(target, result)
    elif top in BRACE_CHECK_DIRS and suffix in CLAUSEWITZ_EXTS:
        check_braces(target, result)
        if rel.as_posix() == "common/ideas/_manpower.txt":
            check_manpower_file(target, result)
        if len(parts) >= 2 and parts[0] == "common" and parts[1] == "decisions" and suffix == ".txt":
            loc_keys = load_all_loc_keys()
            check_custom_cost_text(target, loc_keys, result)
    elif top == "map" and name in INDEXED_BMPS:
        check_indexed_bmp(target, result)
    elif rel.as_posix() in {"map/buildings.txt", "map/definition.csv"}:
        check_no_trailing_blank_lines(target, result)
    elif rel.as_posix() == "descriptor.mod":
        check_replace_path_sync(result)


def validate_all(result: ValidationResult) -> None:
    # 1. Localisation .yml files
    loc_dir = MOD_DIR / "localisation"
    if loc_dir.exists():
        for yml in sorted(loc_dir.rglob("*.yml")):
            check_yml_file(yml, result)

    # 2. Clausewitz brace balance
    for sub in sorted(BRACE_CHECK_DIRS):
        d = MOD_DIR / sub
        if not d.exists():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in CLAUSEWITZ_EXTS:
                check_braces(p, result)

    # 3. _manpower.txt invariant
    manpower = MOD_DIR / "common" / "ideas" / "_manpower.txt"
    if manpower.exists():
        check_manpower_file(manpower, result)

    # 4. custom_cost_text + _blocked check
    dec_dir = MOD_DIR / "common" / "decisions"
    if dec_dir.exists():
        loc_keys = load_all_loc_keys()
        for p in sorted(dec_dir.glob("*.txt")):
            check_custom_cost_text(p, loc_keys, result)

    # 5. Indexed BMP headers
    map_dir = MOD_DIR / "map"
    if map_dir.exists():
        for bmp_name in sorted(INDEXED_BMPS):
            bmp = map_dir / bmp_name
            if bmp.exists():
                check_indexed_bmp(bmp, result)
        for txt_name in ("buildings.txt", "definition.csv"):
            f = map_dir / txt_name
            if f.exists():
                check_no_trailing_blank_lines(f, result)

    # 6. Default generic focus tree
    check_default_focus_tree(result)

    # 7. replace_path sync
    check_replace_path_sync(result)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate My HOI4 Mod invariants.")
    parser.add_argument("--file", type=str, default=None, help="Validate a single file (fast mode for hooks).")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings too.")
    args = parser.parse_args()

    result = ValidationResult()
    if args.file:
        validate_single_file(Path(args.file), result)
    else:
        validate_all(result)

    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        for err in result.errors:
            print(f"[ERROR] {err['file']} ({err['check']}): {err['message']}")
        for warn in result.warnings:
            print(f"[WARN]  {warn['file']} ({warn['check']}): {warn['message']}")
        status = "PASS" if not result.errors else "FAIL"
        print(
            f"\n[{status}] Checked {result.checked_files} file(s): "
            f"{len(result.errors)} error(s), {len(result.warnings)} warning(s)."
        )

    if result.errors:
        return 1
    if args.strict and result.warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
