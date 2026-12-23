{.used.}

## Prints what `peerInfo.addrs` has when AutoNAT reports `Reachable`, and after that report.
## Each node has a private address. A router sends its public address to that private address.

import std/[os, sequtils, strformat]
import chronos, results, testutils/unittests
import
  libp2p/[builders, multiaddress, peerinfo, switch],
  libp2p/crypto/crypto,
  libp2p/protocols/connectivity/autonat/service as autonat_v1,
  libp2p/protocols/connectivity/autonatv2/client as autonat_v2_client,
  libp2p/protocols/connectivity/autonatv2/service as autonat_v2,
  libp2p/services/reachabilityobservers
import ../logos_delivery/waku/discovery/autonat_service

type
  Version = enum
    V1 = "v1"
    V2 = "v2"

  Handler = enum
    Returns = "returns"
    Waits = "waits"

const
  ## A handler that waits looks for the address during this time.
  HandlerTime = chronos.seconds(3)
  ## The test looks for the address during this time after the report.
  TestTime = chronos.seconds(6)

proc address(text: string): MultiAddress =
  return MultiAddress.init(text).get()

proc newSwitch(listen: MultiAddress): Switch =
  return SwitchBuilder
    .new()
    .withRng(newRng())
    .withAddress(listen)
    .withTcpTransport()
    .withMplex()
    .withNoise()
    .withAutonat()
    .withAutonatV2Server()
    .build()

proc addAutonat(node: Switch, version: Version): ReachabilityObservers =
  ## Adds the service to the node, and returns the list of its handlers.
  case version
  of V1:
    let service = getAutonatService(newRng())
    node.services.add(service)
    return service.reachabilityObservers
  of V2:
    let
      client = AutonatV2Client.new(newRng())
      config = AutonatV2ServiceConfig.new(enableDialableCandidates = true)
      service = AutonatV2Service.new(newRng(), client, config)
    node.mount(client)
    node.services.add(service)
    return service.reachabilityObservers

proc report(network: int, version: Version, peers: int, handler: Handler) {.async.} =
  let
    node = newSwitch(address(&"/ip4/10.0.{network}.2/tcp/4001"))
    public = address(&"/ip4/1.2.{network}.100/tcp/4001")
    observers = node.addAutonat(version)
    reported = newFuture[void]("reported")
    handled = newFuture[void]("handled")
    announced = newFuture[void]("announced")
  var reportTime, addressTime: Moment
  var atReport, seenByHandler = false

  proc hasPublic(): bool =
    return public in node.peerInfo.addrs

  proc onReachability(
      reachability: NetworkReachability,
      confidence: Opt[float],
      dialBackAddr: Opt[MultiAddress],
  ) {.async: (raises: [CancelledError]).} =
    if reachability != NetworkReachability.Reachable or reported.finished():
      return
    reportTime = Moment.now()
    atReport = hasPublic()
    reported.complete()
    if handler == Handler.Waits:
      while not hasPublic() and Moment.now() - reportTime < HandlerTime:
        await sleepAsync(chronos.milliseconds(1))
    seenByHandler = hasPublic()
    handled.complete()

  proc onPeerInfo(peerInfo: PeerInfo) {.gcsafe, raises: [].} =
    if public in peerInfo.addrs and not announced.finished():
      addressTime = Moment.now()
      announced.complete()

  check observers.add(onReachability)
  node.peerInfo.addObserver(onPeerInfo)

  var others: seq[Switch]
  for i in 1 .. peers:
    others.add(newSwitch(address(&"/ip4/1.2.{network}.{i}/tcp/4001")))
  await node.start()
  await allFutures(others.mapIt(it.start()))
  for other in others:
    await node.connect(other.peerInfo.peerId, other.peerInfo.addrs)

  check await reported.withTimeout(chronos.seconds(60))
  let arrived = await announced.withTimeout(TestTime)
  await handled
  let time =
    if arrived:
      &"{(addressTime - reportTime).microseconds.float / 1000:.1f}"
    else:
      "none"
  echo &"REPORT service={version} peers={peers} handler={handler} at-the-report={atReport}",
    &" at-the-end-of-the-handler={seenByHandler} ms-after-the-report={time}"
  await allFutures(others.mapIt(it.stop()))
  await node.stop()

suite "Reachable before the address":
  asyncTest "print each report":
    if getEnv("REACHABLE_RUN") != "1":
      skip()
      return
    let reports = @[
      report(1, Version.V1, 4, Handler.Returns),
      report(2, Version.V1, 4, Handler.Waits),
      report(3, Version.V1, 3, Handler.Returns),
      report(4, Version.V2, 4, Handler.Returns),
      report(5, Version.V2, 4, Handler.Waits),
    ]
    await allFutures(reports)
    for done in reports:
      check done.completed()
