## Three hundred threads of C code, one after the other. Each makes a value of about 1 MiB.
## `-d:down` lets each thread call `tearDownForeignThreadGc` at its end.
import std/[strutils, strscans]

proc enter() {.exportc, cdecl.} =
  setupForeignThreadGc()
  var numbers = newSeq[int](0)
  for i in 1 .. 100_000: numbers.add i
  doAssert numbers.len == 100_000
  when defined(down): tearDownForeignThreadGc()
proc runThreads() {.importc, cdecl.}

{.emit: """
#include <pthread.h>
extern void enter(void);
static void *thread(void *none) { enter(); return none; }
void runThreads(void) {
  for (int i = 0; i < 300; i++) { pthread_t t; pthread_create(&t, 0, thread, 0); pthread_join(t, 0); }
}
""".}
runThreads()
for line in lines("/proc/self/status"):
  var kilobytes: int
  if scanf(line, "VmRSS:$s$i", kilobytes): echo kilobytes div 1024
