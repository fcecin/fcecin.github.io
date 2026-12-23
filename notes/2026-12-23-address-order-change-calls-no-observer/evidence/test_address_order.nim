{.used.}

## Which changes of the announced addresses does an observer of `peerInfo` get?
## The test prints one line for each update. `run.sh` of this note runs it.

import std/[net, sequtils, strformat]
import testutils/unittests, chronos, results
import libp2p/[multiaddress, peerinfo, switch]
import logos_delivery/waku/node/waku_node
import ./testlib/[wakucore, wakunode]

const
  A = "/ip4/1.2.3.4/tcp/4001"
  B = "/ip4/5.6.7.8/tcp/4001"
  C = "/ip4/9.10.11.12/tcp/4001"

const Updates = [
  ("A and B are new", @[A, B]),
  ("no change", @[A, B]),
  ("only the order changes", @[B, A]),
  ("C is new", @[C, B, A]),
  ("only the order changes again", @[A, B, C]),
]

proc names(addrs: seq[MultiAddress]): string =
  ## The names of the test addresses in the list, in the order of the list.
  for address in addrs:
    if $address == A:
      result.add("A")
    elif $address == B:
      result.add("B")
    elif $address == C:
      result.add("C")

suite "The order of the announced addresses":
  asyncTest "which updates reach an observer":
    let node = newTestWakuNode(
      generateSecp256k1Key(), parseIpAddress("127.0.0.1"), Port(0), quicEnabled = false
    )
    await node.start()

    # The mapper adds the test addresses at the end of the list.
    var extra: seq[MultiAddress]
    let peerInfo = node.switch.peerInfo
    peerInfo.addressMappers.add(
      proc(
          addrs: seq[MultiAddress]
      ): Future[seq[MultiAddress]] {.async: (raises: [CancelledError]), gcsafe.} =
        return addrs & extra
    )
    var calls = 0
    peerInfo.addObserver(
      proc(p: PeerInfo) {.gcsafe, raises: [].} =
        inc calls
    )

    for (update, addrs) in Updates:
      extra = addrs.mapIt(MultiAddress.init(it).tryGet())
      calls = 0
      await peerInfo.update()
      check peerInfo.addrs.names() == extra.names()
      echo &"UPDATE {update} | list {peerInfo.addrs.names()}" &
        &" | copy of the node {node.announcedAddresses.names()} | calls {calls}"

    await node.stop()
