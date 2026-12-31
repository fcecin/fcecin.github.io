## Print the seeder that BearSSL selects, and the first bytes of a new random source.
import std/strutils
import bearssl/rand

var name: cstring
discard prngSeederSystem(cast[cstringArray](addr name))
let rng = HmacDrbgContext.new()
doAssert rng != nil
var bytes: array[8, byte]
rng[].generate(bytes)
var text = ""
for b in bytes:
  text.add(b.toHex.toLowerAscii)
echo name, "\t", text
