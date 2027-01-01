#!/usr/bin/env python3
"""Write the rows and the numbers of the note from the table in evidence/."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'results.table.txt'
runs = [l.split('\t') for l in data.read_text().splitlines()[1:]]
names = lambda items: ', '.join(items[:-1]) + ' and ' + items[-1]
unique = lambda i: list(dict.fromkeys(r[i] for r in runs))
nims, modes, forms = unique(0), unique(2), unique(3)
table = {}
for mode in modes:
    for form in forms:
        found = {(r[4], r[5]) for r in runs if r[2] == mode and r[3] == form}
        assert len(found) == 1, (mode, form, found)  # Each Nim and each manager gives the same.
        status, failures = found.pop()
        assert failures == ('0' if form == 'a check that is true' else '1')
        table[mode, form] = status
compat, collect, remedy = modes
right = lambda form: '0' if form == 'a check that is true' else '1'
assert all(table[m, f] == right(f) for m in (compat, remedy) for f in forms)
bad = [f for f in forms if table[collect, f] != right(f)]
show = lambda mode, form: table[mode, form] if table[mode, form] == right(form) else f'<strong>{table[mode, form]}</strong>'
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{f[0].upper() + f[1:]}</td>' + ''.join(f'<td>{show(m, f)}</td>' for m in modes) + '</tr>\n'
    for f in forms))
fails = [f for f in forms if right(f) == '1']
good = [f for f in fails if f not in bad]
assert good == ['a require that is false']
(here / 'result.html').write_text(
    '{{m d-runs|' f'With <code>-d:unittest2Compat=false</code>, {len(bad)} of the {len(fails)} ways to fail end the program with the status 0. '
    'The output of the program reports the failure. Only a <code>require</code> that is false gives the status 1. In the default mode, each failure gives the status 1.' '}}\n')
(here / 'builds.html').write_text(
    '{{m d-runs|' f'The runs have the versions {names(nims)} of Nim and the memory managers ORC, ARC and refc. Each of the {len(runs)} programs has one test, and the output of each program with a test that fails reports one failure.' '}}\n')
