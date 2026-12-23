#!/usr/bin/env python3
"""gen.py EVIDENCE_COMMIT: writes the tables, the measured sentences and the cited sources of the note.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/count.sh.
EVIDENCE_COMMIT is the commit of this repository that has evidence/count.sh.
"""
import pathlib, re, sys

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
evidence = root / "notes" / here.name / "evidence"
lines = (evidence / "results.table.txt").read_text().splitlines()
LIMIT = 3500
MESSAGE = "[GC] cannot register global variable; too many global variables"


def fields(kind):
    found = []
    for line in lines:
        if line.startswith(kind + " "):
            found.append(dict(re.findall(r"(\w+)=(.*?)(?= \w+=|$)", line)))
    return found


def write(name, text):
    (here / name).write_text(text + "\n")


# The five test programs of logos-delivery.
bundles = {b["program"]: int(b["globals"]) for b in fields("BUNDLE")}
assert len(bundles) == 5 and max(bundles.values()) <= LIMIT
order = sorted(bundles, key=lambda p: -bundles[p])
write("bundles.html", "\n".join(
    f"    <tr><td><code>{p}</code></td><td>{bundles[p]}</td><td>{LIMIT - bundles[p]}</td><td>{(LIMIT - bundles[p]) // 3}</td></tr>"
    for p in order))
first = order[0]
left = LIMIT - bundles[first]

# The small test files.
files = {(f["kind"], f["test"], int(f["tests"])): int(f["globals"]) for f in fields("FILE")}
assert len(files) == 8
rows, cost = [], {}
for kind in ("suite", "procSuite"):
    for test in ("test", "asyncTest"):
        a, b = files[kind, test, 100], files[kind, test, 200]
        assert (b - a) % 100 == 0
        cost[kind, test] = (b - a) // 100
        rows.append(f"    <tr><td><code>{kind}</code></td><td><code>{test}</code></td><td>{a}</td><td>{b}</td><td>{cost[kind, test]}</td></tr>")
assert {cost["suite", t] for t in ("test", "asyncTest")} == {3}
assert {cost["procSuite", t] for t in ("test", "asyncTest")} == {0}
write("files.html", "\n".join(rows))

# The two programs with 1200 tests.
programs = {p["last"]: p for p in fields("PROGRAM")}
bad, good = programs["suite"], programs["procSuite"]
assert int(bad["globals"]) > LIMIT >= int(good["globals"])
assert bad["status"] == "1" and good["status"] == "0" and good["ran"] == "1200" and good["message"] == "none"
assert bad["message"] == MESSAGE and bad["ran"] == "1100"
write("programs.html", "\n".join(
    f"    <tr><td><code>{k}</code></td><td>{p['globals']}</td><td>{p['ran']} of 1200</td><td>{p['status']}</td>"
    f"<td>{'<code>' + p['message'] + '</code>' if p['message'] != 'none' else 'none'}</td></tr>"
    for k, p in (("suite", bad), ("procSuite", good))))

two = fields("TWO")[0]["error"]
assert "redefinition of 'suitePayload'" in two

write("property.html",
      "{{m d-programs|With refc, a test program of logos-delivery stops when it has more than 3500 traced globals, and its later tests do not run.}} "
      "{{m d-files|Each <code>test</code> in a <code>suite</code> adds 3 of them, and a <code>test</code> in a <code>procSuite</code> adds none.}}")
write("result.html",
      f"{{{{m d-bundles|At <code>bf27daa9</code>, the test program <code>{first}</code> has {bundles[first]} traced globals with refc, so {left} are left.}}}} "
      f"{{{{m d-files|A <code>suite</code> uses three for each test, and a <code>procSuite</code> uses none.}}}} "
      f"{{{{m d-programs|A program above the limit ran {bad['ran']} of its 1200 tests and ended with the status {bad['status']}. "
      f"The same tests ran to the end when the last file used a <code>procSuite</code>.}}}} "
      "{{r c-ci|The checks of a normal pull request do not use refc.}}")
write("answer.html",
      f"{{{{m d-bundles|For <code>{first}</code>, the answer is about {left // 3} tests at <code>bf27daa9</code>, when they are in a <code>suite</code>.}}}} "
      "{{m d-files|Tests in a <code>procSuite</code> add nothing to the count.}}")
write("stop.html",
      f"{{{{m d-programs|In the run, the program above the limit ran the {bad['ran']} tests of its first eleven files and no test of the last one.}}}}")
write("cost.html", "{{m d-files|The run gives the same numbers: 3 globals for each test of a <code>suite</code>, and 0 for each test of a <code>procSuite</code>.}}")
write("two.html", f"{{{{m d-two|With two <code>procSuite</code> in one file, the compiler gives the error <code>{two}</code>.}}}}")
write("two-rows.html", f"    <tr><td>two <code>procSuite</code>, with one test in each</td><td><code>{two}</code></td></tr>")

LD = "logos-messaging/logos-delivery@bf27daa9acf6790afe204027ec75d60adea8b93b"
NIM = "nim-lang/Nim@c5c2337564e347bb8252a510c79a74817a670231"
UNITTEST = "status-im/nim-unittest2@19701632b4f287b3012a5e435a9d829b0f66c605"
TESTUTILS = "status-im/nim-testutils@6ce5e5e2301ccbc04b09d27ff78741ff4d352b4d"
SITE = f"fcecin/fcecin.github.io@{sys.argv[1]}:notes/{here.name}/evidence/count.sh"
script = (evidence / "count.sh").read_text().splitlines()


def span(start, end):
    """The lines of count.sh from the one with `start` to the next one with `end`. A bracket is a whole line."""
    a = next(i for i, l in enumerate(script) if start in l)
    b = next(i for i, l in enumerate(script) if i >= a and (l == end if end == "}" else end in l))
    return f"{a + 1}-{b + 1}"


write("cited.html", "\n".join(f"{{{{cite {cid} {ref}}}}}" for cid, ref in [
    ("c-lock-nim", f"{LD}:nimble.lock:4-6"),
    ("c-lock-unittest", f"{LD}:nimble.lock:101-103"),
    ("c-lock-testutils", f"{LD}:nimble.lock:113-115"),
    ("c-limit", f"{NIM}:lib/system/gc_common.nim:461-474"),
    ("c-run-direct", f"{UNITTEST}:unittest2.nim:1129-1142"),
    ("c-compat", f"{UNITTEST}:unittest2.nim:50-78"),
    ("c-test", f"{UNITTEST}:unittest2.nim:1166-1187"),
    ("c-test-vars", f"{UNITTEST}:unittest2.nim:1119-1138"),
    ("c-suite", f"{UNITTEST}:unittest2.nim:895-939"),
    ("c-procsuite", f"{TESTUTILS}:testutils/unittests.nim:7-11"),
    ("c-asynctest", f"{TESTUTILS}:testutils/unittests.nim:13-16"),
    ("c-ci", f"{LD}:.github/workflows/ci.yml:81-109"),
    ("c-makefile", f"{LD}:Makefile:324-331"),
    ("c-count", f"{SITE}:{span('The C code of a refc program', '}')}"),
    ("c-files", f"{SITE}:{span('A test file with one suite', '}')}"),
    ("c-programs", f"{SITE}:{span('A program with 1200 tests', '}')}"),
    ("c-two", f"{SITE}:{span('One file can have only one', '}')}"),
    ("c-runs", f"{SITE}:{span("printf 'bundle", 'echo two')}"),
]))
