## A thread of C code calls a procedure of Nim that makes a value. `-d:form=NAME` selects the calls
## of `setupForeignThreadGc` and `tearDownForeignThreadGc` around it.
const form {.strdefine.} = ""

proc setUp() {.exportc, cdecl.} = setupForeignThreadGc()
proc tearDown() {.exportc, cdecl.} = tearDownForeignThreadGc()
proc work(n: cint): cint {.exportc, cdecl.} =
  var numbers = newSeq[int](0)
  for i in 1 .. n: numbers.add i
  cint(numbers.len)
proc runThread(form: cstring): cint {.importc, cdecl.}

{.emit: """
#include <pthread.h>
#include <string.h>
extern void setUp(void); extern void tearDown(void); extern int work(int);
static void *thread(void *form) {
  int n = 0;
  if (!strcmp(form, "none")) n = work(1000) + work(1000);
  if (!strcmp(form, "each")) { setUp(); n = work(1000); tearDown(); setUp(); n += work(1000); tearDown(); }
  if (!strcmp(form, "once")) { setUp(); n = work(1000) + work(1000); tearDown(); }
  if (!strcmp(form, "only-setup")) { setUp(); n = work(1000); setUp(); n += work(1000); }
  if (!strcmp(form, "after-down")) { setUp(); n = work(1000); tearDown(); n += work(1000); }
  if (!strcmp(form, "nested")) { setUp(); setUp(); n = work(1000); tearDown(); n += work(1000); tearDown(); }
  return (void *)(long)n;
}
int runThread(char *form) {
  pthread_t t; void *result = 0;
  pthread_create(&t, 0, thread, form);
  pthread_join(t, &result);
  return (int)(long)result;
}
""".}

proc inside(n: ptr cint) {.thread.} =
  ## A thread that Nim made. A callback in this thread uses the two calls.
  setUp(); n[] = work(1000); tearDown(); n[] += work(1000)

var total: cint
when form == "main":
  setUp(); total = work(1000); tearDown(); total += work(1000)
elif form == "nim-thread":
  var nimThread: Thread[ptr cint]
  createThread(nimThread, inside, addr total)
  joinThread(nimThread)
else:
  total = runThread(form)
stdout.write form, " ", total, "\n"
