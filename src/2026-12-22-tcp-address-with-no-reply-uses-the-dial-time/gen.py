#!/usr/bin/env python3
"""gen.py: writes the table rows and the measured sentences of the note from the lines of run.sh.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/run.sh.
"""
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
lines = (root / "notes" / here.name / "evidence" / "results.table.txt").read_text().splitlines()

DEAD = {"no-reply": "gives no reply", "refused": "refuses the connection"}
dials = {}
for line in lines:
    m = re.match(r"DIAL call=(\S+) dead=(\S+) place=(\w+) same-order-at-the-peer=(\w+) connected=(\w+) ms=(\d+)$", line)
    if m:
        call, dead, place, order, connected, ms = m.groups()
        assert (call, dead, place) not in dials
        dials[call, dead, place] = (order == "true", connected == "true", int(ms))
assert len(dials) == 8, len(dials)
assert all(order for order, _, _ in dials.values())
assert any(line.startswith("[Summary] 1 tests run") and " 1 OK, 0 FAILED" in line for line in lines)

rows = []
for call in ("connectPeer", "switch.connect"):
    for dead, text in DEAD.items():
        for place in ("last", "first"):
            order, connected, ms = dials[call, dead, place]
            yes = lambda value: "yes" if value else "no"
            rows.append(
                f"    <tr><td><code>{call}</code></td><td>{text}</td><td>{place}</td>"
                f"<td>{yes(order)}</td><td>{yes(connected)}</td><td>{ms} ms</td></tr>"
            )
(here / "rows.html").write_text("\n".join(rows) + "\n")

silent = {call: dials[call, "no-reply", "first"] for call in ("connectPeer", "switch.connect")}
assert not any(connected for _, connected, _ in silent.values())
others = [value for key, value in dials.items() if key[1:] != ("no-reply", "first")]
assert len(others) == 6 and all(connected for _, connected, _ in others)
seconds = lambda ms: f"{ms / 1000:.1f} s"
slowest = max(ms for _, _, ms in others)
(here / "result.html").write_text(
    "{{m d-dials|In the run of this note, a peer had a good address after a TCP address that gives no reply. "
    f"<code>connectPeer</code> failed after {seconds(silent['connectPeer'][2])}, and "
    f"<code>switch.connect</code> of libp2p failed after {seconds(silent['switch.connect'][2])}. "
    f"Each of the {len(others)} other calls connected in {slowest} ms or less. "
    "In these calls, the good address was first, or the dead address refused the connection.}}\n"
)
