#!/usr/bin/env bash
# Render every deck listed in WORK_DIR/decks.tsv (or only the keys given).
#
# Usage (from the repo root):
#   pipeline/scripts/render_all.sh [WORK_DIR] [KEY ...]
#   pipeline/scripts/render_all.sh pipeline/work            # all decks not rendered yet
#   pipeline/scripts/render_all.sh pipeline/work L9-4 L9-5  # just these (re-rendered)
#   FORCE=1 pipeline/scripts/render_all.sh pipeline/work    # re-render everything
#
# A deck counts as rendered when WORK_DIR/img/KEY/sheet-00.jpg exists.
set -euo pipefail
work="${1:-pipeline/work}"; shift || true
here="$(cd "$(dirname "$0")" && pwd)"
tsv="$work/decks.tsv"
[ -f "$tsv" ] || { echo "missing $tsv: run pipeline/scripts/make_deck_list.py first" >&2; exit 1; }

want=" $* "
fail=0
while IFS=$'\t' read -r key pdf; do
  [ -z "$key" ] && continue
  case "$key" in \#*) continue;; esac
  if [ $# -gt 0 ]; then
    [[ "$want" == *" $key "* ]] || continue
  elif [ -z "${FORCE:-}" ] && [ -f "$work/img/$key/sheet-00.jpg" ]; then
    continue
  fi
  "$here/render.sh" "$pdf" "$key" "$work" || { echo "FAILED: $key ($pdf)" >&2; fail=1; }
done < "$tsv"
exit $fail
