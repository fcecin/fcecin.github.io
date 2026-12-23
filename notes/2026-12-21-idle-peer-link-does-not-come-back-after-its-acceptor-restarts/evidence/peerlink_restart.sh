#!/usr/bin/env bash
# peerlink_restart.sh CES WORK [WAIT] [PORT] [SIGNAL]: two local CES servers with one /ces/peer/1 link.
# CES is the `ces` binary of a build. WORK is a directory that does not exist. WAIT is the time in
# seconds that the script waits after each restart (default 300). PORT is the first port on
# 127.0.0.1 (default 54910). SIGNAL is the signal that stops a server (default TERM). With KILL, a
# server has no time to tell its peer that it stops. Server `a` uses PORT (UDP), PORT+1 (UDP) and
# PORT+2 (TCP, its dashboard). Server `b` uses PORT+10, PORT+11 and PORT+12. The script needs curl.
#
# The script starts the two servers, which have each other as a peer, and waits for the link. The
# dialer is the server whose log line of the link has `outbound=true`. Then the script restarts
# the server that accepted the link, and then the server that dialed it. WAIT seconds after each
# restart, it reads three things:
#   - the number of `peer-link up` lines in the log of the new process, and the number of new
#     such lines in the log of the process that stayed,
#   - the time from the `ces start` line to the first `peer-link up` line of the new process,
#   - the state of the link that the dashboard of each server gives for its peer (`rpcLink`).
#
# Output lines:
#   VERSION|the version that the servers log
#   SIGNAL|the signal that stops a server
#   ROLES|the server that dials|the server that accepts
#   PEERLINK|case|WAIT|lines of the new process|new lines of the other process|seconds from the
#            start of the new process to its first line|rpcLink of the new process|rpcLink of the
#            other process
set -euo pipefail
CES="$(readlink -f "$1")"; WORK="$2"; WAIT="${3:-300}"; PORT="${4:-54910}"; SIGNAL="${5:-TERM}"
test -x "$CES"
test ! -e "$WORK"
mkdir -p "$WORK"
WORK="$(readlink -f "$WORK")"
BIN="$(dirname "$CES")"
export LD_LIBRARY_PATH="$BIN:$BIN/_deps/crc32c-build:$BIN/_deps/randomx-build:${LD_LIBRARY_PATH:-}"
declare -A UDP=( [a]=$PORT [b]=$((PORT + 10)) )

keypair() { "$CES" --genkeypair | awk '/Private Key:/{p=$3} /Public Key:/{q=$3} END{print p, q}'; }
read -r PRIV_A PUB_A <<<"$(keypair)"
read -r PRIV_B PUB_B <<<"$(keypair)"

conf() {  # name, private key, public key of the peer, name of the peer
  mkdir -p "$WORK/$1/data"
  cat > "$WORK/$1/server.toml" <<EOF
log_level = "info"
data_dir = "$WORK/$1/data"
port = ${UDP[$1]}
server_key = "$2"
server_name = "127.0.0.1:${UDP[$1]}"
min_difficulty = 1
pow_delay = 0
no_pow_engine = true
threads = 1
min_accounts = 100
max_accounts = 100000
min_assets = 100
max_assets = 100000
peer_target = 0
peer_miner_interval = 2
rpc_port = $((${UDP[$1]} + 1))
web_port = $((${UDP[$1]} + 2))
web_bind = "127.0.0.1"

[cesplex_mounts]
"/ces/peer/1" = "builtin:peer"

[[peers]]
key = "$3"
address = "127.0.0.1:${UDP[$4]}"
EOF
  cat > "$WORK/$1/data/peerdata.toml" <<EOF
[[peers]]
key = "$3"
address = "127.0.0.1:${UDP[$4]}"
reachable = true
verified = true
outbound = true
EOF
}
conf a "$PRIV_A" "$PUB_B" b
conf b "$PRIV_B" "$PUB_A" a

declare -A PID RUN
start() {  # name
  RUN[$1]=$(( ${RUN[$1]:-0} + 1 ))
  ( cd "$WORK/$1" && exec "$CES" --config server.toml > "$WORK/$1/run${RUN[$1]}.log" 2>&1 ) &
  PID[$1]=$!
}
stop() {  # name
  kill -"$SIGNAL" "${PID[$1]}"
  wait "${PID[$1]}" 2>/dev/null || true
}
plain() { sed 's/\x1b\[[0-9;]*m//g' "$WORK/$1/run${RUN[$1]}.log"; }
ups() { plain "$1" | grep -c 'peer-link up' || true; }
# The seconds from the `ces start` line to the first `peer-link up` line of the current process.
first_up() {  # name
  plain "$1" | awk '
    function secs(t,  p) { split(t, p, ":"); return p[1] * 3600 + p[2] * 60 + p[3] }
    / ces start / && !s { s = secs($3) }
    /peer-link up/ && !u { u = secs($3) }
    END { if (!u) print "none"; else { d = u - s; if (d < 0) d += 86400; printf "%.1f\n", d } }'
}
# The state of the link that the dashboard of a server gives for its one peer.
rpclink() {  # name
  curl -s --max-time 5 "http://127.0.0.1:$((${UDP[$1]} + 2))/api/peers" \
    | grep -oE '"rpcLink":"[a-z]+"' | cut -d'"' -f4 || echo "no-answer"
}
wait_first() {  # name, seconds
  for _ in $(seq 1 "$2"); do
    [ "$(ups "$1")" -ge 1 ] && return 0
    sleep 1
  done
  return 1
}
cleanup() { for n in a b; do kill -TERM "${PID[$n]:-0}" 2>/dev/null || true; done; wait 2>/dev/null || true; }
trap cleanup EXIT

start a; start b
wait_first a 90 && wait_first b 90 || { echo "ERROR|the first link did not come up"; exit 1; }
if plain a | grep 'peer-link up' | grep -q 'outbound=true'; then DIALER=a; ACCEPTOR=b; else DIALER=b; ACCEPTOR=a; fi
plain "$DIALER" | grep 'peer-link up' | grep -q 'outbound=true'
plain "$ACCEPTOR" | grep 'peer-link up' | grep -q 'outbound=false'
echo "VERSION|$(plain a | grep -oE 'version=[0-9a-f]+' | head -n 1 | cut -d= -f2)"
echo "SIGNAL|$SIGNAL"
echo "ROLES|$DIALER|$ACCEPTOR"
echo "PEERLINK|first-link|0|$(ups "$DIALER")|$(ups "$ACCEPTOR")|$(first_up "$DIALER")|$(rpclink "$DIALER")|$(rpclink "$ACCEPTOR")"

# Case 1: the server that accepted the link restarts. The process of the dialer stays.
BEFORE=$(ups "$DIALER")
stop "$ACCEPTOR"; start "$ACCEPTOR"
sleep "$WAIT"
echo "PEERLINK|acceptor-restarts|$WAIT|$(ups "$ACCEPTOR")|$(( $(ups "$DIALER") - BEFORE ))|$(first_up "$ACCEPTOR")|$(rpclink "$ACCEPTOR")|$(rpclink "$DIALER")"

# A new process of the dialer makes a new link before case 2.
stop "$DIALER"; start "$DIALER"
wait_first "$DIALER" 90 || { echo "ERROR|the link did not come up before case 2"; exit 1; }
sleep 5

# Case 2: the server that dialed the link restarts. The process of the acceptor stays.
BEFORE=$(ups "$ACCEPTOR")
stop "$DIALER"; start "$DIALER"
sleep "$WAIT"
echo "PEERLINK|dialer-restarts|$WAIT|$(ups "$DIALER")|$(( $(ups "$ACCEPTOR") - BEFORE ))|$(first_up "$DIALER")|$(rpclink "$DIALER")|$(rpclink "$ACCEPTOR")"
