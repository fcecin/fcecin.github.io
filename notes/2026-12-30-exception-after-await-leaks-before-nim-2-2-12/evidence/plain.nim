# The same question with no library. An exception comes after the `yield` of an iterator.
import std/strutils

const (Warm, Calls) = (10_000, 100_000)

proc residentKb(): int =
  for line in lines("/proc/self/status"):
    if line.startsWith("VmRSS"): return parseInt(line.splitWhitespace()[1])

proc oneCall() =
  iterator it(): int {.closure.} =
    try:
      yield 1
      raise newException(ValueError, "x")
    except ValueError: discard
  let next = it
  while not finished(next): discard next()

for _ in 0 ..< Warm: oneCall()
GC_fullCollect()
let before = residentKb()
for _ in 0 ..< Calls: oneCall()
GC_fullCollect()
echo "A closure iterator, and except catches the error\t", (residentKb() - before) * 1024 div Calls
