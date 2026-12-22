#!/usr/bin/env python3
"""gen.py: writes the table rows and the measured sentences of the note from the lines of run.sh.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/run.sh.
"""
import html, pathlib, re

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
lines = (root / "notes" / here.name / "evidence" / "results.table.txt").read_text().splitlines()

NAMES = {
    "original": "The test of master",
    "no-wait": "With the patch and 0 ms",
    "wait-1000-ms": "With the patch and 1000 ms",
}
cases = {name: {"records": [], "result": None, "failed": []} for name in NAMES}
for line in lines:
    m = re.match(r"CASE (\S+) (.*)", line)
    if not m:
        continue
    case, rest = cases[m.group(1)], m.group(2)
    record = re.match(r"SELF_RECORD ms=(\d+) is-the-signed-advert=(\w+) services=(.*)", rest)
    result = re.match(r"\[Summary\] 1 tests run \([^)]*\): (\d) OK, (\d) FAILED, 0 SKIPPED", rest)
    if record:
        case["records"].append((int(record[1]), record[2] == "true", record[3].split(",")))
    elif result:
        case["result"] = {("1", "0"): "OK", ("0", "1"): "FAILED"}[result.groups()]
    else:
        case["failed"].append(rest)

yes = {True: "yes", False: "no"}
passed = {"OK": "it passes", "FAILED": "it fails"}
rows = []
for key, name in NAMES.items():
    case = cases[key]
    assert case["result"], key
    result = passed[case["result"]]
    if not case["records"]:
        rows.append(f"    <tr><td>{name}</td><td>not printed</td><td>not printed</td><td>not printed</td><td>{result}</td></tr>")
    for i, (ms, signed, services) in enumerate(case["records"]):
        cells = ", ".join(f"<code>{html.escape(s)}</code>" for s in services if s) or "none"
        rows.append(f"    <tr><td>{name}</td><td>{ms} ms</td><td>{yes[signed]}</td><td>{cells}</td>"
                    f"<td>{result if i == len(case['records']) - 1 else 'no result yet'}</td></tr>")
(here / "rows.html").write_text("\n".join(rows) + "\n")

# The sentences depend on these facts, so the script stops when a run does not give them.
waited, short = cases["wait-1000-ms"], cases["no-wait"]
assert cases["original"]["result"] == "OK" and short["result"] == "OK" and waited["result"] == "FAILED"
assert [r[1] for r in short["records"]] == [False]
assert [r[1] for r in waited["records"]] == [False, True]
after = waited["records"][1][0]
assert "/mix/1.0.0" in waited["records"][1][2] and waited["records"][0][2] == short["records"][0][2] == [""]
(here / "result.html").write_text(
    "{{m d-cases|In the run of this note, the first look at the table that found the signed advert was "
    f"{after} ms after the point where a test of master reads the record. With a wait of 1000 ms at that point, the test fails.}}}}\n")
(here / "why.html").write_text(
    "{{m d-cases|At the point where the test reads the record, the table had a record with no services that was not the signed advert, so the test passed. "
    f"In the run with 1000 ms, the signed advert was there after {after} ms, and it had the service <code>/mix/1.0.0</code>.}}}}\n")
print(after, "ms;", len(rows), "rows")
