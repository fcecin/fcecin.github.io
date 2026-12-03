{.used.}

## A measurement for a note. It asserts nothing, and it prints one line for each case.
##
## Each case makes `connectPeer` fail for a cause that the node itself creates. Then it
## prints the count of failed connects that the peer manager has for the peer.

import std/sequtils
import results, testutils/unittests, chronos, chronos/transports/stream
import libp2p/[switch, multiaddress, peerid, connmanager]
import
  logos_delivery/waku/
    [node/delivery_dialer, node/peer_manager/peer_manager, waku_node, waku_core],
  ./testlib/common,
  ./testlib/testasync,
  ./testlib/wakucore,
  ./testlib/wakunode

suite "Note: connectPeer and failures that the node causes (measurement, no assertion)":
  var held {.threadvar.}: seq[StreamTransport]

  proc hold(listener: StreamServer, client: StreamTransport) {.async: (raises: []).} =
    held.add(client)

  asyncTest "three causes":
    let loopback = parseIpAddress("127.0.0.1")
    let node = newTestWakuNode(generateSecp256k1Key(), loopback, quicEnabled = false)
    let server = newTestWakuNode(generateSecp256k1Key(), loopback, quicEnabled = false)
    await allFutures(node.start(), server.start())
    let pm = node.peerManager
    let silent = createStreamServer(initTAddress("127.0.0.1:0"), hold, {ReuseAddr})
    silent.start()

    proc report(cause: string, peerId: PeerId, connected: bool) =
      let count = pm.switch.peerStore[NumberFailedConnBook][peerId]
      echo "COUNT|", cause, "|", connected, "|", count, "|", pm.canBeConnected(peerId)

    echo "COUNT-HEAD|cause|result of connectPeer|failed connects of the peer|" &
      "the node can dial the peer again now"

    # Cause 1. Each outgoing connection slot of the node is in use. The peer is a
    # node that runs and that accepts connections.
    block:
      let connManager = node.switch.connManager
      var slots: seq[ConnectionSlot]
      for _ in 0 ..< connManager.availableSlots(Direction.Out):
        slots.add(connManager.getOutgoingSlot().tryGet())
      let peer = server.peerInfo.toRemotePeerInfo()
      let connected = await pm.connectPeer(peer)
      report("no free outgoing connection slot", peer.peerId, connected)
      for slot in slots:
        slot.release()

    # Cause 2. The node aborts its dials while the connect waits for the peer.
    block:
      let peer = RemotePeerInfo.init(
        PeerId.init(generateSecp256k1Key()).tryGet(),
        @[
          MultiAddress.init("/ip4/127.0.0.1/tcp/" & $silent.localAddress().port).tryGet()
        ],
      )
      let connect = pm.connectPeer(peer)
      let waitUntil = Moment.now() + chronos.seconds(5)
      while held.len == 0 and Moment.now() < waitUntil:
        await sleepAsync(chronos.milliseconds(10))
      let aborted = Moment.now()
      node.switch.abortDials()
      let ended = await connect.withTimeout(chronos.seconds(5))
      # The limit of `connectPeer` is 10 s, so a connect that ends here ended at the abort.
      echo "COUNT-NOTE|the connect ended after the abort|",
        ended, "|milliseconds after the abort|", (Moment.now() - aborted).milliseconds
      report(
        "the node aborts the connect",
        peer.peerId,
        ended and connect.completed() and connect.read(),
      )

    # Cause 3. The node has no address of the peer.
    block:
      let peer = RemotePeerInfo.init(
        PeerId.init(generateSecp256k1Key()).tryGet(), newSeq[MultiAddress]()
      )
      let connected = await pm.connectPeer(peer)
      report("the node has no address of the peer", peer.peerId, connected)

    for client in held:
      await client.closeWait()
    silent.stop()
    await silent.closeWait()
    await allFutures(node.stop(), server.stop())
