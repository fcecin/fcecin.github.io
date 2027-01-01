## A module with a variable that a test of a different module reads.
var otherNames*: seq[string]
for n in 1 .. 3:
  otherNames.add("the name " & $n)
