# Do loops with a short period keep the cancelled timers of long waits in the heap?
import std/[heapqueue, strutils]
import chronos

const
  Waits = 10_000
  Period = 200.milliseconds

proc held(): int = getThreadDispatcher().timers.len

proc turn() =
  # A callback that is ready, so that `poll` does not block.
  callSoon(proc(udata: pointer) {.gcsafe, raises: [].} = discard)
  poll()

proc turnsFor(d: Duration) =
  let ending = Moment.now() + d
  while Moment.now() < ending: turn()

proc periodic(first: Duration) {.async: (raises: [CancelledError]).} =
  await sleepAsync(first)
  while true: await sleepAsync(Period)

for loops in 0 .. 2:
  # The loops have the same period, and they start at different times in it.
  var running: seq[Future[void].Raising([CancelledError])]
  for i in 0 ..< loops: running.add(periodic(Period * (i + 1) div loops))
  for _ in 0 ..< Waits: sleepAsync(5.minutes).cancelSoon()
  turn()
  let atOnce = held()
  turnsFor(Period * 5)
  echo loops, "\t", atOnce, "\t", held()
  for loop in running: waitFor loop.cancelAndWait()
  turn()
  doAssert held() == 0
