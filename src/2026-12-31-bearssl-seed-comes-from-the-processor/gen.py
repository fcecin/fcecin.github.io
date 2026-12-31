#!/usr/bin/env python3
"""Write the rows and the numbers of the note from evidence/seed.table.txt."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'seed.table.txt'
rows = [l.split('\t') for l in data.read_text().splitlines()]
found = {(build, calls): (seeder, int(count)) for build, calls, seeder, count in rows}
assert found[('default', 'constant')] == ('rdrand', 20), found
assert found[('BR_RDRAND=0', 'constant')] == ('getentropy', 1), found
assert found[('default', 'of the system')][1] == found[('BR_RDRAND=0', 'of the system')][1] == 20
name = {'default': 'Default', 'BR_RDRAND=0': '<code>-DBR_RDRAND=0</code>'}
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{name[b]}</td><td>{c.capitalize()}</td><td><code>{s}</code></td><td>{n}</td></tr>\n'
    for (b, c), (s, n) in found.items()))
(here / 'result.html').write_text(
    '{{m d-runs|' f'With constant results from <code>getrandom</code> and <code>getentropy</code>, 20 runs of the default build gave {found[("default", "constant")][1]} different results. '
    f'With the definition <code>BR_RDRAND=0</code>, 20 runs gave {found[("BR_RDRAND=0", "constant")][1]} result.' '}}\n')
