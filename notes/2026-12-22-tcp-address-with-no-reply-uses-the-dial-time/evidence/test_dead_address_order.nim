{.used.}

## Prints what a peer does when a node announces one dead address and one good address.
## An address mapper of the node adds the dead address, and Identify gives the list to the peer.

import std/os
import chronos, results, testutils/unittests
import libp2p/[address_manager, multiaddress, peerid, peerstore, switch]
import
  ../logos_delivery/waku/node/[peer_manager, waku_node], ./testlib/[wakucore, wakunode]

const
  ## The interface with this network drops each packet, so a dial gets no reply.
  Silent = "/ip4/10.99.0.2/tcp/4001"
  ## No program listens here, so the kernel refuses a dial.
  Refusing = "/ip4/127.0.0.1/tcp/1"

type Dial = enum
  ConnectPeer = "connectPeer"
  SwitchConnect = "switch.connect"

proc newNode(): WakuNode =
  return newTestWakuNode(
    generateSecp256k1Key(), parseIpAddress("127.0.0.1"), quicEnabled = false
  )

proc dialAgain(name, dead: string, deadFirst: bool, dial: Dial) {.async.} =
  let deadAddress = MultiAddress.init(dead).get()
  let (node, peer) = (newNode(), newNode())
  await allFutures(node.start(), peer.start())

  let mapper = proc(
      addrs: seq[MultiAddress]
  ): Future[seq[MultiAddress]] {.gcsafe, async: (raises: [CancelledError]).} =
    if deadFirst:
      return @[deadAddress] & addrs
    return addrs & @[deadAddress]
  node.switch.addressManager.addMapper(mapper, AddrSource.Listen)
  await node.switch.peerInfo.update()

  # The node opens the connection, so the peer has not dialed the node before.
  let nodeId = node.peerId()
  await node.switch.connect(peer.peerId(), peer.announcedAddresses)
  while peer.switch.peerStore[AddressBook][nodeId].len < 2:
    await sleepAsync(chronos.milliseconds(10))
  let known = peer.switch.peerStore[AddressBook][nodeId]
  await node.switch.disconnect(peer.peerId())
  while peer.switch.isConnected(nodeId) or node.switch.isConnected(peer.peerId()):
    await sleepAsync(chronos.milliseconds(10))

  let start = Moment.now()
  var connected = false
  case dial
  of ConnectPeer:
    connected = await peer.peerManager.connectPeer(peer.peerManager.getPeer(nodeId))
  of SwitchConnect:
    try:
      await peer.switch.connect(nodeId, known)
      connected = true
    except DialFailedError:
      discard
  echo "DIAL call=",
    dial,
    " dead=",
    name,
    " place=",
    if deadFirst: "first" else: "last",
    " same-order-at-the-peer=",
    known == node.switch.peerInfo.addrs,
    " connected=",
    connected,
    " ms=",
    (Moment.now() - start).milliseconds
  await allFutures(node.stop(), peer.stop())

suite "Dead address order":
  asyncTest "print each dial":
    if getEnv("DEAD_ADDRESS_RUN") != "1":
      skip()
      return
    var dials: seq[Future[void]]
    for dial in Dial:
      for deadFirst in [false, true]:
        dials.add(dialAgain("no-reply", Silent, deadFirst, dial))
        dials.add(dialAgain("refused", Refusing, deadFirst, dial))
    await allFutures(dials)
    for dial in dials:
      check dial.completed()
