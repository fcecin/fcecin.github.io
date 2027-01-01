## Show the value of the C macro LEVEL in this module and in the C file of a pragma.
import flags
{.compile: "part.c".}
proc levelOfPart(): cint {.importc: "level_of_part".}
var level {.importc: "LEVEL", nodecl.}: cint
echo level, " ", levelOfPart()
