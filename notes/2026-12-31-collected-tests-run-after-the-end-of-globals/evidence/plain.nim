## The same sequence with no test library.
import std/exitprocs

var names: seq[string]
for n in 1 .. 3:
  names.add("the name " & $n)

proc show() {.noconv.} =
  echo names == @["the name 1", "the name 2", "the name 3"]

addExitProc(show)
when defined(withQuit):
  quit(0)
