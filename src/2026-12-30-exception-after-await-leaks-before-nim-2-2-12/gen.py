#!/usr/bin/env python3
"""Write the rows and the numbers of the note from the two tables of evidence/."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence'
rows = [l.split('\t') for l in (data / 'leak.table.txt').read_text().splitlines()]
rows += [['', *l.split('\t')] for l in (data / 'plain.table.txt').read_text().splitlines()]
value = {}
for chronos, nim, mm, name, size in rows:
    value.setdefault((name, nim, mm), set()).add(int(size))
assert all(len(v) == 1 for v in value.values()), value   # the versions of Chronos agree
get = lambda *k: next(iter(value[k]))
names = list(dict.fromkeys(k[0] for k in value))
plain = names[-1]
nims, managers = ('2.2.4', '2.2.6', '2.2.14'), ('orc', 'arc')
assert all(get(n, v, 'refc') == 0 for n in names for v in nims)
bold = lambda n: f'<strong>{n}</strong>' if n else '0'
row = lambda n: f'    <tr><td>{n}</td>' + ''.join(f'<td>{bold(get(n, v, m))}</td>' for v in nims for m in managers) + '</tr>\n'
(here / 'rows.html').write_text(''.join(row(n) for n in names[:-1]))
(here / 'plain-rows.html').write_text(row(plain))
again = names[-2]
assert 'raises it again' in again
held = [get(n, v, m) for n in names[2:-1] for v in nims[:2] for m in managers]
assert min(held) > 0 and all(get(n, v, m) == 0 for n in names[:2] for v in nims for m in managers)
assert all(get(n, '2.2.14', m) == 0 for n in names if n != again for m in managers)
assert get(again, '2.2.14', 'orc') == 0 < get(again, '2.2.14', 'arc')
(here / 'property.html').write_text('{{m d-runs|' f'With ORC or ARC and Nim 2.2.4 or 2.2.6, each exception that a Chronos procedure gets after an <code>await</code> stays in memory, and it uses {min(held)} bytes or more. A cancel is such an exception.' '}}\n')
builds = len({tuple(r[:3]) for r in rows if r[0]})
(here / 'result.html').write_text(
    '{{m d-runs|' f'With Nim 2.2.4 and 2.2.6, each cancel and each error after an <code>await</code> left {min(held)} to {max(held)} bytes in memory, with ORC and with ARC.' '}} '
    '{{m d-runs|With refc it left nothing, and with Nim 2.2.14 only one form with ARC left memory.}} '
    '{{r c-fixed c-fixed-version|The correction is in the compiler, and Nim 2.2.12 has it.}}\n')
(here / 'again.html').write_text(
    '{{m d-runs|' f'With ARC, this form also leaves {get(again, "2.2.14", "arc")} bytes with Nim 2.2.14.' '}}\n')
(here / 'builds.html').write_text(
    '{{m d-runs|' f'The {builds} builds have two versions of Chronos (4.6.0, and <code>931be224</code>), three versions of Nim, and three memory managers. '
    'The two versions of Chronos gave the same numbers, and refc gave 0 in each row.' '}}\n')
