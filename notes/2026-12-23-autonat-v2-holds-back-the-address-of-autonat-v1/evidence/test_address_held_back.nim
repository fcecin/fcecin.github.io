{.used.}

## Prints the announced addresses of a node with AutoNAT v1, before and after a change.
## It also prints the answer of a peer that AutoNAT v1 asks at that time.
## Each node has a private address.
## A router sends its public address to that private address.

import std/[os, sequtils, strformat, strutils]
import chronos, results, testutils/unittests
import
  libp2p/[address_manager, builders, multiaddress, peerinfo, switch, wire],
  libp2p/crypto/crypto,
  libp2p/protocols/connectivity/autonat/client as autonat_v1_client,
  libp2p/protocols/connectivity/autonat/service as autonat_v1,
  libp2p/protocols/connectivity/autonat/types as autonat_v1_types,
  libp2p/protocols/connectivity/autonatv2/client as autonat_v2_client,
  libp2p/protocols/connectivity/autonatv2/service as autonat_v2,
  libp2p/services/reachabilityobservers
import ../logos_delivery/waku/discovery/autonat_service

type Change = enum
  ## What the test does with the node after `TestTime`.
  StartV2 = "start-autonat-v2"
  StartV2WithMapper = "start-autonat-v2-with-a-mapper"
  AddV2Peer = "connect-to-a-v2-peer"
  StopV2 = "stop-autonat-v2"

const
  ## AutoNAT v2 runs on these nodes from their start.
  HasV2 = {Change.AddV2Peer, Change.StopV2}
  ## The peers that serve only AutoNAT v1. Four of them agree on the public address.
  V1Peers = 4
  ## The test looks for the public address during this time after the report.
  TestTime = chronos.seconds(6)
  ## The test looks for the public address during this time after the change.
  ChangeTime = chronos.seconds(20)
  ## AutoNAT v1 starts a check each 30 s, so two more are complete after this time.
  NextChecksTime = chronos.seconds(63)

proc address(text: string): MultiAddress =
  return MultiAddress.init(text).get()

proc newSwitch(listen: MultiAddress, servesV2 = false): Switch =
  let builder = SwitchBuilder
    .new()
    .withRng(newRng())
    .withAddress(listen)
    .withTcpTransport()
    .withMplex()
    .withNoise()
    .withAutonat()
  if servesV2:
    return builder.withAutonatV2Server().build()
  return builder.build()

proc newAutonatV2(node: Switch): AutonatV2Service =
  let
    client = AutonatV2Client.new(newRng())
    config = AutonatV2ServiceConfig.new(enableDialableCandidates = true)
  node.mount(client)
  return AutonatV2Service.new(newRng(), client, config)

proc announced(peerInfo: PeerInfo): string =
  ## The list `peerInfo.addrs`. AutoNAT v1 sends this list in each request.
  return
    if peerInfo.addrs.len == 0:
      "empty"
    else:
      peerInfo.addrs.mapIt($it).join("+")

proc askWithV1(node, peer: Switch): Future[string] {.async.} =
  ## Asks one peer to dial the node, as the service of AutoNAT v1 does.
  try:
    discard await AutonatClient.new().dialMe(node, peer.peerInfo.peerId)
    return "reachable"
  except AutonatUnreachableError:
    return "not-reachable"

proc orNone(texts: seq[string]): string =
  return
    if texts.len == 0:
      "none"
    else:
      texts.join(",")

proc milliseconds(time: Duration): string =
  return &"{time.microseconds.float / 1000:.1f}"

proc report(network: int, change: Change) {.async.} =
  let
    node = newSwitch(address(&"/ip4/10.0.{network}.2/tcp/4001"))
    public = address(&"/ip4/1.2.{network}.100/tcp/4001")
    v1 = getAutonatService(newRng())
    v2 = node.newAutonatV2()
    reported = newFuture[void]("reported")
    hasPublic = newFuture[void]("hasPublic")
  var
    reportTime, addressTime: Moment
    lastV1Result = NetworkReachability.Unknown
    v1Reports, lists: seq[string]

  proc onReachability(
      reachability: NetworkReachability,
      confidence: Opt[float],
      dialBackAddr: Opt[MultiAddress],
  ) {.async: (raises: [CancelledError]).} =
    v1Reports.add($reachability)
    if reachability != NetworkReachability.Unknown:
      lastV1Result = reachability
    if reachability == NetworkReachability.Reachable and not reported.finished():
      reportTime = Moment.now()
      reported.complete()

  proc onPeerInfo(peerInfo: PeerInfo) {.gcsafe, raises: [].} =
    lists.add(peerInfo.announced())
    if public in peerInfo.addrs and not hasPublic.finished():
      addressTime = Moment.now()
      hasPublic.complete()

  proc keepAddressOfV1(
      addrs: seq[MultiAddress]
  ): Future[seq[MultiAddress]] {.async: (raises: [CancelledError]).} =
    ## This mapper gives the same address as the mapper of AutoNAT v1.
    ## It does this while the last result of AutoNAT v1 is `Reachable`.
    ## A result that is `Unknown` does not count.
    if lastV1Result != NetworkReachability.Reachable:
      return addrs
    return addrs.mapIt(
      if it.isPublicMA():
        it
      else:
        node.addressManager.externalAddrFor(it)
    )

  if change == Change.StartV2WithMapper:
    # The source `Listen` is not a guess.
    # The service of AutoNAT v1 adds its own mapper later, when the node starts.
    node.addressManager.addMapper(keepAddressOfV1, AddrSource.Listen)
  node.services.add(v1)
  check v1.reachabilityObservers.add(onReachability)
  if change in HasV2:
    node.services.add(v2)
  node.peerInfo.addObserver(onPeerInfo)

  var peers: seq[Switch]
  for i in 1 .. V1Peers:
    peers.add(newSwitch(address(&"/ip4/1.2.{network}.{i}/tcp/4001")))
  let v2Peer = newSwitch(address(&"/ip4/1.2.{network}.50/tcp/4001"), servesV2 = true)
  await allFutures((@[node, v2Peer] & peers).mapIt(it.start()))
  for peer in peers:
    await node.connect(peer.peerInfo.peerId, peer.peerInfo.addrs)

  check await reported.withTimeout(chronos.seconds(60))
  var afterReport = "none"
  if await allFutures(hasPublic).withTimeout(TestTime):
    afterReport = milliseconds(addressTime - reportTime)
  # A new update does not wait for a new result.
  await node.peerInfo.update()
  let listBefore = node.peerInfo.announced()
  echo &"BEFORE {change} ms-after-the-report={afterReport} list={listBefore}",
    " answer=", await node.askWithV1(peers[0])

  let changeStart = Moment.now()
  var afterChange = "none"
  case change
  of Change.StartV2, Change.StartV2WithMapper:
    await v2.start(node)
    node.services.add(v2)
    echo &"STARTED {change} list={node.peerInfo.announced()}"
    await node.peerInfo.update()
  of Change.AddV2Peer:
    await node.connect(v2Peer.peerInfo.peerId, v2Peer.peerInfo.addrs)
  of Change.StopV2:
    await v2.stop(node)
    node.services.keepItIf(it != Service(v2))
  if change in HasV2 and await allFutures(hasPublic).withTimeout(ChangeTime):
    afterChange = milliseconds(addressTime - changeStart)
  let listAfter = node.peerInfo.announced()
  echo &"AFTER {change} ms-after-the-change={afterChange} list={listAfter}",
    " answer=", await node.askWithV1(peers[0])

  # The observers add each later report of AutoNAT v1, and each later list.
  v1Reports.setLen(0)
  lists.setLen(0)
  await sleepAsync(reportTime + NextChecksTime - Moment.now())
  echo &"LATER {change} v1-reports={v1Reports.orNone()} lists={lists.orNone()}"

  await allFutures((@[node, v2Peer] & peers).mapIt(it.stop()))

suite "The address that AutoNAT v1 found":
  asyncTest "print the announced addresses before and after a change":
    if getEnv("ADDRESS_RUN") != "1":
      skip()
      return
    var reports: seq[Future[void]]
    for change in Change:
      reports.add(report(change.ord + 1, change))
    await allFutures(reports)
    for done in reports:
      check done.completed()
