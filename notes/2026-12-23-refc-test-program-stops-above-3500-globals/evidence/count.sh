#!/usr/bin/env bash
# count.sh DIR: clones logos-delivery into the new directory DIR, and counts the traced globals of its test programs with refc.
# It also makes small test files, counts their globals, and runs one program below the limit and one above it.
# RUN=1 in front of the command keeps an existing DIR and only counts again.
# JOBS=N compiles N programs at the same time (default 2). A test program of logos-delivery needs up to 4 GB of memory.
set -euo pipefail
commit=bf27daa9acf6790afe204027ec75d60adea8b93b

if [ "${RUN:-0}" != 1 ]; then
  git clone https://github.com/logos-messaging/logos-delivery "$1"
  git -C "$1" checkout "$commit"
  make -C "$1" build-deps >&2
fi
cd "$1"
nim=$(ls -d "$PWD"/nimbledeps/pkgs2/nim-*/bin/nim)
work=tests/count; out=build/count; rm -rf "$work" "$out"; mkdir -p "$work" "$out"

# The C code of a refc program has one call of `nimRegisterGlobalMarker` for each traced global.
# The flags are those of the test task of `logos_delivery.nimble`. CI turns `postgres` on only for `all_tests_waku`.
count() { # FILE
  local cache flags=(); cache=$out/$(basename "$1" .nim)
  [ "$1" != tests/all_tests_waku.nim ] || flags=(-d:postgres -d:nimDebugDlOpen)
  "$nim" c --compileOnly --mm:refc -d:chronicles_log_level=INFO -d:debug -d:disable_libbacktrace "${flags[@]}" \
    --verbosity:0 --hints:off --nimcache:"$cache" "$1" > "$cache.log" 2>&1 || { cat "$cache.log" >&2; return 1; }
  grep -aoh 'nimRegisterGlobalMarker(T' "$cache"/*.c | wc -l
  rm -rf "$cache"
}

# A test file with one suite. KIND is `suite` or `procSuite`, and TEST is `test` or `asyncTest`.
# Each test only prints a line.
make_file() { # NAME KIND TEST NUMBER
  { echo "{.used.}"; echo "import testutils/unittests, chronos"
    echo "$2 \"$1\":"
    for n in $(seq "$4"); do printf '  %s "%s %d":\n    echo "a test ran"\n' "$3" "$1" "$n"; done; } > "$work/$1.nim"
}

small() { # KIND TEST NUMBER
  local name=t_${1,,}_${2,,}_$3
  make_file "$name" "$@"
  echo "FILE kind=$1 test=$2 tests=$3 globals=$(count "$work/$name.nim")"
}

# A program with 1200 tests in twelve files. The first eleven files have 100 tests each in a `suite`.
# KIND is the suite of the last file.
program() { # KIND
  local name=program_${1,,} n globals status=0 ran message
  for n in {1..11}; do make_file "${name}_$n" suite test 100; done
  make_file "${name}_12" "$1" test 100
  for n in {1..12}; do echo "import ./${name}_$n"; done > "$work/$name.nim"
  globals=$(count "$work/$name.nim")
  "$nim" c --mm:refc --verbosity:0 --hints:off --nimcache:"$out/run_$name" --out:"$out/$name.bin" "$work/$name.nim" > "$out/run_$name.log" 2>&1
  "$out/$name.bin" > "$out/$name.txt" 2> "$out/$name.err" || status=$?
  ran=$(grep -c 'a test ran' "$out/$name.txt" || true); message=$(tr -d '\n' < "$out/$name.err")
  echo "PROGRAM last=$1 globals=$globals status=$status ran=$ran message=${message:-none}"
}

# One file can have only one `procSuite`.
two() {
  make_file t_two procSuite test 1
  sed -n '3,$p' "$work/t_two.nim" | sed 's/t_two/again/' > "$work/again.txt"
  cat "$work/again.txt" >> "$work/t_two.nim"
  "$nim" check --hints:off "$work/t_two.nim" > "$out/two.log" 2>&1 && { echo "TWO error=none"; return; }
  echo "TWO error=$(grep -a 'Error:' "$out/two.log" | head -1 | sed 's/.*Error: //; s/;.*//')"
}

bundle() { # PROGRAM
  echo "BUNDLE program=$1 globals=$(count "tests/$1.nim")"
}

export -f count make_file small program two bundle; export nim work out
{
  printf 'bundle %s\n' all_tests_waku_ext all_tests_waku all_tests_logos_delivery all_tests_app all_tests_common
  printf 'program %s\n' suite procSuite
  for kind in suite procSuite; do for test in test asyncTest; do printf "small $kind $test %s\n" 100 200; done; done
  echo two
} | xargs -P "${JOBS:-2}" -I{} bash -euo pipefail -c '{}' | tee /dev/stderr | sort
