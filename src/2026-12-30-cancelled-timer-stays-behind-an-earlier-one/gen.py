#!/usr/bin/env python3
"""Write the rows and the numbers of the note from evidence/timers.table.txt."""
import html, pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'timers.table.txt'
rows = [l.split('\t') for l in data.read_text().splitlines()]
builds = {tuple(r[:3]) for r in rows}
found = {}
for *build, wait, live, during, after in rows:
    found.setdefault((wait, live), set()).add((during, after))
assert all(len(v) == 1 for v in found.values()), found   # each build gave the same values
number = lambda v: f'{int(v):,}'
(here / 'rows.html').write_text(''.join(
    f'    <tr><td><code>{html.escape(w)}</code></td><td>{l}</td><td>{number(d)}</td><td>{number(a)}</td></tr>\n'
    for (w, l), v in found.items() for d, a in v))
held = {live: {d for (w, l), v in found.items() if l == live for d, _ in v} for live in ('none', '1 minute', '1 hour')}
assert held == {'none': {'0'}, '1 minute': {'10001'}, '1 hour': {'1'}}, held
(here / 'result.html').write_text(
    '{{m d-runs|' f'After 10,000 waits of 5 minutes that ended early, the heap had {number("10001")} entries when a timer of 1 minute was active. '
    'With a timer of 1 hour it had 1 entry, and with no other timer it had none.' '}} '
    '{{m d-runs|' f'The {len(builds)} builds gave the same numbers.' '}}\n')
nims = sorted({b[1] for b in builds}, key=lambda v: [int(x) for x in v.split('.')])
(here / 'builds.html').write_text(
    '{{m d-runs|' f'Each of the {len(builds)} builds has one of two versions of Chronos (4.6.0, and <code>931be224</code>), one of {len(nims)} versions of Nim '
    f'({", ".join(nims)}), and one of three memory managers (ORC, ARC and refc).' '}}\n')
periodic = [l.split('\t') for l in (data.parent / 'periodic.table.txt').read_text().splitlines()]
assert {tuple(r[:3]) for r in periodic} == builds
counts = {}
for *build, loops, at_once, later in periodic:
    counts.setdefault(loops, set()).add((at_once, later))
assert all(len(v) == 1 for v in counts.values()), counts   # each build gave the same values
assert counts['1'] == {('10001', '1')} and counts['2'] == {('10002', '10002')}, counts
(here / 'periodic-rows.html').write_text(''.join(
    f'    <tr><td>{l}</td><td>{number(a)}</td><td>{number(b)}</td></tr>\n' for l, v in counts.items() for a, b in v))
