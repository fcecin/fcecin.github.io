## The same property with no library.
type Box = ref object
  text: string

proc make(): Box = Box(text: "the correct" & " value")
proc view(box: Box): lent string = box.text
proc after() = discard

proc last(): string =
  defer: after()
  view(make())

echo last()
