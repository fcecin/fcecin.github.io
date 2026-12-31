# The memory that stays in use after many calls of an async procedure, in bytes for a call.
import std/strutils
import chronos

const (Warm, Calls) = (10_000, 100_000)

type Gate = Future[void].Raising([CancelledError])

proc residentKb(): int {.raises: [].} =
  try:
    for line in lines("/proc/self/status"):
      if line.startsWith("VmRSS"): return parseInt(line.splitWhitespace()[1])
  except CatchableError: discard

proc waits(g: Gate) {.async: (raises: [CancelledError]).} = await g
proc catches(g: Gate) {.async: (raises: []).} =
  try: await g
  except CancelledError: discard
proc cleans(g: Gate) {.async: (raises: [CancelledError]).} =
  try: await g
  finally: await noCancel sleepAsync(ZeroDuration)
proc raisesAgain(g: Gate) {.async: (raises: [CancelledError]).} =
  try: await g
  except CancelledError as e: raise e
proc fails(g: Gate) {.async: (raises: [CancelledError, ValueError]).} =
  await g
  raise newException(ValueError, "no route")
proc failsFirst(g: Gate) {.async: (raises: [ValueError]).} =
  raise newException(ValueError, "no route")

template measure(name: string, stop: static bool, call: untyped) =
  block:
    proc oneCall() =
      let g {.inject.} = Gate.init("gate")
      let f = call
      when stop: f.cancelSoon()
      else: g.complete()
      while not f.finished(): poll()
    for _ in 0 ..< Warm: oneCall()
    GC_fullCollect()
    let before = residentKb()
    for _ in 0 ..< Calls: oneCall()
    GC_fullCollect()
    echo name, "\t", (residentKb() - before) * 1024 div Calls

measure("The await completes", false, waits(g))
measure("An error before the first await", false, failsFirst(g))
measure("An error after an await", false, fails(g))
measure("A cancel ends the procedure", true, waits(g))
measure("A cancel, and except catches it", true, catches(g))
measure("A cancel, and finally does cleanup", true, cleans(g))
measure("A cancel, and except raises it again", true, raisesAgain(g))
