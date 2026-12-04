#!/bin/bash
# run.sh PROBE.cpp DIR COMMIT...: compile PROBE.cpp against the headers of logkv at each COMMIT, run it, and
# print its lines. DIR must be a new empty directory. The script clones https://github.com/fcecin/logkv into
# DIR and builds the crc32c library with the build script of logkv. Each line of the probe that starts with a
# word in capitals and "|" gets the commit as its second field. After each run, the line
# END|commit|exit status|first error line ends the output of that commit.
# CXXFLAGS adds compiler flags, for example CXXFLAGS="-fsanitize=address". PROBE_ARGS gives the probe arguments.
set -e
probe=$(realpath "$1"); dir=$2; shift 2
mkdir -p "$dir"; cd "$dir"
[ -d logkv ] || git clone -q https://github.com/fcecin/logkv logkv
(cd logkv && git checkout -q main && ./build.sh >/dev/null 2>&1)
lib=$(find "$PWD/logkv/build/release" -name libcrc32c.a | head -n 1)
crcinc="$PWD/logkv/build/release/_deps/crc32c-src/include"
for c in "$@"; do
  rm -rf "inc-$c"; mkdir "inc-$c"
  (cd logkv && git archive "$c" include) | tar -x -C "inc-$c"
  g++ -std=c++20 -O1 -g $CXXFLAGS -I "inc-$c/include" -I "$crcinc" -o "probe-$c" "$probe" "$lib" -pthread
  rm -rf "data-$c"; mkdir "data-$c"
  set +e
  (cd "data-$c" && "../probe-$c" $PROBE_ARGS > ../out-$c.txt 2>&1)
  status=$?
  set -e
  sed -n "s/^\([A-Z]*\)|/\1|$c|/p" "out-$c.txt"
  err=$(grep -m 1 -E "ERROR: AddressSanitizer: [a-z-]+|terminate called|^logkv:" "out-$c.txt" | sed 's/ on address.*//; s/^==[0-9]*==//')
  echo "END|$c|exit $status|${err:-no error}"
done
