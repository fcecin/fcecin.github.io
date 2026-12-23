#!/usr/bin/env bash
# run.sh DIR [COMMIT] [WAIT]: clone CES into DIR, build COMMIT, and run peerlink_restart.sh with it.
# DIR must be a new directory. COMMIT is a commit of https://github.com/fcecin/ces (default: the
# commit of the note). WAIT is the time in seconds after each restart (default 300).
# The script prints the lines of peerlink_restart.sh. The build log is DIR/build.log.
# The build needs CMake 3.28, a C++20 compiler, Boost 1.83, CryptoPP and LuaJIT. The run needs curl.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dir="$1"; commit="${2:-5c9ba90970bb72e27be2cd3429448aeea4246c7e}"; wait_s="${3:-300}"
test ! -e "$dir"
mkdir -p "$dir"; cd "$dir"
git clone -q https://github.com/fcecin/ces ces
cd ces
git checkout -q "$commit"
echo "COMMIT|$(git rev-parse HEAD)"
./build.sh release > ../build.log 2>&1
cd ..
"$here/peerlink_restart.sh" ces/build/release/ces net "$wait_s"
