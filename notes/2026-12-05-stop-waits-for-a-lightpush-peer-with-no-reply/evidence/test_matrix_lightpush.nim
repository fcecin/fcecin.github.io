{.used.}

## A matrix of measurements. It prints one line for each send, and it checks no result of a send.
##
## Each send goes through the real `SendService` and the real `LightpushSendProcessor`,
## with the constants of the tree. The client is an Edge node. Each peer is a test node
## with a lightpush handler, behind a TCP proxy of this file. The proxy decides what a
## dial to the peer gets, and the handler decides what a request gets. A scenario can
## change the two before each send. The same file runs at each commit.

import std/[strformat, strutils, tables, os, sets]
import chronos, chronos/transports/stream, testutils/unittests, results, stew/byteutils
import libp2p/[multiaddress, wire]

import
  logos_delivery/waku/waku,
  logos_delivery/waku/waku_node,
  logos_delivery/waku/node/peer_manager,
  logos_delivery/waku/waku_store,
  logos_delivery/waku/api/store,
  logos_delivery/waku/waku_core,
  logos_delivery/api/types,
  logos_delivery/api/conf/messaging_conf,
  logos_delivery/waku/factory/waku_conf,
  logos_delivery/messaging/rate_limit_manager/rate_limit_manager,
  logos_delivery/messaging/delivery_service/send_service/
    [send_service, send_processor, lightpush_processor, delivery_task],
  logos_delivery/api/events/messaging_client_events
import ../testlib/[futures, testasync, wakunodeconf, wakucore, wakunode]
import ../waku_lightpush/lightpush_utils
import ../waku_store/store_utils
import logos_delivery/waku/waku_lightpush/[common, client]
import logos_delivery/waku/node/waku_node/lightpush

const Shard = PubsubTopic("/waku/2/rs/3/0")

type
  Dial = enum ## What a dial to the address of a peer gets.
    Reach ## The connection goes to the peer.
    Silent ## The address accepts the connection and sends nothing.
    Refuse ## The address closes the connection at once.

  Reply = enum ## What the lightpush handler of a peer does with a request.
    Accept ## It answers with success.
    NoRelay ## It answers with the error "no peers to relay".
    Busy ## It answers with the error "too many requests".
    Hang ## It never answers.
    Invalid ## It answers that the message is not valid.

  Proxy = ref object
    server: StreamServer
    target: TransportAddress
    dial: Dial
    conns: seq[StreamTransport]
    accepted: int

  Network = ref object
    ## The messages that a peer accepted. Each peer has each of them at once, as
    ## the relay network gives a message to each of its nodes.
    seen: HashSet[WakuMessageHash]

  Peer = ref object
    name: string
    duplicates: int ## Requests that the peer refused as already seen.
    node: WakuNode
    info: RemotePeerInfo
    proxy: Proxy
    reply: Reply
    requests: int
    hang: Future[void]

  PeerSpec = object
    name: string
    dial: Dial
    reply: Reply
    connected: bool ## The client has a connection to the peer before the first send.
    configured: bool ## The peer is the configured lightpush peer of the client.

  Scenario = object
    name: string
    peers: seq[PeerSpec]
    sends: int
    fresh: bool ## Each send has a new client and new peers.
    pause: Duration ## The time between two sends.
    burst: int ## The count of the sends that start together. Zero is one send.
    storeMisses: bool
      ## The send service asks a Store node for each message, and the Store node
      ## reports none. So each send gets its resends. The row has the requests
      ## of the send and of its resends, 16 s after the send.
    before: proc(send: int, peers: Table[string, Peer]): Future[void] {.gcsafe, raises: [].}
      ## Runs before each send, and it can change a peer.

func secs(d: Duration): float =
  return d.nanoseconds.float / 1e9

template errorResult(code: untyped, text: string): WakuLightPushResult =
  when compiles(lighpushErrorResult(code, text, PublishLocalErrorCode.NoRelayPeer)):
    lighpushErrorResult(code, text, PublishLocalErrorCode.NoRelayPeer)
  else:
    lighpushErrorResult(code, text)

proc pump(src, dst: StreamTransport) {.async: (raises: []).} =
  var buf = newSeq[byte](16384)
  try:
    while true:
      let n = await src.readOnce(addr buf[0], buf.len)
      if n == 0:
        break
      discard await dst.write(addr buf[0], n)
  except CatchableError:
    discard

proc closeQuiet(t: StreamTransport) {.async: (raises: []).} =
  try:
    if not t.isNil():
      await t.closeWait()
  except CatchableError:
    discard

proc serve(p: Proxy, client: StreamTransport) {.async: (raises: []).} =
  inc p.accepted
  p.conns.add(client)
  case p.dial
  of Refuse:
    await client.closeQuiet()
  of Silent:
    try:
      await sleepAsync(chronos.minutes(30))
    except CatchableError:
      discard
    await client.closeQuiet()
  of Reach:
    var upstream: StreamTransport
    try:
      upstream = await connect(p.target)
      p.conns.add(upstream)
      discard await one(
        @[Future[void](pump(client, upstream)), Future[void](pump(upstream, client))]
      )
    except CatchableError:
      discard
    await client.closeQuiet()
    await upstream.closeQuiet()

proc startProxy(dial: Dial): Proxy =
  ## The caller sets `target` after the peer has its address.
  let p = Proxy(dial: dial)
  proc onConn(
      server: StreamServer, client: StreamTransport
  ) {.async: (raises: []).} =
    await p.serve(client)

  p.server = createStreamServer(initTAddress("127.0.0.1:0"), onConn, {ReuseAddr})
  p.server.start()
  return p

proc drop(p: Proxy) {.async.} =
  ## Closes each connection that goes through the proxy.
  let conns = p.conns
  p.conns = @[]
  for c in conns:
    await c.closeQuiet()

proc newPeer(spec: PeerSpec, network: Network): Future[Peer] {.async.} =
  let peer = Peer(name: spec.name, reply: spec.reply, hang: newFuture[void]("hang"))

  proc handler(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    inc peer.requests
    case peer.reply
    of Accept:
      if network.seen.containsOrIncl(computeMessageHash(pubsubTopic, message)):
        inc peer.duplicates
        return
          errorResult(LightPushErrorCode.INVALID_MESSAGE, "Dropping already-seen message")
      return lightpushSuccessResult(1)
    of NoRelay:
      return errorResult(
        LightPushErrorCode.NO_PEERS_TO_RELAY, "No peers for topic, skipping publish"
      )
    of Busy:
      return errorResult(LightPushErrorCode.TOO_MANY_REQUESTS, "too many requests")
    of Hang:
      await peer.hang
      return lightpushSuccessResult(1)
    of Invalid:
      return errorResult(LightPushErrorCode.INVALID_MESSAGE, "the message is not valid")

  # The peer tells its address to the client in the identify protocol. So the peer
  # gives the address of the proxy and no other address, and it has no QUIC address.
  # If not, the second dial of the client goes to the peer and not to the proxy.
  peer.proxy = startProxy(spec.dial)
  let proxyAddr =
    MultiAddress.init(peer.proxy.server.localAddress()).expect("proxy address")
  peer.node = newTestWakuNode(
    generateSecp256k1Key(),
    parseIpAddress("127.0.0.1"),
    extMultiAddrs = @[proxyAddr],
    extMultiAddrsOnly = true,
    quicEnabled = false,
  )
  peer.node.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
    raiseAssert "mountMetadata: " & error
  peer.node.wakuLightPush = await newTestWakuLightpushNode(peer.node.switch, handler)
  await peer.node.start()
  # The client pings its peers, and it closes each connection when no peer answers.
  await peer.node.mountLibp2pPing()
  peer.proxy.target =
    initTAddress(peer.node.switch.peerInfo.listenAddrs[0]).expect("address of a peer")
  peer.info = peer.node.peerInfo.toRemotePeerInfo()
  peer.info.addrs = @[proxyAddr]
  peer.info.protocols = @[WakuLightPushCodec]
  return peer

type Rig = ref object
  network: Network
  storeNode: WakuNode
  waku: Waku
  service: SendService
  peers: Table[string, Peer]
  order: seq[string]
  outcomes: Table[string, (string, Moment)] ## The first event of each message hash.
  propagatedListener: MessagePropagatedEventListener
  errorListener: MessageErrorEventListener

proc newRig(sc: Scenario): Future[Rig] {.async.} =
  let rig = Rig(network: Network())
  # An Edge node has no relay, so only a send or the test connects it to a lightpush peer.
  let conf = defaultTestWakuNodeConf(mode = LogosDeliveryMode.Edge).toWakuConf().valueOr:
      raiseAssert error
  rig.waku = (await Waku.new(conf)).expect("Waku.new")
  (await rig.waku.start()).isOkOr:
    raiseAssert "waku.start: " & error
  rig.waku.node.mountLightPushClient()
  let pm = rig.waku.node.peerManager
  let peerStore = rig.waku.node.switch.peerStore
  for spec in sc.peers:
    let peer = await newPeer(spec, rig.network)
    rig.peers[spec.name] = peer
    rig.order.add(spec.name)
    if spec.configured:
      pm.addServicePeer(peer.info, WakuLightPushCodec)
    else:
      peerStore.addPeer(peer.info)
    peerStore.setShardInfo(peer.info.peerId, @[0'u16])
    if spec.connected:
      if not await pm.connectPeer(peer.info):
        raiseAssert "the client did not connect to " & spec.name

  let onPropagated = proc(event: MessagePropagatedEvent) {.async: (raises: []).} =
    discard rig.outcomes.hasKeyOrPut(event.messageHash, ("delivered", Moment.now()))
  let onError = proc(event: MessageErrorEvent) {.async: (raises: []).} =
    discard rig.outcomes.hasKeyOrPut(event.messageHash, ("failed", Moment.now()))
  rig.propagatedListener =
    MessagePropagatedEvent.listen(rig.waku.brokerCtx, onPropagated).expect("listen")
  rig.errorListener =
    MessageErrorEvent.listen(rig.waku.brokerCtx, onError).expect("listen")
  let manager =
    RateLimitManager.new(DefaultRateLimitConfig).expect("RateLimitManager.new")
  if sc.storeMisses:
    proc storeHandler(
        req: StoreQueryRequest
    ): Future[StoreQueryResult] {.async, gcsafe.} =
      return ok(
        StoreQueryResponse(
          requestId: req.requestId, statusCode: uint32(StatusCode.SUCCESS)
        )
      )

    rig.storeNode = newTestWakuNode(generateSecp256k1Key(), quicEnabled = false)
    rig.storeNode.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
      raiseAssert "mountMetadata: " & error
    rig.storeNode.wakuStore =
      await newTestWakuStore(rig.storeNode.switch, storeHandler)
    await rig.storeNode.start()
    await rig.storeNode.mountLibp2pPing()
    pm.addServicePeer(rig.storeNode.peerInfo.toRemotePeerInfo(), WakuStoreCodec)
  # With Store validation off, the last event is the propagation or the error.
  rig.service = SendService
    .new(
      sc.storeMisses,
      rig.waku,
      manager,
      LightpushSendProcessor.new(rig.waku, rig.waku.brokerCtx),
    )
    .expect("SendService.new")
  rig.service.startSendService()
  return rig

proc close(rig: Rig, name: string) {.async.} =
  # A stop that waits for a peer with no reply gets MATRIX_STOP_LIMIT seconds here
  # (30 with no value), and the line says so. With the value 0 the test waits for
  # the end of the stop.
  # `join` keeps the timeout from a cancel of the stop, which would wait for the stop.
  let limit = parseInt(getEnv("MATRIX_STOP_LIMIT", "30"))
  let started = Moment.now()
  let stop = rig.service.stopSendService()
  if limit == 0:
    await stop
    echo fmt"STOP|{name}|{(Moment.now() - started).secs:.2f}"
  elif await stop.join().withTimeout(chronos.seconds(limit)):
    echo fmt"STOP|{name}|{(Moment.now() - started).secs:.2f}"
  else:
    echo fmt"STOP|{name}|more than {limit}"
  await MessagePropagatedEvent.dropListener(rig.waku.brokerCtx, rig.propagatedListener)
  await MessageErrorEvent.dropListener(rig.waku.brokerCtx, rig.errorListener)
  for peer in rig.peers.values:
    if not peer.hang.finished():
      peer.hang.complete()
    await peer.proxy.drop()
    peer.proxy.server.stop()
    await peer.proxy.server.closeWait()
    await peer.node.stop()
  if not rig.storeNode.isNil():
    await rig.storeNode.stop()
  discard await rig.waku.stop()

proc send(rig: Rig, sc: Scenario, n: int): Future[seq[string]] {.async.} =
  ## Starts the sends of round `n` together, and returns one row for each send.
  var before: seq[(int, int, int)]
  for name in rig.order:
    let peer = rig.peers[name]
    before.add((peer.requests, peer.proxy.accepted, peer.duplicates))
  var tasks: seq[DeliveryTask]
  let sent = Moment.now()
  for k in 1 .. max(sc.burst, 1):
    let msg = WakuMessage(
      contentTopic: "/test/1/matrix/proto",
      payload: (sc.name & " " & $n & " " & $k).toBytes(),
      timestamp: getNowInNanosecondTime(),
    )
    let task = DeliveryTask(
      pubsubTopic: Shard,
      msg: msg,
      msgHash: computeMessageHash(Shard, msg),
      state: DeliveryState.Entry,
    )
    tasks.add(task)
    discard rig.service.enqueue(task)
  proc pending(): int =
    for task in tasks:
      if task.msgHash.to0xHex() notin rig.outcomes:
        inc result

  let giveUp = Moment.now() + chronos.seconds(40)
  while pending() > 0 and Moment.now() < giveUp:
    await sleepAsync(chronos.milliseconds(5))
  if sc.storeMisses:
    # The resends of a message end before its delivery window ends.
    await sleepAsync(chronos.seconds(16) - (Moment.now() - sent))
  var counts: seq[string]
  for i, name in rig.order:
    let peer = rig.peers[name]
    let seen = peer.duplicates - before[i][2]
    let seenText = if seen > 0: fmt" ({seen} already seen)" else: ""
    counts.add(
      fmt"{name}: {peer.requests - before[i][0]} requests{seenText}, {peer.proxy.accepted - before[i][1]} dials"
    )
  var rows: seq[string]
  for k, task in tasks:
    let hash = task.msgHash.to0xHex()
    let outcome = if hash in rig.outcomes: rig.outcomes[hash][0] else: "no event in 40 s"
    let at =
      if hash in rig.outcomes:
        fmt"{(rig.outcomes[hash][1] - sent).secs:.2f}"
      else:
        "-"
    let label = if sc.burst > 1: $n & "." & $(k + 1) else: $n
    # The counts are for all the sends of the round.
    rows.add(fmt"""ROW|{sc.name}|{label}|{outcome}|{at}|{task.tryCount}|{counts.join("; ")}""")
  return rows

proc run(sc: Scenario) {.async.} =
  var rig: Rig
  for n in 1 .. sc.sends:
    if rig.isNil():
      rig = await newRig(sc)
    if not sc.before.isNil():
      await sc.before(n, rig.peers)
    for row in await rig.send(sc, n):
      echo row
    if sc.fresh:
      await rig.close(sc.name)
      rig = nil
    elif sc.pause > ZeroDuration and n < sc.sends:
      await sleepAsync(sc.pause)
  if not rig.isNil():
    await rig.close(sc.name)

func peer(
    name: string, dial = Reach, reply = Accept, connected = false, configured = false
): PeerSpec =
  return PeerSpec(
    name: name, dial: dial, reply: reply, connected: connected, configured: configured
  )

proc backWorksFromSend2(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 2:
    peers["back"].proxy.dial = Reach

proc backAcceptsFromSend3(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 3:
    peers["back"].reply = Accept

proc goneRefusesFromSend2(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 2:
    peers["gone"].proxy.dial = Refuse
    await peers["gone"].proxy.drop()

proc goneSilentFromSend2(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 2:
    peers["gone"].proxy.dial = Silent
    await peers["gone"].proxy.drop()

proc onlyRefusesInSends2And3(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 2:
    peers["only"].proxy.dial = Refuse
    await peers["only"].proxy.drop()
  if send == 4:
    peers["only"].proxy.dial = Reach

proc allAcceptFromSend3(send: int, peers: Table[string, Peer]) {.async.} =
  if send == 3:
    for peer in peers.values:
      peer.reply = Accept

proc goodLosesItsConnection(send: int, peers: Table[string, Peer]) {.async.} =
  ## The connection closes, and a new dial to the peer works.
  if send in [2, 4]:
    await peers["good"].proxy.drop()
    await sleepAsync(chronos.milliseconds(300))

proc goodIsBusyInSend2(send: int, peers: Table[string, Peer]) {.async.} =
  peers["good"].reply = if send == 2: Busy else: Accept

proc goodRefusesTheMessageOfSend2(send: int, peers: Table[string, Peer]) {.async.} =
  peers["good"].reply = if send == 2: Invalid else: Accept

proc goodIsBusyInEachThirdSend(send: int, peers: Table[string, Peer]) {.async.} =
  peers["good"].reply = if send mod 3 == 0: Busy else: Accept

proc goodIsBusyForTwoSeconds(send: int, peers: Table[string, Peer]) {.async.} =
  ## In each third send, the good peer answers busy for 2 s, and then it works again.
  if send mod 3 == 0:
    let good = peers["good"]
    good.reply = Busy
    proc recover() {.async: (raises: []).} =
      try:
        await sleepAsync(chronos.seconds(2))
      except CancelledError:
        discard
      good.reply = Accept

    asyncSpawn recover()

proc goodIsBusyForTwoSecondsInEachSecondRound(
    send: int, peers: Table[string, Peer]
) {.async.} =
  if send mod 2 == 0:
    let good = peers["good"]
    good.reply = Busy
    proc recover() {.async: (raises: []).} =
      try:
        await sleepAsync(chronos.seconds(2))
      except CancelledError:
        discard
      good.reply = Accept

    asyncSpawn recover()

proc scenarios(): seq[Scenario] =
  var all: seq[Scenario]

  all.add(
    Scenario(
      name: "01 one peer that works, connected",
      peers: @[peer("good", connected = true)],
      sends: 4,
    )
  )
  all.add(
    Scenario(
      name: "02 one connected peer that works, four silent peers",
      peers:
        @[
          peer("good", connected = true),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 12,
      fresh: true,
    )
  )
  all.add(
    Scenario(
      name: "03 no connection, one peer that works, four silent peers, new client each send",
      peers:
        @[
          peer("good"),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 12,
      fresh: true,
    )
  )
  all.add(
    Scenario(
      name: "04 no connection, one peer that works, four silent peers, same client",
      peers:
        @[
          peer("good"),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 6,
    )
  )
  all.add(
    Scenario(
      name: "05 connected peer answers no relay, one other peer works",
      peers: @[peer("bad", reply = NoRelay, connected = true), peer("good")],
      sends: 6,
    )
  )
  all.add(
    Scenario(
      name: "06 connected peer answers busy, one other peer works",
      peers: @[peer("bad", reply = Busy, connected = true), peer("good")],
      sends: 6,
    )
  )
  all.add(
    Scenario(
      name:
        "07 connected peer answers no relay, the other peer refuses the dial in send 1 and then works",
      peers:
        @[peer("bad", reply = NoRelay, connected = true), peer("back", dial = Refuse)],
      sends: 5,
      before: backWorksFromSend2,
    )
  )
  all.add(
    Scenario(
      name:
        "08 connected peer answers no relay, the other peer is silent in send 1 and then works",
      peers:
        @[peer("bad", reply = NoRelay, connected = true), peer("back", dial = Silent)],
      sends: 5,
      before: backWorksFromSend2,
    )
  )
  all.add(
    Scenario(
      name: "09 three peers answer no relay, one of them works from send 3",
      peers:
        @[
          peer("bad", reply = NoRelay, connected = true),
          peer("bad2", reply = NoRelay),
          peer("back", reply = NoRelay),
        ],
      sends: 7,
      before: backAcceptsFromSend3,
    )
  )
  all.add(
    Scenario(
      name: "10 connected peer never replies, one other peer works",
      peers: @[peer("hang", reply = Hang, connected = true), peer("good")],
      sends: 3,
    )
  )
  all.add(
    Scenario(
      name: "11 connected peer goes away after send 1, one other peer works",
      peers: @[peer("gone", connected = true), peer("good")],
      sends: 5,
      before: goneRefusesFromSend2,
    )
  )
  all.add(
    Scenario(
      name: "12 connected peer becomes silent after send 1, one other peer works",
      peers: @[peer("gone", connected = true), peer("good")],
      sends: 5,
      before: goneSilentFromSend2,
    )
  )
  all.add(
    Scenario(
      name: "13 the only peer refuses the dial in sends 2 and 3, and then works",
      peers: @[peer("only", connected = true)],
      sends: 7,
      pause: chronos.seconds(2),
      before: onlyRefusesInSends2And3,
    )
  )
  all.add(
    Scenario(
      name: "14 two connected peers that work",
      peers: @[peer("a", connected = true), peer("b", connected = true)],
      sends: 12,
    )
  )
  all.add(
    Scenario(
      name: "15 two connected peers, one answers no relay",
      peers:
        @[peer("bad", reply = NoRelay, connected = true), peer("good", connected = true)],
      sends: 8,
    )
  )
  all.add(
    Scenario(
      name: "16 ten peers with no connection: one works, three silent, three refuse, three no relay, same client",
      peers:
        @[
          peer("good"),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("r1", dial = Refuse),
          peer("r2", dial = Refuse),
          peer("r3", dial = Refuse),
          peer("n1", reply = NoRelay),
          peer("n2", reply = NoRelay),
          peer("n3", reply = NoRelay),
        ],
      sends: 8,
    )
  )
  all.add(
    Scenario(
      name: "17 configured peer answers no relay, one other peer works",
      peers: @[peer("conf", reply = NoRelay, configured = true), peer("good")],
      sends: 3,
    )
  )
  all.add(
    Scenario(
      name: "18 configured peer works, one connected peer works",
      peers: @[peer("conf", configured = true), peer("other", connected = true)],
      sends: 4,
    )
  )
  all.add(
    Scenario(
      name: "19 three peers answer no relay, and each of them works from send 3",
      peers:
        @[
          peer("a", reply = NoRelay, connected = true),
          peer("b", reply = NoRelay),
          peer("c", reply = NoRelay),
        ],
      sends: 5,
      before: allAcceptFromSend3,
    )
  )
  all.add(
    Scenario(
      name:
        "20 two connected peers, one answers no relay, the connection to the good peer closes before sends 2 and 4",
      peers:
        @[peer("bad", reply = NoRelay, connected = true), peer("good", connected = true)],
      sends: 5,
      before: goodLosesItsConnection,
    )
  )
  block:
    var many = @[peer("g1"), peer("g2"), peer("g3"), peer("g4")]
    for i in 1 .. 16:
      many.add(peer("s" & $i, dial = Silent))
    all.add(
      Scenario(
        name: "21 twenty peers with no connection: four work, sixteen silent, same client",
        peers: many,
        sends: 8,
      )
    )
  all.add(
    Scenario(
      name: "22 connected peer works and answers busy in send 2 only, four silent peers",
      peers:
        @[
          peer("good", connected = true),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 6,
      before: goodIsBusyInSend2,
    )
  )
  all.add(
    Scenario(
      name:
        "23 connected peer works and refuses the message of send 2 as not valid, four silent peers",
      peers:
        @[
          peer("good", connected = true),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 6,
      before: goodRefusesTheMessageOfSend2,
    )
  )
  block:
    var crowd = @[peer("good", connected = true)]
    for i in 1 .. 16:
      crowd.add(peer("s" & $i, dial = Silent))
    all.add(
      Scenario(
        name:
          "24 connected peer works and answers busy in each third send, sixteen silent peers",
        peers: crowd,
        sends: 9,
        before: goodIsBusyInEachThirdSend,
      )
    )
    all.add(
      Scenario(
        name:
          "25 connected peer works and answers busy for 2 s in each third send, sixteen silent peers",
        peers: crowd,
        sends: 9,
        before: goodIsBusyForTwoSeconds,
      )
    )
  all.add(
    Scenario(
      name: "26 six sends together: connected peer never replies, one other peer works",
      peers: @[peer("hang", reply = Hang, connected = true), peer("good")],
      sends: 2,
      burst: 6,
    )
  )
  all.add(
    Scenario(
      name: "27 six sends together: no connection, one peer that works, four silent peers",
      peers:
        @[
          peer("good"),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 3,
      burst: 6,
    )
  )
  block:
    var crowd = @[peer("good", connected = true)]
    for i in 1 .. 16:
      crowd.add(peer("s" & $i, dial = Silent))
    all.add(
      Scenario(
        name:
          "28 six sends together: connected peer works and answers busy for 2 s in each second round, sixteen silent peers",
        peers: crowd,
        sends: 4,
        burst: 6,
        before: goodIsBusyForTwoSecondsInEachSecondRound,
      )
    )
    crowd.add(peer("good2", connected = true))
    all.add(
      Scenario(
        name:
          "29 six sends together: two connected peers work, one answers busy for 2 s in each second round, sixteen silent peers",
        peers: crowd,
        sends: 4,
        burst: 6,
        before: goodIsBusyForTwoSecondsInEachSecondRound,
      )
    )
  all.add(
    Scenario(
      name: "30 Store misses: one connected peer that works",
      peers: @[peer("good", connected = true)],
      sends: 3,
      storeMisses: true,
    )
  )
  all.add(
    Scenario(
      name: "31 Store misses: one connected peer that works, four silent peers",
      peers:
        @[
          peer("good", connected = true),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 4,
      storeMisses: true,
    )
  )
  all.add(
    Scenario(
      name: "32 Store misses: two connected peers that work, four silent peers",
      peers:
        @[
          peer("good1", connected = true),
          peer("good2", connected = true),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 4,
      storeMisses: true,
    )
  )
  all.add(
    Scenario(
      name:
        "33 Store misses: one connected peer that works, one peer with no connection that works, four silent peers",
      peers:
        @[
          peer("good", connected = true),
          peer("other"),
          peer("s1", dial = Silent),
          peer("s2", dial = Silent),
          peer("s3", dial = Silent),
          peer("s4", dial = Silent),
        ],
      sends: 4,
      storeMisses: true,
    )
  )
  all.add(
    Scenario(
      name:
        "34 no connection, one peer that works, four peers that refuse the dial, new client each send",
      peers:
        @[
          peer("good"),
          peer("r1", dial = Refuse),
          peer("r2", dial = Refuse),
          peer("r3", dial = Refuse),
          peer("r4", dial = Refuse),
        ],
      sends: 12,
      fresh: true,
    )
  )
  return all

suite "Matrix: lightpush sends of an Edge client (measurement)":
  asyncTest "each scenario":
    # MATRIX_ONLY is a list of the two-digit numbers of the scenarios to run, with commas.
    let only = getEnv("MATRIX_ONLY").split(',')
    echo "CONST|DeliveryWindow=",
      DeliveryWindow.secs, "|RetryInterval=", RetryInterval.secs, "|DefaultDialTimeout=",
      DefaultDialTimeout.secs
    echo "ROW-HEAD|scenario|send|outcome|seconds|attempts|requests and dials for each peer"
    var ran = 0
    for sc in scenarios():
      if only != @[""] and sc.name[0 .. 1] notin only:
        continue
      await run(sc)
      inc ran
    echo "MATRIX-DONE|scenarios=", ran
    check ran > 0

  asyncTest "probe: the selections after one request to a silent peer":
    ## With MATRIX_PROBE set. A new client makes one request to its first selection.
    ## When that peer is silent, the test prints the peer of each of 400 selections.
    if getEnv("MATRIX_PROBE") == "":
      return
    let sc = scenarios()[2]
    for round in 1 .. parseInt(getEnv("MATRIX_PROBE")):
      let rig = await newRig(sc)
      when compiles(rig.waku.node.wakuLightpushClient.selectPeer(Opt.some(Shard))):
        let client = rig.waku.node.wakuLightpushClient
        proc nameOf(id: PeerId): string =
          for name, peer in rig.peers:
            if peer.info.peerId == id:
              return name
          return "?"

        let first = client.selectPeer(Opt.some(Shard)).get()
        let started = Moment.now()
        discard await client.publish(
          Opt.some(Shard), WakuMessage(payload: @[byte 1], contentTopic: "/a/1/b/proto"), first
        )
        var counts: Table[string, int]
        for _ in 0 ..< 400:
          counts.mgetOrPut(nameOf(client.selectPeer(Opt.some(Shard)).get().peerId), 0).inc()
        var parts: seq[string]
        for name in rig.order:
          let known = rig.waku.node.switch.peerStore.hasPeer(
            rig.peers[name].info.peerId, WakuLightPushCodec
          )
          parts.add(
            fmt"{name}: {counts.getOrDefault(name)} (connected {rig.waku.node.switch.isConnected(rig.peers[name].info.peerId)}, in store {known})"
          )
        let took = (Moment.now() - started).secs
        echo fmt"""PROBE|{round}|first {nameOf(first.peerId)}|{took:.2f} s|{parts.join("; ")}"""
      await rig.close("probe")
