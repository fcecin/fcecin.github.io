#!/bin/bash
# run.sh DIR COMMIT...: replay the crash states of a flush(true) and a save() with the logkv headers of each
# COMMIT. DIR must be a new empty directory. The script clones https://github.com/fcecin/logkv into DIR, builds the
# crc32c library with the build script of logkv, compiles probe.cpp and loader.cpp against the headers of each
# commit, and runs replay.py (it needs strace and Linux). It prints the lines of replay.py: OPS (the metadata
# operations of the save), SYNCED (how many of them a directory fsync makes durable), LOST (each crash state that
# loses the entry, with the loader output) and STATES (the states that lose it, of all the states).
set -e
here=$(dirname "$(realpath "$0")"); dir=$1; shift
mkdir -p "$dir"; cd "$dir"
[ -d logkv ] || git clone -q https://github.com/fcecin/logkv logkv
(cd logkv && git checkout -q main && ./build.sh >/dev/null 2>&1)
lib=$(find "$PWD/logkv/build/release" -name libcrc32c.a | head -n 1)
crcinc="$PWD/logkv/build/release/_deps/crc32c-src/include"
for c in "$@"; do
  rm -rf "inc-$c" "w-$c"; mkdir "inc-$c" "w-$c"
  (cd logkv && git archive "$c" include) | tar -x -C "inc-$c"
  for f in probe loader; do
    g++ -std=c++20 -O1 -I "inc-$c/include" -I "$crcinc" -o "$f-$c" "$here/$f.cpp" "$lib" -pthread
  done
  (cd "w-$c" && python3 "$here/replay.py" "../probe-$c" "../loader-$c" "$c")
done
