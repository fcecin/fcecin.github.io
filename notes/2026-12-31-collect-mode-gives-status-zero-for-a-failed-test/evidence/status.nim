## One test for each way to fail. `-d:form=NAME` selects one.
when defined(remedy):
  import failstatus
import unittest2

const form {.strdefine.} = ""

suite "one test":
  test "the test":
    let two = 1 + 1
    when form == "a check that is true":
      check two == 2
    elif form == "a check that is false":
      check two == 3
    elif form == "a call of fail":
      fail()
    elif form == "an exception":
      if two == 2: raise newException(ValueError, "this test fails")
    elif form == "a require that is false":
      require two == 3
