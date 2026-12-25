#!/usr/bin/env bash
set -euo pipefail

TARGET="all"
SKILL=""
FORCE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target|-t) TARGET="${2:-}"; shift 2 ;;
    --skill|-s)  SKILL="${2:-}"; shift 2 ;;
    --force|-f)  FORCE=1; shift ;;
    *) echo "Usage: $0 [--target all|codex|gemini] [--skill <name>] [--force]" >&2; exit 2 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_ROOT="$ROOT/skills"
[[ -d "$SKILLS_ROOT" ]] || { echo "skills directory not found: $SKILLS_ROOT" >&2; exit 1; }

if [[ -n "$SKILL" ]]; then
  [[ -d "$SKILLS_ROOT/$SKILL" ]] || { echo "Skill not found: $SKILL" >&2; exit 1; }
  DIRS=("$SKILLS_ROOT/$SKILL")
else
  DIRS=("$SKILLS_ROOT"/*/)
fi

DESTS=()
if [[ "$TARGET" == "all" || "$TARGET" == "codex" ]]; then
  DESTS+=("$HOME/.codex/skills")
fi
if [[ "$TARGET" == "all" || "$TARGET" == "gemini" ]]; then
  DESTS+=("$HOME/.gemini/config/skills")
fi
[[ ${#DESTS[@]} -gt 0 ]] || { echo "Invalid target: $TARGET" >&2; exit 2; }

for dest_root in "${DESTS[@]}"; do
  mkdir -p "$dest_root"
  for src in "${DIRS[@]}"; do
    src="${src%/}"
    name="$(basename "$src")"
    dest="$dest_root/$name"
    if [[ -e "$dest" ]]; then
      if [[ "$FORCE" -ne 1 ]]; then
        echo "SKIP (exists, use --force to overwrite): $dest"
        continue
      fi
      rm -rf "$dest"
    fi
    mkdir -p "$dest"
    (cd "$src" && find . -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name '*.pyo' -print0) | \
      while IFS= read -r -d '' rel; do
        mkdir -p "$dest/$(dirname "$rel")"
        cp "$src/$rel" "$dest/$rel"
      done
    echo "INSTALLED: $dest"
  done
done
