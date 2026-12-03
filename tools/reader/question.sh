#!/usr/bin/env bash
# question.sh NOTE_DIR QUESTION_FILE OUT_PREFIX: ask one question two times, in two new sessions.
# OUT_PREFIX-without.txt is the answer of a reader with no page.
# OUT_PREFIX-with.txt is the answer of a reader that has the page of the note.
# Write a question that the note answers with a number or a fact, and do not name the note in it.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
prompt=$(mktemp)
trap 'rm -f "$prompt"' EXIT
{ cat "$2"; printf '\n\nIf you do not know, say what you would need to read to know, and give your best answer with its uncertainty.\n'; } > "$prompt"
"$here/ask.sh" "$prompt" "$3-without.txt"
{ cat "$2"; printf '\n\nUse this page, which you get as its HTML source. You cannot open its links.\n\nTHE PAGE:\n\n'; cat "$1/index.html"; } > "$prompt"
"$here/ask.sh" "$prompt" "$3-with.txt"
