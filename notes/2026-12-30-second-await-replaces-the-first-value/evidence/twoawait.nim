## Two `await` in one expression, in several forms. Each line has the form, the value
## of the expression, and the correct value.
import chronos

proc number(n: int): Future[int] {.async.} =
  await sleepAsync(1.milliseconds)
  return n

proc finished(n: int): Future[int] {.async.} =
  return n

proc checked(n: int): Future[int] {.async: (raises: [CancelledError]).} =
  await sleepAsync(1.milliseconds)
  return n

proc text(s: string): Future[string] {.async.} =
  await sleepAsync(1.milliseconds)
  return s

proc truth(b: bool): Future[bool] {.async.} =
  await sleepAsync(1.milliseconds)
  return b

proc f(a, b: int): string = $a & " " & $b

proc show(form, got, correct: string) =
  echo form, "\t", got, "\t", correct

proc main() {.async.} =
  show "await number(3) - await number(1)", $((await number(3)) - (await number(1))), "2"
  show "f(await number(3), await number(1))", f(await number(3), await number(1)), "3 1"
  show "f(await number(3) + 0, await number(1))", f((await number(3)) + 0, await number(1)), "3 1"
  show "f(await checked(3), await checked(1))", f(await checked(3), await checked(1)), "3 1"
  show "f(await finished(3), await finished(1))", f(await finished(3), await finished(1)), "3 1"
  show "(await number(3), await number(1))", $(await number(3), await number(1)), "(3, 1)"
  show "[await number(3), await number(1)]", $[await number(3), await number(1)], "[3, 1]"
  show "await text(\"ab\") & await text(\"cd\")", (await text("ab")) & (await text("cd")), "abcd"
  show "await truth(true) and not await truth(false)",
    $((await truth(true)) and not (await truth(false))), "true"
  show "await truth(false) or not await truth(true)",
    $((await truth(false)) or not (await truth(true))), "false"
  let a = await number(3)
  let b = await number(1)
  show "let a = await number(3); let b = await number(1); f(a, b)", f(a, b), "3 1"

waitFor main()
