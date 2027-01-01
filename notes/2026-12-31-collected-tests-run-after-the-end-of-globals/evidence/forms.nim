## Each form of a variable that a test reads. `-d:form=NAME` selects one.
import unittest2

const form {.strdefine.} = ""

type Node = ref object
  name: string

proc make(): seq[string] =
  ## The values are not in the program as literals, so they have memory of their own.
  for n in 1 .. 3:
    result.add("the name " & $n)

const Expected = @["the name 1", "the name 2", "the name 3"]

template tests(read: untyped) =
  suite "a variable":
    test "its value":
      check read == Expected

when form == "a variable of the module":
  var names = make()
  tests names
elif form == "a let of the module":
  let names = make()
  tests names
elif form == "a ref object of the module":
  let node = Node(name: make()[2])
  tests @[Expected[0], Expected[1], node.name]
elif form == "a variable of a different module":
  import other
  tests otherNames
elif form == "a variable of the suite":
  suite "a variable":
    var names = make()
    test "its value":
      check names == Expected
elif form == "a variable of setup":
  suite "a variable":
    setup:
      var names = make()
    test "its value":
      check names == Expected
elif form == "a variable of the test":
  suite "a variable":
    test "its value":
      var names = make()
      check names == Expected
elif form == "a variable with threadvar":
  var names {.threadvar.}: seq[string]
  names = make()
  tests names
elif form == "a variable with cursor":
  var names {.cursor.} = make()
  tests names
elif form == "a const of the module":
  const names = make()
  tests names
elif form == "a number of the module":
  var count = make().len
  tests Expected[0 ..< count]

when defined(withQuit):
  quit(0)
