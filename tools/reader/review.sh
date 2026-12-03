#!/usr/bin/env bash
# review.sh NOTE_DIR OUT_FILE: give the page of one note to a reader with no context.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
prompt=$(mktemp)
trap 'rm -f "$prompt"' EXIT
cat "$here/review.txt" "$1/index.html" > "$prompt"
"$here/ask.sh" "$prompt" "$2"
