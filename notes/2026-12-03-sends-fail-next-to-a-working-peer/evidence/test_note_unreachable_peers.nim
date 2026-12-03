{.used.}

## A measurement for a note. It prints one line for each send, and it checks no result of a send.
##
## Each send goes through the real `SendService` and the real `LightpushSendProcessor`,
## with the constants of the tree. The client is an Edge node. Peer W is a lightpush
## peer that accepts each request, and the client is connected to it before the send.
## Four other lightpush peers are in the peer store of the client. The address of each
## is a TCP server that accepts a connection and then sends nothing, so a dial to
## that peer gets no answer.

import std/[strformat, strutils]
import chronos, chronos/transports/stream, testutils/unittests, results, stew/byteutils
import libp2p/[multiaddress, wire]

import
  logos_delivery/waku/waku,
  logos_delivery/waku/waku_node,
  logos_delivery/waku/node/peer_manager,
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
import logos_delivery/waku/waku_lightpush/common
import logos_delivery/waku/node/waku_node/lightpush

const Shard = PubsubTopic("/waku/2/rs/3/0")
const Sends = 24
const SilentPeers = 4
const TickOffset = chronos.milliseconds(500)
  ## The time from the start of the send service to the send, so the first tick
  ## of `retryLoop` comes `RetryInterval - TickOffset` after the send.

func secs(d: Duration): float =
  return d.nanoseconds.float / 1e9

type Counts = ref object
  requestsToW: int
  dials: int ## Connections that the silent servers accepted.

proc startSilent(counts: Counts): StreamServer =
  ## A TCP server that accepts a connection and then sends nothing.
  proc onConn(
      server: StreamServer, client: StreamTransport
  ) {.async: (raises: []).} =
    inc counts.dials
    try:
      await sleepAsync(chronos.minutes(2))
    except CatchableError:
      discard
    try:
      await client.closeWait()
    except CatchableError:
      discard

  let server = createStreamServer(initTAddress("127.0.0.1:0"), onConn, {ReuseAddr})
  server.start()
  return server

proc runSend(n: int): Future[string] {.async.} =
  # An Edge node has no relay, so only a send or the test connects it to a lightpush peer.
  let conf = defaultTestWakuNodeConf(mode = LogosDeliveryMode.Edge).toWakuConf().valueOr:
      raiseAssert error
  let waku = (await Waku.new(conf)).expect("Waku.new")
  (await waku.start()).isOkOr:
    raiseAssert "waku.start: " & error
  waku.node.mountLightPushClient()

  let counts = Counts()

  proc handlerW(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    inc counts.requestsToW
    return lightpushSuccessResult(1)

  let nodeW = newTestWakuNode(generateSecp256k1Key(), parseIpAddress("127.0.0.1"))
  nodeW.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
    raiseAssert "mountMetadata: " & error
  nodeW.wakuLightPush = await newTestWakuLightpushNode(nodeW.switch, handlerW)
  await nodeW.start()
  let infoW = nodeW.peerInfo.toRemotePeerInfo()
  infoW.protocols = @[WakuLightPushCodec]

  let peerStore = waku.node.switch.peerStore
  peerStore.addPeer(infoW)
  peerStore.setShardInfo(infoW.peerId, @[0'u16])
  if not await waku.node.peerManager.connectPeer(infoW):
    raiseAssert "the client did not connect to W"

  var servers: seq[StreamServer]
  for _ in 0 ..< SilentPeers:
    let server = startSilent(counts)
    servers.add(server)
    let info = RemotePeerInfo.init(
      PeerId.init(generateSecp256k1Key()).tryGet(),
      @[MultiAddress.init(server.localAddress()).expect("address of a silent server")],
      protocols = @[WakuLightPushCodec],
    )
    peerStore.addPeer(info)
    peerStore.setShardInfo(info.peerId, @[0'u16])

  var done: Opt[Moment]
  var final: string
  let onPropagated = proc(event: MessagePropagatedEvent) {.async: (raises: []).} =
    if done.isNone():
      done = Opt.some(Moment.now())
      final = "Propagated"
  let onError = proc(event: MessageErrorEvent) {.async: (raises: []).} =
    if done.isNone():
      done = Opt.some(Moment.now())
      final = "Error (" & event.error & ")"
  let propagatedListener =
    MessagePropagatedEvent.listen(waku.brokerCtx, onPropagated).expect("listen")
  let errorListener = MessageErrorEvent.listen(waku.brokerCtx, onError).expect("listen")

  let manager =
    RateLimitManager.new(DefaultRateLimitConfig).expect("RateLimitManager.new")
  # Store validation is off, so the last event is the propagation or the error.
  let service = SendService
    .new(false, waku, manager, LightpushSendProcessor.new(waku, waku.brokerCtx))
    .expect("SendService.new")
  service.startSendService()
  await sleepAsync(TickOffset)

  let msg = WakuMessage(
    contentTopic: "/test/1/note-silent/proto",
    payload: ("send " & $n).toBytes(),
    timestamp: getNowInNanosecondTime(),
  )
  let task = DeliveryTask(
    pubsubTopic: Shard,
    msg: msg,
    msgHash: computeMessageHash(Shard, msg),
    state: DeliveryState.Entry,
  )
  let sent = Moment.now()
  discard service.enqueue(task)
  let giveUp = Moment.now() + chronos.seconds(45)
  while done.isNone() and Moment.now() < giveUp:
    await sleepAsync(chronos.milliseconds(5))

  let at =
    if done.isSome():
      fmt"{(done.get() - sent).secs:6.2f}"
    else:
      "     -"
  let event = if done.isSome(): final else: "no event in 45 s"
  let line =
    fmt"SEND|{n}|{counts.requestsToW}|{counts.dials}|{task.tryCount}|{at}|{event}"

  await service.stopSendService()
  await MessagePropagatedEvent.dropListener(waku.brokerCtx, propagatedListener)
  await MessageErrorEvent.dropListener(waku.brokerCtx, errorListener)
  await nodeW.stop()
  discard await waku.stop()
  for server in servers:
    server.stop()
    await server.closeWait()
  return line

suite "Note: sends with lightpush peers that do not answer a dial (measurement)":
  asyncTest "sends with one connected peer and four silent peers":
    echo "SEND-CONST|DeliveryWindow=",
      DeliveryWindow.secs, "|RetryInterval=", RetryInterval.secs, "|DefaultDialTimeout=",
      DefaultDialTimeout.secs, "|silent peers=", SilentPeers
    echo "SEND-HEAD|send|requests to W|connections that the silent peers accepted|" &
      "attempts|last event at|last event"
    var lines = 0
    for n in 1 .. Sends:
      echo await runSend(n)
      inc lines
    echo "SEND-DONE|sends=", lines
    check lines == Sends
