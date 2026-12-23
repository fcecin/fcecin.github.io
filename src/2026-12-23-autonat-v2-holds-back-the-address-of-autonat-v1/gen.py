#!/usr/bin/env python3
"""gen.py: writes the table rows and the measured sentences of the note from the lines of run.sh.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/run.sh.
"""
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
lines = (root / "notes" / here.name / "evidence" / "results.table.txt").read_text().splitlines()

ORDER = ["start-autonat-v2", "start-autonat-v2-with-a-mapper", "connect-to-a-v2-peer", "stop-autonat-v2"]
LABEL = {
    ORDER[0]: ("AutoNAT v1", "a start of AutoNAT v2, and one update"),
    ORDER[1]: ("AutoNAT v1, and one more mapper", "a start of AutoNAT v2, and one update"),
    ORDER[2]: ("AutoNAT v1 and v2", "a connection to a peer that supports AutoNAT v2"),
    ORDER[3]: ("AutoNAT v1 and v2", "a stop of AutoNAT v2"),
}
runs = {change: {} for change in ORDER}
for line in lines:
    m = re.match(r"(BEFORE|STARTED|AFTER|LATER) (\S+) (.*)$", line)
    if m:
        moment, change, rest = m.groups()
        assert moment not in runs[change], line
        runs[change][moment] = dict(field.split("=", 1) for field in rest.split())
assert any(line.startswith("[Summary] 1 tests run") and " 1 OK, 0 FAILED" in line for line in lines)
files = [int(line.split("=")[1]) for line in lines if line.startswith("FILES with-autonatv2=")]
assert files == [0]


def address(text):
    """The kind of the only address of a list."""
    if text == "empty":
        return "empty"
    assert "+" not in text  # one address
    kind = {"10.0.": "private", "1.2.": "public"}
    ip = text.removeprefix("/ip4/")
    return next(name for start, name in kind.items() if ip.startswith(start))


def answer(text):
    return {"reachable": "can dial", "not-reachable": "cannot dial"}[text]


def state(change, moment):
    run = runs[change][moment]
    return f"{address(run['list'])}, {answer(run['answer'])}"


def reports(text):
    return "none" if text == "none" else ", ".join(f"<code>{one}</code>" for one in text.split(","))


def lists(text):
    return "no change" if text == "none" else ", ".join(address(one) for one in text.split(","))


rows = []
for change in ORDER:
    services, label = LABEL[change]
    after = state(change, "AFTER")
    if "STARTED" in runs[change]:
        started = address(runs[change]["STARTED"]["list"])
        if started != address(runs[change]["AFTER"]["list"]):
            after = f"{started} until the update, then {after}"
    later = runs[change]["LATER"]
    rows.append(f"    <tr><td>{services}</td><td>{label}</td><td>{state(change, 'BEFORE')}</td><td>{after}</td>"
                f"<td>{reports(later['v1-reports'])}</td><td>{lists(later['lists'])}</td></tr>")
(here / "rows.html").write_text("\n".join(rows) + "\n")
(here / "files.html").write_text(
    f"    <tr><td><code>git grep -il autonatv2 bf27daa9 -- '*.nim'</code></td><td>{files[0]}</td></tr>\n")

start, mapper, peer, stop = ORDER
assert state(start, "BEFORE") == "public, can dial"
assert address(runs[start]["STARTED"]["list"]) == "public"
assert state(start, "AFTER") == "empty, cannot dial"
assert runs[start]["LATER"]["v1-reports"] == "Unknown,Reachable,Unknown"
assert lists(runs[start]["LATER"]["lists"]) == "private, empty, private"
assert state(mapper, "BEFORE") == state(mapper, "AFTER") == "public, can dial"
for change in (peer, stop):
    assert runs[change]["BEFORE"]["ms-after-the-report"] == "none"
    assert state(change, "BEFORE") == "empty, cannot dial"
    assert state(change, "AFTER") == "public, can dial"
for change in (mapper, peer, stop):
    assert runs[change]["LATER"] == {"v1-reports": "none", "lists": "none"}
(here / "result.html").write_text(
    "{{m d-reports|A node had AutoNAT v1 alone, and it announced the public address that AutoNAT v1 found. After a start of "
    "AutoNAT v2 and one update of <code>peerInfo</code>, it announced no address, and a peer that AutoNAT v1 asked answered "
    "that it cannot dial the node. In the next two checks of AutoNAT v1, its result changed to <code>Unknown</code>, to "
    "<code>Reachable</code>, and to <code>Unknown</code> again, and the node did not announce its public address. On a "
    "node to which the test also gave this address from a different source, the same start of AutoNAT v2 changed nothing.}}\n")
