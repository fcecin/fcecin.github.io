## Print the first 8 bytes that `RAND_bytes` of BoringSSL gives in a new process.
import std/strutils
import boringssl
var bytes: array[8, uint8]
doAssert RAND_bytes(addr bytes[0], csize_t(bytes.len)) == 1
for b in bytes: stdout.write b.toHex
echo ""
