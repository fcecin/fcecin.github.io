#!/usr/bin/env bash
# run.sh DIR: clones logos-delivery into the new directory DIR, adds the test of this note, and runs it.
# RUN=1 in front of the command keeps an existing DIR and only runs the test again.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
commit=bf27daa9acf6790afe204027ec75d60adea8b93b
file=tests/test_address_order.nim

if [ "${RUN:-0}" != 1 ]; then
  git clone https://github.com/logos-messaging/logos-delivery "$1"
  git -C "$1" checkout "$commit"
fi
cd "$1"
cp "$here/test_address_order.nim" "$file"

make POSTGRES=1 test "$file" | sed 's/\x1b\[[0-9;]*m//g' | grep -aoE 'UPDATE .*|\[Summary\] .*'
