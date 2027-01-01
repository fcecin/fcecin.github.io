## Import this module before the first module that imports unittest2. Its exit procedure is then
## the first one of the list, so it runs after the tests, and it gives the status of the tests.
import std/exitprocs
addExitProc(proc () = quit(getProgramResult()))
