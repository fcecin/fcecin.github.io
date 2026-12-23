#!/usr/bin/env python3
"""gen.py: writes the table rows and the measured sentences of the note from the lines of run.sh.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/run.sh.
"""
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
lines = (root / "notes" / here.name / "evidence" / "results.table.txt").read_text().splitlines()

HANDLER = {"returns": "returns at once", "waits": "waits up to 3 s for the address"}
LOOK_TIME = "6 s"  # `TestTime` of the test
runs = {}
for line in lines:
    m = re.match(r"REPORT service=(\w+) peers=(\d) handler=(\w+) at-the-report=(\w+)"
                 r" at-the-end-of-the-handler=(\w+) ms-after-the-report=(\S+)$", line)
    if m:
        service, peers, handler, report, end, time = m.groups()
        assert (service, peers, handler) not in runs
        runs[service, peers, handler] = (report == "true", end == "true", None if time == "none" else float(time))
order = [("v1", "4", "returns"), ("v1", "4", "waits"), ("v1", "3", "returns"),
         ("v2", "4", "returns"), ("v2", "4", "waits")]
assert sorted(runs) == sorted(order)
assert any(line.startswith("[Summary] 1 tests run") and " 1 OK, 0 FAILED" in line for line in lines)

yes = lambda value: "yes" if value else "no"
rows = []
for key in order:
    service, peers, handler = key
    report, end, time = runs[key]
    after = f"{time} ms" if time is not None else f"not in {LOOK_TIME}"
    rows.append(f"    <tr><td>AutoNAT {service}</td><td>{peers}</td><td>{HANDLER[handler]}</td>"
                f"<td>{yes(report)}</td><td>{yes(end)}</td><td>{after}</td></tr>")
(here / "rows.html").write_text("\n".join(rows) + "\n")

assert not any(report for report, _, _ in runs.values())
quick = [runs[key][2] for key in (("v1", "4", "returns"), ("v2", "4", "returns"), ("v2", "4", "waits"))]
_, seen, late = runs["v1", "4", "waits"]
assert max(quick) < 50 and not seen and 3000 <= late < 3050
assert runs["v2", "4", "waits"][1] and runs["v1", "3", "returns"][2] is None
(here / "result.html").write_text(
    f"{{{{m d-reports|In each of the {len(runs)} cases of the run, the list <code>peerInfo.addrs</code> did not have the "
    f"public address at the first report of <code>Reachable</code>. With four peers, the address came between "
    f"{min(quick)} ms and {max(quick)} ms after the report, except in one case. In that case, a handler of AutoNAT v1 waited 3 s "
    f"for the address and did not get it, and the address came {late} ms after the report. With three peers, the address did "
    f"not come in {LOOK_TIME}.}}}}\n")
(here / "three-peers.html").write_text(
    f"{{{{m d-reports|In the run with three peers, the report came, and the address did not come in the {LOOK_TIME} after it.}}}}\n")
(here / "v2-waits.html").write_text(
    f"{{{{m d-reports|In the run, a handler of AutoNAT v2 that waited got the address, "
    f"which came {runs['v2', '4', 'waits'][2]} ms after the report.}}}}\n")
