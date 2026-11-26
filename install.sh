#!/usr/bin/env bash
# Install the flow skill for Claude Code and/or Codex.
#
#   ./install.sh            copy into both Claude Code and Codex
#   ./install.sh --claude   Claude Code only
#   ./install.sh --codex    Codex only
#   ./install.sh --link     symlink instead of copy (edits in this folder go live everywhere)
#
# Override the targets with CLAUDE_SKILLS_DIR / CODEX_SKILLS_DIR if your setup differs.
# Your own field-notes.md is kept when you reinstall or update.
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)/flow"
CLAUDE_DIR="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
CODEX_DIR="${CODEX_SKILLS_DIR:-$HOME/.agents/skills}"
MODE=copy
TARGETS=()

for arg in "$@"; do
  case "$arg" in
    --claude) TARGETS+=("$CLAUDE_DIR") ;;
    --codex)  TARGETS+=("$CODEX_DIR") ;;
    --link)   MODE=link ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done
[ ${#TARGETS[@]} -eq 0 ] && TARGETS=("$CLAUDE_DIR" "$CODEX_DIR")

command -v python3 >/dev/null || echo "warning: python3 not found; the humanizer step needs it" >&2

for dir in "${TARGETS[@]}"; do
  dest="$dir/flow"
  mkdir -p "$dir"

  if [ -L "$dest" ] && [ "$(cd "$dest" && pwd -P)" = "$(cd "$SRC" && pwd -P)" ]; then
    echo "already linked: $dest"
    continue
  fi

  if [ "$MODE" = link ]; then
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      # never delete an existing install; back it up outside the skills folder,
      # or the tool would load the backup as a second "flow" skill
      backup="$HOME/.flow-skill-backups/$(basename "$(dirname "$dir")")-$(date +%Y%m%d-%H%M%S)"
      mkdir -p "$(dirname "$backup")"
      mv "$dest" "$backup"
      echo "moved old install to $backup"
    fi
    ln -s "$SRC" "$dest"
    echo "linked: $dest -> $SRC"
    continue
  fi

  notes=""
  if [ -f "$dest/field-notes.md" ]; then
    notes="$(mktemp)"
    cp "$dest/field-notes.md" "$notes"
  fi
  # words the user put under "keep" in flow-slop.json must survive an update
  slop_old=""
  if [ -f "$dest/flow-slop.json" ]; then
    slop_old="$(mktemp)"
    cp "$dest/flow-slop.json" "$slop_old"
  fi
  [ -L "$dest" ] && rm "$dest"        # a link to somewhere else: replace with a real copy
  mkdir -p "$dest"
  cp -R "$SRC/." "$dest/"
  if [ -n "$slop_old" ]; then
    python3 - "$slop_old" "$dest/flow-slop.json" <<'PY' || echo "warning: could not merge your keep list; check $slop_old" >&2
import json, sys
old_path, new_path = sys.argv[1], sys.argv[2]
with open(old_path, encoding="utf-8") as fh:
    old = json.load(fh)
with open(new_path, encoding="utf-8") as fh:
    new = json.load(fh)
new["keep"] = list(dict.fromkeys(new.get("keep", []) + old.get("keep", [])))
with open(new_path, "w", encoding="utf-8") as fh:
    json.dump(new, fh, indent=1, ensure_ascii=False)
    fh.write("\n")
PY
  fi
  if [ -n "$notes" ]; then
    mv "$notes" "$dest/field-notes.md"
    echo "installed: $dest (kept your field-notes.md)"
  else
    echo "installed: $dest"
  fi
done

echo
echo "Done. Start a new Claude Code or Codex session, then use /flow (Claude Code) or \$flow (Codex)."
