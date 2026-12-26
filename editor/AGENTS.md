# `editor/` — HOI4 Mod Studio Rules

Load `.agent/skills/hoi4-mod-studio/SKILL.md` for full architecture details.

## Quality Gate (Mandatory After Changes)
Always run from `editor/`:
```bash
npm run check
```
This runs `tsc --noEmit && node --test tests/*.test.mjs && vite build`.

## Key Invariants
- **Localisation writes (`server/modIndex.js`):** Always write `.yml` files as **UTF-8 with BOM** (`\uFEFF`).
- **Path safety:** Route all mod filesystem access through `resolveModPath` traversal guards.
- **Windows launchers (`.bat` at repo root):** Keep **CRLF (`\r\n`)** line endings and ASCII messages inside `if (...)` blocks.
- **Security:** Keep Express bound to `127.0.0.1:3001` by default with localhost CORS restriction, and mask Git PATs in responses/logs.
