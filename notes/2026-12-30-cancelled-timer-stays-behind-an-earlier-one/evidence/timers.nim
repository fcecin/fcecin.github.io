# How many entries does the timer heap of Chronos hold after many waits that ended early?
import std/heapqueue
import chronos

const Waits = 10_000

proc held(): int = getThreadDispatcher().timers.len

proc turn() =
  # A callback that is ready, so that `poll` does not block.
  callSoon(proc(udata: pointer) {.gcsafe, raises: [].} = discard)
  poll()

proc cancelledSleep() {.async: (raises: []).} =
  await sleepAsync(5.minutes).cancelAndWait()

proc reply(): Future[int] {.async: (raises: [CancelledError]).} =
  await sleepAsync(ZeroDuration)
  1

proc run(wait, live: string, other: Duration, once: proc() {.gcsafe.}) =
  let timer = if other == ZeroDuration: nil else: sleepAsync(other)
  for _ in 0 ..< Waits: once()
  turn()
  let during = held()
  if not timer.isNil: waitFor timer.cancelAndWait()
  turn()
  echo wait, "\t", live, "\t", during, "\t", held()

for (live, other) in [("none", ZeroDuration), ("1 minute", 1.minutes), ("1 hour", 1.hours)]:
  run("sleepAsync(5.minutes) with a cancel", live, other, proc() = waitFor cancelledSleep())
  run("reply().wait(5.minutes)", live, other, proc() = discard waitFor reply().wait(5.minutes))
