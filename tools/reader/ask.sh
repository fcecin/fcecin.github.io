#!/usr/bin/env bash
# ask.sh PROMPT_FILE OUT_FILE: one new reader session that has no knowledge of the work.
#
# READER_CMD is the command of the session. It reads the prompt on standard input, and it
# writes its answer to standard output. Give it a command that starts a new session of a
# language model with no tools, no memory and no settings of this machine.
# The session runs in a new empty directory, so that it can read no file of the work.
set -euo pipefail
: "${READER_CMD:?set READER_CMD to the command of a reader session}"
prompt=$(realpath "$1")
out=$(realpath -m "$2")
dir=$(mktemp -d)
trap 'rmdir "$dir"' EXIT
cd "$dir"
timeout "${READER_TIMEOUT:-600}" bash -c "$READER_CMD" < "$prompt" > "$out"
