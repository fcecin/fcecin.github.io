## Each form gives the text of a future. The parameter of the program selects the form.
import std/os
import chronos

proc text(): Future[string] {.async.} =
  await sleepAsync(1.milliseconds)
  return "the correct" & " value"

proc after() = discard

proc deferWaitFor(): string =
  defer: after()
  waitFor text()

proc deferVariableWaitFor(): string =
  defer: after()
  let future = text()
  waitFor future

proc deferRead(): string =
  defer: after()
  let future = text()
  discard waitFor future.withTimeout(1.seconds)
  future.read()

proc blockDeferWaitFor(): string =
  let value = block:
    defer: after()
    waitFor text()
  value

proc deferReturnWaitFor(): string =
  defer: after()
  return waitFor text()

proc deferResultWaitFor(): string =
  defer: after()
  result = waitFor text()

proc deferLetWaitFor(): string =
  defer: after()
  let value = waitFor text()
  value

proc finallyWaitFor(): string =
  try: waitFor text()
  finally: after()

proc onlyWaitFor(): string =
  waitFor text()

proc deferAwait(): Future[string] {.async.} =
  defer: after()
  await text()

proc deferAwaitTwice(): Future[string] {.async.} =
  defer: await sleepAsync(1.milliseconds)
  await text()

proc deferAwaitReturn(): Future[string] {.async.} =
  defer: await sleepAsync(1.milliseconds)
  return await text()

case paramStr(1)
of "defer: after(); waitFor text()": echo deferWaitFor()
of "defer: after(); let future = text(); waitFor future": echo deferVariableWaitFor()
of "defer: after(); let future = text(); ...; future.read()": echo deferRead()
of "let value = block: defer: after(); waitFor text()": echo blockDeferWaitFor()
of "defer: after(); return waitFor text()": echo deferReturnWaitFor()
of "defer: after(); result = waitFor text()": echo deferResultWaitFor()
of "defer: after(); let value = waitFor text(); value": echo deferLetWaitFor()
of "try: waitFor text() finally: after()": echo finallyWaitFor()
of "waitFor text()": echo onlyWaitFor()
of "defer: after(); await text()": echo waitFor deferAwait()
of "defer: await sleepAsync(...); await text()": echo waitFor deferAwaitTwice()
of "defer: await sleepAsync(...); return await text()": echo waitFor deferAwaitReturn()
else: quit("no such form", 2)
