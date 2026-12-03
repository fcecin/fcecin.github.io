#!/usr/bin/env bash
# run.sh [RUN...]: each prompt of the transfer test in one new session for each RUN. With no
# RUN, the runs are 1 and 2. It needs READER_CMD, as tools/reader/ask.sh of this repository says.
# The answers go to the directory "answers", and the two score tables are written again.
set -euo pipefail
cd "$(dirname "$0")"
python3 make-prompts.py
[ $# -gt 0 ] || set -- 1 2
for run in "$@"; do
  for name in review-without review-with triage-without triage-with setup-without setup-with; do
    ../../../tools/reader/ask.sh "$name.prompt" "answers/$name-$run.txt"
  done
done
python3 score.py key.json answers > score.table.txt
python3 score.py key2.json answers > score2.table.txt
