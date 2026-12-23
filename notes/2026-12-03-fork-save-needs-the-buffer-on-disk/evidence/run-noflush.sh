#!/usr/bin/env bash
# run-noflush.sh DIR [COMMIT]: run the two probes of this note with the headers of logkv at COMMIT, and again with a
# copy of these headers whose save() writes no buffered event before the fork. DIR is the directory of run.sh, or a
# new one. The two probes, probe-forkbuffer.cpp and probe-forkbuffer-end.cpp, are next to this script.
#
# Output lines, for each probe and each copy of the headers:
#   NOFLUSH|COMMIT|as it is, or no write before the fork|what the parent does after the save|exit status of the child|
#          update before the save|buffered update|files before the load
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dir="$1"; commit="${2:-2728836153092e653edd1f94845adbfa6e35a7be}"
mkdir -p "$dir"; cd "$dir"
[ -d logkv ] || git clone -q https://github.com/fcecin/logkv logkv
git -C logkv checkout -q main
[ -d logkv/build/release ] || (cd logkv && ./build.sh release > ../build.log 2>&1)
lib="$(find "$PWD/logkv/build/release" -name libcrc32c.a | head -n 1)"
crc="$PWD/logkv/build/release/_deps/crc32c-src/include"
short="$(git -C logkv rev-parse --short=7 "$commit")"
for copy in as-it-is no-write; do
  rm -rf "inc-$copy" "data-$copy"
  mkdir -p "inc-$copy" "data-$copy/on" "data-$copy/end"
  git -C logkv archive "$commit" include | tar -x -C "inc-$copy"
done
python3 - inc-no-write/include/logkv/store.h <<'PY'
import sys
path = sys.argv[1]
text = open(path, encoding='utf-8').read()
write = '    if (events_) {\n      flush(events_, true);\n    }\n    const uint64_t snapshotTime = time_ + 1;\n'
assert text.count(write) == 1, 'save() has another form at this commit'
open(path, 'w', encoding='utf-8').write(text.replace(write, '    const uint64_t snapshotTime = time_ + 1;\n'))
PY
for copy in as-it-is no-write; do
  name="as it is"; [ $copy = no-write ] && name="no write before the fork"
  for probe in "on|the parent goes on, and flushes|probe-forkbuffer" "end|the parent ends at once|probe-forkbuffer-end"; do
    IFS='|' read -r case after source <<<"$probe"
    g++ -std=c++20 -O1 -g -I "inc-$copy/include" -I "$crc" -o "$source-$copy" "$here/$source.cpp" "$lib" -pthread
    (cd "data-$copy/$case" && "../../$source-$copy") | awk -F'|' -v OFS='|' -v c="$short" -v n="$name" -v a="$after" '
      $1 == "FORKBUFFER" { print "NOFLUSH", c, n, a, $2, $3, $4, $6 }
      $1 == "FORKEND"    { print "NOFLUSH", c, n, a, $2, $3, $4, $5 }'
  done
done
