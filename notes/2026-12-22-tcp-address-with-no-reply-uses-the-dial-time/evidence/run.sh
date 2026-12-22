#!/usr/bin/env bash
# run.sh DIR: clones logos-delivery into the new directory DIR, adds the test of this note, and runs it.
# RUN=1 in front of the command keeps an existing DIR and only runs the test again.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
commit=353432d5c992d6bfbaf067610a96e0aadb25bce9
file=tests/test_dead_address_order.nim

if [ "${RUN:-0}" != 1 ]; then
  git clone https://github.com/logos-messaging/logos-delivery "$1"
  git -C "$1" checkout "$commit"
fi
cd "$1"
cp "$here/test_dead_address_order.nim" "$file"

# This command builds the program. The test does nothing without DEAD_ADDRESS_RUN.
make POSTGRES=1 test "$file"

# The run has a network of its own. Its interface d0 drops each packet.
DEAD_ADDRESS_RUN=1 unshare -rn bash -c '
  ip link set lo up
  ip link add d0 type dummy
  ip addr add 10.99.0.1/24 dev d0
  ip link set d0 up
  exec "$0"' "build/$file.bin" |
  sed 's/\x1b\[[0-9;]*m//g' | grep -aE '^DIAL|^\[Summary\]'
