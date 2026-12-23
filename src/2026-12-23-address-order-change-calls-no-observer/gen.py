#!/usr/bin/env python3
"""gen.py EVIDENCE_COMMIT: writes the table rows, the measured sentences and the cited sources of the note.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/run.sh.
EVIDENCE_COMMIT is the commit of this repository that has evidence/test_address_order.nim.
"""
import pathlib, re, sys

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
evidence = root / "notes" / here.name / "evidence"
lines = (evidence / "results.table.txt").read_text().splitlines()

updates = []
for line in lines:
    m = re.match(r"UPDATE (.+) \| list (\w+) \| copy of the node (\w+) \| calls (\d+)$", line)
    if m:
        updates.append(m.groups())
assert [u[0] for u in updates] == ["A and B are new", "no change", "only the order changes", "C is new", "only the order changes again"]
assert any(line.startswith("[Summary] 1 tests run") and " 1 OK, 0 FAILED" in line for line in lines)
for name, order, copy, calls in updates:
    if "order" in name:
        assert calls == "0" and order != copy
    elif "new" in name:
        assert calls == "1" and order == copy

write = lambda name, text: (here / name).write_text(text + "\n")
spaced = lambda names: ", ".join(names)
write("rows.html", "\n".join(
    f"    <tr><td>{name}</td><td>{calls}</td><td>{spaced(order)}</td><td>{spaced(copy)}</td></tr>"
    for name, order, copy, calls in updates))
_, order, copy, _ = updates[2]
write("property.html",
      "{{m d-updates|When an update changes only the order of <code>peerInfo.addrs</code>, libp2p 2.5.2 calls no observer. "
      "So a copy that an observer keeps, for example <code>announcedAddresses</code> of a logos-delivery node, keeps the old order.}}")
write("result.html",
      f"{{{{m d-updates|After an update that changed only the order, <code>peerInfo.addrs</code> had the order {spaced(order)}, and the copy of the node "
      f"had the order {spaced(copy)}. The update called no observer. Each update that added an address called the observer one time, and the copy was then equal to the list.}}}}")

LD = "logos-messaging/logos-delivery@bf27daa9acf6790afe204027ec75d60adea8b93b"
LP = "vacp2p/nim-libp2p@7a92a5b1991c7cdaa6b1a74fee5ff43aa9591acf"
NEXT = "vacp2p/nim-libp2p@8e514807997c541550380736db0e7767570aeef3"
SITE = f"fcecin/fcecin.github.io@{sys.argv[1]}:notes/{here.name}/evidence/test_address_order.nim"
test = (evidence / "test_address_order.nim").read_text().splitlines()


def span(start, end):
    """The lines of the test from the one with `start` to the next one with `end`. A bracket is a whole line."""
    a = next(i for i, l in enumerate(test) if start in l)
    b = next(i for i, l in enumerate(test) if i >= a and (l == end if end == "]" else end in l))
    return f"{a + 1}-{b + 1}"


write("cited.html", "\n".join(f"{{{{cite {cid} {ref}}}}}" for cid, ref in [
    ("c-lock", f"{LD}:nimble.lock:582-584"),
    ("c-update", f"{LP}:libp2p/peerinfo.nim:142-156"),
    ("c-observer", f"{LD}:logos_delivery/waku/node/waku_node.nim:524-527"),
    ("c-copy", f"{LD}:logos_delivery/waku/node/waku_node.nim:457-475"),
    ("c-enr-addrs", f"{LD}:logos_delivery/waku/node/waku_node.nim:373-389"),
    ("c-hop", f"{LD}:logos_delivery/waku/waku_mix/protocol.nim:425-436"),
    ("c-hop-call", f"{LD}:logos_delivery/waku/node/waku_node.nim:420-429"),
    ("c-dial", f"{LP}:libp2p/dialer.nim:358-386"),
    ("c-next", f"{NEXT}:libp2p/local_peer_info.nim:95-116"),
    ("c-next-emit", f"{NEXT}:libp2p/local_peer_info.nim:60-63"),
    ("c-test-node", f"{SITE}:{span('let node = newTestWakuNode', 'await node.start()')}"),
    ("c-test-mapper", f"{SITE}:{span('The mapper adds', 'inc calls')}"),
    ("c-test-steps", f"{SITE}:{span('const Updates', ']')}"),
    ("c-test-loop", f"{SITE}:{span('for (update, addrs) in Updates', 'calls {calls}')}"),
    ("c-test-names", f"{SITE}:{span('proc names', 'result.add("C")')}"),
]))
