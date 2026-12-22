#!/usr/bin/env bash
# run.sh DIR: clones logos-delivery into the new directory DIR, and runs one test of it three times.
# RUN=1 in front of the command keeps an existing DIR and only runs the test again.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
commit=353432d5c992d6bfbaf067610a96e0aadb25bce9
file=tests/waku_kademlia/test_node_advertising.nim
name="the self record of a mix node lists no mix key"

if [ "${RUN:-0}" != 1 ]; then
  git clone https://github.com/logos-messaging/logos-delivery "$1"
  git -C "$1" checkout "$commit"
fi
cd "$1"

# run CASE WAIT: one run of the test, with the lines that show the record and the result.
run() {
  SELF_RECORD_WAIT_MS=$2 make POSTGRES=1 test "$file" "$name" 2>&1 |
    sed 's/\x1b\[[0-9;]*m//g' |
    grep -aE '^SELF_RECORD|^\[Summary\]|Check failed' |
    sed -E "s#^ *(/.*/)?#CASE $1 #" || true
}

git checkout -q -- "$file"
run original 0
git apply "$here/wait-before-the-check.patch"
run no-wait 0
run wait-1000-ms 1000
