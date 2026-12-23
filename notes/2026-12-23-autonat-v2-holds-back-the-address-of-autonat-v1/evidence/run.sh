#!/usr/bin/env bash
# run.sh DIR: clones logos-delivery into the new directory DIR, adds the test of this note, and runs it.
# RUN=1 in front of the command keeps an existing DIR and only runs the test again.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
commit=bf27daa9acf6790afe204027ec75d60adea8b93b
file=tests/test_address_held_back.nim

if [ "${RUN:-0}" != 1 ]; then
  git clone https://github.com/logos-messaging/logos-delivery "$1"
  git -C "$1" checkout "$commit"
fi
cd "$1"
cp "$here/test_address_held_back.nim" "$file"

# This command builds the program. The test does nothing without ADDRESS_RUN.
make POSTGRES=1 test "$file"

# The run has a network of its own, with four nodes that have a private address.
# For each node, the rules are its router. They send the public address to the node.
# The peers of the node see each connection of the node as from that public address.
ADDRESS_RUN=1 unshare -rn bash -c '
  set -e
  ip link set lo up
  nft add table ip nat
  nft "add chain ip nat output { type nat hook output priority -100; }"
  nft "add chain ip nat postrouting { type nat hook postrouting priority 100; }"
  for n in 1 2 3 4; do
    ip addr add 10.0.$n.2/32 dev lo
    ip route add local 1.2.$n.0/24 dev lo src 10.0.$n.2
    nft "add rule ip nat output ip daddr 1.2.$n.100 tcp dport 4001 dnat to 10.0.$n.2:4001"
    nft "add rule ip nat postrouting ip saddr 10.0.$n.2 snat to 1.2.$n.100"
  done
  exec "$0"' "build/$file.bin" |
  sed 's/\x1b\[[0-9;]*m//g' | grep -aoE '(BEFORE|STARTED|AFTER|LATER) .*|\[Summary\] .*' | sort -s -k 2,2

# The number of Nim files of logos-delivery that name a module or a type of AutoNAT v2.
echo "FILES with-autonatv2=$(git grep -il autonatv2 "$commit" -- '*.nim' | wc -l)"
