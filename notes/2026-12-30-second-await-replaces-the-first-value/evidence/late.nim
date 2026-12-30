## The same property with no library. A closure iterator reads a field through a
## function with the result type `lent int` or `int`, before and after a `yield`.
## Each line has the result type, the value, and the kind of node that the compiler
## has for a parameter that is a call of the function.
import std/macros

type Box = ref object
  value: int

proc asReference(b: Box): lent int = b.value
proc asCopy(b: Box): int = b.value

template take(read, slot, box: untyped): int =
  slot = box
  yield
  read(slot)

proc f(a, b: int): string = $a & " " & $b

macro kindOfParameter(call: typed): string =
  newLit($call[1].kind)

iterator reference() {.closure.} =
  var slot: Box
  echo "lent int\t", f(take(asReference, slot, Box(value: 3)), take(asReference, slot, Box(value: 1))),
    "\t", kindOfParameter(f(asReference(slot), 1))

iterator copy() {.closure.} =
  var slot: Box
  echo "int\t", f(take(asCopy, slot, Box(value: 3)), take(asCopy, slot, Box(value: 1))),
    "\t", kindOfParameter(f(asCopy(slot), 1))

for step in [reference, copy]:
  while not finished(step): step()
