## Two `await` with different types in one expression. The parameter selects the order.
import std/os
import chronos

proc number(n: int): Future[int] {.async.} =
  await sleepAsync(1.milliseconds)
  return n

proc text(s: string): Future[string] {.async.} =
  await sleepAsync(1.milliseconds)
  return s

proc intFirst(a: int, b: string): string = $a & " " & b
proc textFirst(a: string, b: int): string = a & " " & $b

proc main(order: string) {.async.} =
  if order == "int first":
    echo intFirst(await number(3), await text("ab"))
  else:
    echo textFirst(await text("ab"), await number(3))

waitFor main(paramStr(1))
