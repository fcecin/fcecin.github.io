{.used.}

## A measurement for a note. It asserts nothing, and it prints one line for each result.
##
## The first test counts which peer `selectPeer` returns in 1000 selections, with one
## connected lightpush peer and four lightpush peers with no connection.
##
## The second test runs eight sends through the real `SendService` and the real
## `LightpushSendProcessor`, with the constants of the tree. The client is an Edge
## node. Peer A is connected, and
## its lightpush handler answers each request with the error "no peers to relay".
## Peer B has no connection, and its lightpush handler accepts each request.

import std/[strformat, strutils]
import chronos, testutils/unittests, results, stew/byteutils
import libp2p/multiaddress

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
const TickOffset = chronos.milliseconds(500)
  ## The time from the start of the send service to the send, so the first tick
  ## of `retryLoop` comes `RetryInterval - TickOffset` after the send.

func secs(d: Duration): float =
  return d.nanoseconds.float / 1e9

template noRelayPeerError(): WakuLightPushResult =
  ## The error of a lightpush service that has no relay peer for the shard.
  when compiles(
    lighpushErrorResult(
      LightPushErrorCode.NO_PEERS_TO_RELAY, "", PublishLocalErrorCode.NoRelayPeer
    )
  ):
    lighpushErrorResult(
      LightPushErrorCode.NO_PEERS_TO_RELAY, "No peers for topic, skipping publish",
      PublishLocalErrorCode.NoRelayPeer,
    )
  else:
    lighpushErrorResult(
      LightPushErrorCode.NO_PEERS_TO_RELAY, "No peers for topic, skipping publish"
    )

type Peers = ref object
  requestsToA, requestsToB: int
  nodeA, nodeB: WakuNode
  infoA, infoB: RemotePeerInfo

proc newClient(): Future[Waku] {.async.} =
  # An Edge node has no relay, so only a send connects it to a lightpush peer.
  let conf = defaultTestWakuNodeConf(mode = LogosDeliveryMode.Edge).toWakuConf().valueOr:
      raiseAssert error
  let waku = (await Waku.new(conf)).expect("Waku.new")
  (await waku.start()).isOkOr:
    raiseAssert "waku.start: " & error
  waku.node.mountLightPushClient()
  return waku

proc newPeers(waku: Waku): Future[Peers] {.async.} =
  ## Starts A and B, adds them to the peer store of the client, and connects the client to A.
  let peers = Peers()

  proc handlerA(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    inc peers.requestsToA
    return noRelayPeerError()

  proc handlerB(
      peerId: PeerId, pubsubTopic: PubsubTopic, message: WakuMessage
  ): Future[WakuLightPushResult] {.async.} =
    inc peers.requestsToB
    return lightpushSuccessResult(1)

  var nodes: seq[WakuNode]
  for handler in [PushRequestHandler(handlerA), PushRequestHandler(handlerB)]:
    let node = newTestWakuNode(generateSecp256k1Key(), parseIpAddress("127.0.0.1"))
    node.mountMetadata(TestClusterId, @[0'u16]).isOkOr:
      raiseAssert "mountMetadata: " & error
    node.wakuLightPush = await newTestWakuLightpushNode(node.switch, handler)
    await node.start()
    nodes.add(node)
  peers.nodeA = nodes[0]
  peers.nodeB = nodes[1]
  peers.infoA = peers.nodeA.peerInfo.toRemotePeerInfo()
  peers.infoA.protocols = @[WakuLightPushCodec]
  peers.infoB = peers.nodeB.peerInfo.toRemotePeerInfo()
  peers.infoB.protocols = @[WakuLightPushCodec]

  let peerStore = waku.node.switch.peerStore
  for info in [peers.infoA, peers.infoB]:
    peerStore.addPeer(info)
    peerStore.setShardInfo(info.peerId, @[0'u16])
  if not await waku.node.peerManager.connectPeer(peers.infoA):
    raiseAssert "the client did not connect to A"
  return peers

suite "Note: the order of peer selection (measurement, no assertion)":
  asyncTest "which peer is first in 1000 selections":
    let waku = await newClient()
    let peers = await newPeers(waku)
    let pm = waku.node.peerManager
    let peerStore = waku.node.switch.peerStore
    for _ in 0 ..< 3:
      let info = RemotePeerInfo.init(
        PeerId.init(generateSecp256k1Key()).tryGet(),
        @[MultiAddress.init("/ip4/127.0.0.1/tcp/1").tryGet()],
        protocols = @[WakuLightPushCodec],
      )
      peerStore.addPeer(info)
      peerStore.setShardInfo(info.peerId, @[0'u16])

    proc count(label: string) =
      var first = 0
      for _ in 0 ..< 1000:
        let selected = pm.selectPeer(WakuLightPushCodec, Opt.some(Shard))
        if selected.isSome() and selected.get().peerId == peers.infoA.peerId:
          inc first
      echo "ORDER|", label, "|", first, "|1000"

    echo "ORDER-HEAD|state|selections that return the connected peer|selections"
    count("one connected peer and four peers with no connection")
    when compiles(pm.recordFailedRequest(peers.infoA.peerId)):
      pm.recordFailedRequest(peers.infoA.peerId)
      count("the same peers, after a failed request to the connected peer")
    else:
      echo "ORDER|the same peers, after a failed request to the connected peer|" &
        "this code has no record of a failed request|"

    for node in [peers.nodeA, peers.nodeB]:
      await node.stop()
    discard await waku.stop()

  asyncTest "eight sends with a connected peer that fails each request":
    echo "SEND-CONST|DeliveryWindow=",
      DeliveryWindow.secs, "|RetryInterval=", RetryInterval.secs
    echo "SEND-HEAD|send|requests to A|requests to B|attempts|last event at|last event"
    var lines = 0
    for n in 1 .. 8:
      let waku = await newClient()
      let peers = await newPeers(waku)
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
      let errorListener =
        MessageErrorEvent.listen(waku.brokerCtx, onError).expect("listen")

      let manager =
        RateLimitManager.new(DefaultRateLimitConfig).expect("RateLimitManager.new")
      # Store validation is off, so the last event is the propagation or the error.
      let service = SendService
        .new(false, waku, manager, LightpushSendProcessor.new(waku, waku.brokerCtx))
        .expect("SendService.new")
      service.startSendService()
      await sleepAsync(TickOffset)

      let msg = WakuMessage(
        contentTopic: "/test/1/note-order/proto",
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
      let giveUp = Moment.now() + chronos.seconds(30)
      while done.isNone() and Moment.now() < giveUp:
        await sleepAsync(chronos.milliseconds(5))

      let at =
        if done.isSome():
          fmt"{(done.get() - sent).secs:6.2f}"
        else:
          "     -"
      let event = if done.isSome(): final else: "no event in 30 s"
      echo fmt"SEND|{n}|{peers.requestsToA}|{peers.requestsToB}|{task.tryCount}|{at}|{event}"
      inc lines

      await service.stopSendService()
      await MessagePropagatedEvent.dropListener(waku.brokerCtx, propagatedListener)
      await MessageErrorEvent.dropListener(waku.brokerCtx, errorListener)
      for node in [peers.nodeA, peers.nodeB]:
        await node.stop()
      discard await waku.stop()
    echo "SEND-DONE|sends=", lines
    check lines == 8
