#!/bin/sh
# Prints, for each saved version of the change, the code that exists only for the exceptions.
# Run it in a clone of https://github.com/fcecin/logos-delivery, with the file
# tests-of-the-exceptions.txt next to this script.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
names='LocalDialError|DialNotAttempted|checkOutgoingSlot|StreamDialError|dialPeerResult|countUntilEnd|givesNextAttemptToOtherPeer'
dialer=logos_delivery/waku/node/delivery_dialer.nim
versions="master:2b5c23b15123ed7041d47b5e9a0d960ef199407f v1:a73b1746890c64952dcd5fc4377d4a9e451d3df7 v2:87a333bfbfa184a0e71fb0baa302cbfb21e9e375 v3:0a5a1fbc98b180bfb0cb9c961818a130cda3ce0b v4:c7f0c011f91bd8f0f252897206d8e5aa06a58a9a v5:b3b905490ac28e5291a61f24e632ee11d6e1b6ca v6:c3038f70f44882dc77b294cc1620f0b53124dd46"
echo "VERSIONS-HEAD|version|commit|lines of delivery_dialer.nim|git blob of delivery_dialer.nim|source lines with a name of the exceptions|tests of the exceptions"
for v in $versions; do
  name=${v%%:*}
  commit=$(git rev-parse --verify --quiet "${v##*:}^{commit}" || true)
  if [ -z "$commit" ]; then
    git fetch --quiet origin "${v##*:}"
    commit=$(git rev-parse --verify "FETCH_HEAD^{commit}")
  fi
  lines=$(git show "$commit:$dialer" | wc -l)
  source=$( (git grep -n -E "$names" "$commit" -- logos_delivery || true) | wc -l)
  tests=0
  while IFS= read -r t; do
    if git grep -q -F "\"$t\"" "$commit" -- tests; then tests=$((tests + 1)); fi
  done < "$here/tests-of-the-exceptions.txt"
  blob=$(git rev-parse "$commit:$dialer" | cut -c1-8)
  echo "VERSIONS|$name|$(echo "$commit" | cut -c1-8)|$lines|$blob|$source|$tests"
done
