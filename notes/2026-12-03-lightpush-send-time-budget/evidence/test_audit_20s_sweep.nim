{.used.}

## Throwaway measurement for the audit of the 20 s case. It is not a test of
## the train and it does not go to a PR branch. It asserts nothing. It prints
## one line for each cell.
##
## Each cell runs one send through the real `SendService` and the real
## `LightpushSendProcessor`, with the constants of the tree. Peer A is behind a
## TCP proxy that holds each connection for `dial` before it forwards a byte, so
## the dial to A succeeds late. The lightpush handler of A replies after `reply`,
## or never. Peer B replies at once, and the client learns B after the first
## attempt selected A. `age` is the age of the message timestamp at the send.

import std/[strformat, strutils]
import chronos, chronos/transports/stream, testutils/unittests, results, stew/byteutils
import libp2p/[multiaddress, wire]

import
  logos_delivery/waku/waku,
  logos_delivery/waku/waku_node,
  logos_delivery/waku/node/peer_manager,
  logos_delivery/waku/waku_core,
  logos_delivery/api/types,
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
const Never = InfiniteDuration
const TickOffset = chronos.milliseconds(500)
  ## The time from the start of the send service to the send, so the first tick
  ## of `retryLoop` comes `RetryInterval - TickOffset` after the send.

type
  Cell = object
    series: string
    age, dial, reply: Duration

  CellState = ref object
    never: Future[void]
    requestAtA, requestAtB, done: Opt[Moment]
    final: string

var limitPrinted {.threadvar.}: bool

func secs(d: Duration): float =
  return d.nanoseconds.float / 1e9

func show(d: Duration): string =
  return if d == Never: "never" else: fmt"{d.secs:.1f}"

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

proc forward(
    client: StreamTransport, target: TransportAddress, delay: Duration
) {.async: (raises: []).} =
  ## Holds the connection for `delay`, then forwards the bytes both ways.
  var upstream: StreamTransport
  var pumps: seq[Future[void]]
  try:
    await sleepAsync(delay)
    upstream = await connect(target)
    pumps = @[Future[void](pump(client, upstream)), Future[void](pump(upstream, client))]
    discard await one(pumps)
  except CatchableError:
    discard
  try:
    await client.closeWait()
    if not upstream.isNil():
      await upstream.closeWait()
    if pumps.len > 0:
      await allFutures(pumps)
  except CatchableError:
    discard

proc startProxy(target: TransportAddress, delay: Duration): StreamServer =
  proc onConn(
      server: StreamServer, client: StreamTransport
  ) {.async: (raises: []).} =
    await forward(client, target, delay)

  let server = createStreamServer(initTAddress("127.0.0.1:0"), onConn, {ReuseAddr})
  server.start()
  return server

proc predict(c: Cell, window, dialLimit, requestLimit, interval, tau: float): (string, float) =
  ## The time budget of the audit table. Returns the last event and the age of
  ## the message at that event.
  let a = c.age.secs
  let d = c.dial.secs
  var end1: float
  if d >= dialLimit:
    end1 = a + dialLimit
  elif c.reply != Never and c.reply.secs < requestLimit:
    return ("Propagated", a + d + c.reply.secs)
  else:
    end1 = a + d + requestLimit
  if end1 > window:
    return ("Error", end1)
  var t2 = a + tau
  while t2 < end1:
    t2 += interval
  if t2 > window:
    return ("Error", t2)
  return ("Propagated", t2)

proc runCell(c: Cell): Future[string] {.async.} =
  let conf = defaultTestWakuNodeConf().toWakuConf().valueOr:
    raiseAssert error
  let waku = (await Waku.new(conf)).expect("Waku.new")
  (await waku.start()).isOkOr:
    raiseAssert "waku.start: " & error
  waku.node.mountLightPushClient()

  let st = CellState(never: newFuture[void]("never"))

  proc handlerA(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    if st.requestAtA.isNone():
      st.requestAtA = Opt.some(Moment.now())
    if c.reply == Never:
      await st.never
    else:
      await sleepAsync(c.reply)
    return lightpushSuccessResult(1)

  proc handlerB(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    if st.requestAtB.isNone():
      st.requestAtB = Opt.some(Moment.now())
    return lightpushSuccessResult(1)

  var nodes: seq[WakuNode]
  for handler in [PushRequestHandler(handlerA), PushRequestHandler(handlerB)]:
    let node = newTestWakuNode(generateSecp256k1Key(), parseIpAddress("127.0.0.1"))
    node.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
      raiseAssert "mountMetadata: " & error
    node.wakuLightPush = await newTestWakuLightpushNode(node.switch, handler)
    await node.start()
    nodes.add(node)
  let nodeA = nodes[0]
  let nodeB = nodes[1]

  let targetA = initTAddress(nodeA.switch.peerInfo.listenAddrs[0]).expect("address of A")
  let proxy = startProxy(targetA, c.dial)
  let infoA = nodeA.peerInfo.toRemotePeerInfo()
  infoA.addrs = @[MultiAddress.init(proxy.localAddress()).expect("proxy address")]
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
  let serviceStart = Moment.now()
  service.startSendService()
  await sleepAsync(TickOffset)

  let msg = WakuMessage(
    contentTopic: "/test/1/audit-20s/proto",
    payload: c.series.toBytes(),
    timestamp: getNowInNanosecondTime() - c.age.nanoseconds,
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

  var connectedA, failedA: Opt[Moment]
  let giveUp = Moment.now() + chronos.seconds(45)
  while st.done.isNone() and Moment.now() < giveUp:
    if connectedA.isNone() and waku.node.switch.isConnected(infoA.peerId):
      connectedA = Opt.some(Moment.now())
    if failedA.isNone() and waku.node.peerManager.hasFailedRequest(infoA.peerId):
      failedA = Opt.some(Moment.now())
    await sleepAsync(chronos.milliseconds(5))
  if failedA.isNone() and waku.node.peerManager.hasFailedRequest(infoA.peerId):
    failedA = Opt.some(Moment.now())

  # The age of the message at a moment of the cell.
  proc ageAt(at: Opt[Moment]): string =
    return
      if at.isSome():
        fmt"{c.age.secs + (at.get() - sent).secs:6.2f}"
      else:
        "     -"

  let tau = (RetryInterval - (sent - serviceStart)).secs
  let (wantEvent, wantAge) = predict(
    c,
    DeliveryWindow.secs,
    DefaultDialTimeout.secs,
    waku.node.wakuLightpushClient.pushRequestTimeout.secs,
    RetryInterval.secs,
    tau,
  )
  if not limitPrinted:
    limitPrinted = true
    echo "SWEEP-CONST|pushRequestTimeout=",
      waku.node.wakuLightpushClient.pushRequestTimeout.secs, "|address of A=",
      nodeA.switch.peerInfo.listenAddrs[0], "|proxy=", infoA.addrs[0]
  let gotEvent = if st.done.isSome(): st.final else: "no event in 45 s"
  let gotAge =
    if st.done.isSome():
      c.age.secs + (st.done.get() - sent).secs
    else:
      -1.0
  let match = gotEvent.startsWith(wantEvent) and abs(gotAge - wantAge) < 0.3
  let line =
    fmt"SWEEP|{c.series:<2}|{c.age.show:>5}|{c.dial.show:>5}|{c.reply.show:>5}|" &
    fmt"{tau:5.2f}|{ageAt(connectedA)}|{ageAt(st.requestAtA)}|{ageAt(failedA)}|" &
    fmt"{ageAt(st.requestAtB)}|{task.tryCount:>2}|{gotAge:6.2f}|{wantAge:6.2f}|" &
    fmt"{wantEvent:<10}|{match}|{gotEvent}|enqueue={enqueued.isOk()}"

  await service.stopSendService()
  await MessagePropagatedEvent.dropListener(waku.brokerCtx, propagatedListener)
  await MessageErrorEvent.dropListener(waku.brokerCtx, errorListener)
  st.never.complete()
  for node in nodes:
    await node.stop()
  proxy.stop()
  await proxy.closeWait()
  discard await waku.stop()
  return line

suite "Audit of the 20 s case (measurement, no assertion)":
  asyncTest "sweep of the dial delay, the reply delay and the age at the send":
    func ms(n: int): Duration =
      return chronos.milliseconds(n)

    var cells: seq[Cell]
    # Series A. A never replies. The dial delay changes.
    for dial in [0, 2000, 4000, 4300, 4700, 5500, 8000, 9500, 10500]:
      cells.add(Cell(series: "A", age: ms(0), dial: ms(dial), reply: Never))
    # Series B. A replies late.
    cells.add(Cell(series: "B", age: ms(0), dial: ms(0), reply: ms(9500)))
    cells.add(Cell(series: "B", age: ms(0), dial: ms(8000), reply: ms(9000)))
    cells.add(Cell(series: "B", age: ms(0), dial: ms(6000), reply: ms(10500)))
    # Series C. A never replies and the dial has no delay. The age changes.
    for age in [4300, 4700, 10000]:
      cells.add(Cell(series: "C", age: ms(age), dial: ms(0), reply: Never))
    cells.add(Cell(series: "C", age: ms(10000), dial: ms(0), reply: ms(1000)))

    echo "SWEEP-CONST|DeliveryWindow=", DeliveryWindow.secs, "|RetryInterval=",
      RetryInterval.secs, "|DefaultDialTimeout=", DefaultDialTimeout.secs,
      "|StoreValidationWindow=", StoreValidationWindow.secs
    echo "SWEEP-HEAD|series|age|dial|reply|tau|A connected|A got request|" &
      "A failed request|B got request|tries|last event at|predicted at|predicted|match|last event"
    var lines: seq[string]
    for cell in cells:
      let line = await runCell(cell)
      echo line
      lines.add(line)
    echo "SWEEP-DONE|cells=", lines.len
    check lines.len == cells.len
