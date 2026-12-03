{.used.}

## A measurement for a note. It asserts nothing, and it prints one line for each send.
##
## Each send goes through the real `SendService` and the real `LightpushSendProcessor`,
## with the constants of the tree. The client is an Edge node, which has no relay.
## Peer A and peer B are relay nodes with a connection
## to each other, and each is subscribed to the shard. A has a lightpush handler that
## publishes the message through its relay when `publish` is true, and that then
## replies after `reply`, or never. B has the lightpush service of the tree. The
## client learns B after the first attempt selected A. A and B answer a ping.

import std/[strformat, strutils]
import chronos, testutils/unittests, results, stew/byteutils

import
  logos_delivery/waku/waku,
  logos_delivery/waku/waku_node,
  logos_delivery/waku/node/peer_manager,
  logos_delivery/waku/waku_core,
  logos_delivery/waku/waku_relay,
  logos_delivery/api/types,
  logos_delivery/api/conf/messaging_conf,
  logos_delivery/waku/factory/waku_conf,
  logos_delivery/messaging/rate_limit_manager/rate_limit_manager,
  logos_delivery/messaging/delivery_service/send_service/
    [send_service, send_processor, lightpush_processor, delivery_task],
  logos_delivery/api/events/messaging_client_events
import ../testlib/[futures, testasync, wakunodeconf, wakucore, wakunode]
import ../waku_lightpush/lightpush_utils
import logos_delivery/waku/waku_lightpush/[common, callbacks]
import logos_delivery/waku/node/waku_node/lightpush

const Shard = PubsubTopic("/waku/2/rs/3/0")
const Never = InfiniteDuration
const TickOffset = chronos.milliseconds(500)
  ## The time from the start of the send service to the send, so the first tick
  ## of `retryLoop` comes `RetryInterval - TickOffset` after the send.

type
  Cell = object
    name: string
    publish: bool ## A publishes the message through its relay.
    reply: Duration ## A replies after this time, or never.
    patience: Duration ## The test waits this long for the last event.

  CellState = ref object
    never: Future[void]
    requestAtA, publishedAtA, relayAtB, done: Opt[Moment]
    publishOfA, final: string
    warmA, warmB: bool

func secs(d: Duration): float =
  return d.nanoseconds.float / 1e9

func show(d: Duration): string =
  return
    if d == Never:
      "never"
    else:
      fmt"{d.secs:.1f}"

proc runCell(c: Cell): Future[string] {.async.} =
  # An Edge node has no relay, so only a send connects it to a lightpush peer.
  let conf = defaultTestWakuNodeConf(mode = LogosDeliveryMode.Edge).toWakuConf().valueOr:
      raiseAssert error
  let waku = (await Waku.new(conf)).expect("Waku.new")
  (await waku.start()).isOkOr:
    raiseAssert "waku.start: " & error
  waku.node.mountLightPushClient()

  let st = CellState(never: newFuture[void]("never"))
  let payload = c.name.toBytes()

  var nodes: seq[WakuNode]
  for _ in 0 ..< 2:
    let node = newTestWakuNode(generateSecp256k1Key(), parseIpAddress("127.0.0.1"))
    node.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
      raiseAssert "mountMetadata: " & error
    await node.start()
    (await node.mountRelay()).isOkOr:
      raiseAssert "mountRelay: " & error
    # The client pings its peers. A peer that does not answer a ping loses its connection.
    await node.mountLibp2pPing()
    nodes.add(node)
  let nodeA = nodes[0]
  let nodeB = nodes[1]

  proc relayAtA(topic: PubsubTopic, msg: WakuMessage): Future[void] {.async, gcsafe.} =
    if msg.payload != payload:
      st.warmA = true

  proc relayAtB(topic: PubsubTopic, msg: WakuMessage): Future[void] {.async, gcsafe.} =
    if msg.payload != payload:
      st.warmB = true
    elif st.relayAtB.isNone():
      st.relayAtB = Opt.some(Moment.now())

  nodeA.subscribe((kind: PubsubSub, topic: Shard), relayAtA).isOkOr:
    raiseAssert "subscribe of A"
  nodeB.subscribe((kind: PubsubSub, topic: Shard), relayAtB).isOkOr:
    raiseAssert "subscribe of B"

  let relayPushOfA = getRelayPushHandler(nodeA.wakuRelay)
  let relayPushOfB = getRelayPushHandler(nodeB.wakuRelay)

  proc handlerA(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    if st.requestAtA.isNone():
      st.requestAtA = Opt.some(Moment.now())
    if c.publish:
      let published = await relayPushOfA(pubsubTopic, message)
      st.publishedAtA = Opt.some(Moment.now())
      st.publishOfA =
        if published.isOk():
          "to " & $published.get() & " relay peer"
        else:
          "error " & published.error.desc.get("with no text")
    if c.reply == Never:
      await st.never
    else:
      await sleepAsync(c.reply)
    return lightpushSuccessResult(1)

  nodeA.wakuLightPush = await newTestWakuLightpushNode(nodeA.switch, handlerA)
  (await nodeB.mountLightPush()).isOkOr:
    raiseAssert "mountLightPush of B: " & error

  await nodeA.connectToNodes(@[nodeB.peerInfo.toRemotePeerInfo()])
  # Relay must work in the two directions before the send.
  let warmUntil = Moment.now() + chronos.seconds(20)
  var warmCount = 0
  while (not st.warmA or not st.warmB) and Moment.now() < warmUntil:
    inc warmCount
    let warm = WakuMessage(
      contentTopic: "/test/1/note-warm/proto",
      payload: ("warm " & $warmCount).toBytes(),
      timestamp: getNowInNanosecondTime(),
    )
    discard await relayPushOfA(Shard, warm)
    let warm2 = WakuMessage(
      contentTopic: "/test/1/note-warm/proto",
      payload: ("warm b " & $warmCount).toBytes(),
      timestamp: getNowInNanosecondTime(),
    )
    discard await relayPushOfB(Shard, warm2)
    await sleepAsync(chronos.milliseconds(200))
  if not st.warmA or not st.warmB:
    raiseAssert "relay between A and B does not work"

  let infoA = nodeA.peerInfo.toRemotePeerInfo()
  infoA.protocols = @[WakuLightPushCodec]
  let infoB = nodeB.peerInfo.toRemotePeerInfo()
  infoB.protocols = @[WakuLightPushCodec]
  let peerStore = waku.node.switch.peerStore
  peerStore.addPeer(infoA)
  peerStore.setShardInfo(infoA.peerId, @[0'u16])

  let onPropagated = proc(event: MessagePropagatedEvent) {.async: (raises: []).} =
    if st.done.isNone():
      st.done = Opt.some(Moment.now())
      st.final = "Propagated"
  let onError = proc(event: MessageErrorEvent) {.async: (raises: []).} =
    if st.done.isNone():
      st.done = Opt.some(Moment.now())
      st.final = "Error (" & event.error & ")"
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
    contentTopic: "/test/1/note-duplicate/proto",
    payload: payload,
    timestamp: getNowInNanosecondTime(),
  )
  let task = DeliveryTask(
    pubsubTopic: Shard,
    msg: msg,
    msgHash: computeMessageHash(Shard, msg),
    state: DeliveryState.Entry,
  )
  let sent = Moment.now()
  let enqueued = service.enqueue(task)
  # The first attempt selected A in the turn after `enqueue`. Now the client
  # learns B, so the second attempt has another peer.
  await sleepAsync(chronos.milliseconds(20))
  peerStore.addPeer(infoB)
  peerStore.setShardInfo(infoB.peerId, @[0'u16])

  let giveUp = Moment.now() + c.patience
  while st.done.isNone() and Moment.now() < giveUp:
    await sleepAsync(chronos.milliseconds(5))

  proc at(moment: Opt[Moment]): string =
    return
      if moment.isSome():
        fmt"{(moment.get() - sent).secs:7.2f}"
      else:
        "      -"

  let limit =
    when compiles(waku.node.wakuLightpushClient.pushRequestTimeout):
      fmt"{waku.node.wakuLightpushClient.pushRequestTimeout.secs:.1f} s"
    else:
      "none"
  let gotEvent =
    if st.done.isSome():
      st.final
    else:
      "no event in " & c.patience.show & " s"
  let publishOfA = if st.publishOfA.len > 0: st.publishOfA else: "no publish"
  let line =
    fmt"DUP|{c.name}|{c.publish}|{c.reply.show}|{limit}|{at(st.requestAtA)}|{publishOfA}|" &
    fmt"{at(st.relayAtB)}|{task.tryCount}|{at(st.done)}|{gotEvent}|enqueue={enqueued.isOk()}"

  await service.stopSendService()
  await MessagePropagatedEvent.dropListener(waku.brokerCtx, propagatedListener)
  await MessageErrorEvent.dropListener(waku.brokerCtx, errorListener)
  st.never.complete()
  for node in nodes:
    await node.stop()
  discard await waku.stop()
  return line

suite "Note: a retry after a request with no reply (measurement, no assertion)":
  asyncTest "three sends":
    let hasLimit =
      when compiles(WakuNode(nil).wakuLightpushClient.pushRequestTimeout):
        true
      else:
        false
    # With no limit of the request, the last event comes when libp2p resets the stream.
    let patience =
      if hasLimit:
        chronos.seconds(45)
      else:
        chronos.minutes(13)
    let cells = [
      Cell(
        name: "A publishes, and replies after 10.5 s",
        publish: true,
        reply: chronos.milliseconds(10500),
        patience: chronos.seconds(45),
      ),
      Cell(
        name: "A publishes, and never replies",
        publish: true,
        reply: Never,
        patience: patience,
      ),
      Cell(
        name: "A does not publish, and never replies",
        publish: false,
        reply: Never,
        patience: patience,
      ),
    ]
    echo "DUP-CONST|DeliveryWindow=",
      DeliveryWindow.secs, "|RetryInterval=", RetryInterval.secs,
      "|DefaultDialTimeout=", DefaultDialTimeout.secs
    echo "DUP-HEAD|send|A publishes|reply of A|limit of the request|A got the request at|" &
      "publish of A|B got the message from relay at|attempts|last event at|last event"
    var lines: seq[string]
    for cell in cells:
      let line = await runCell(cell)
      echo line
      lines.add(line)
    echo "DUP-DONE|sends=", lines.len
    check lines.len == cells.len
