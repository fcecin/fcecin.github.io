#!/usr/bin/env python3
"""Write the rows and the result of the note from evidence/bytes.table.txt."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'bytes.table.txt'
rows = [line.split('\t') for line in data.read_text().splitlines()]
found = {(calls, value != 'not set'): (int(runs), int(count)) for calls, value, runs, count in rows}
runs, usual = found[('constant', False)]
_, masked = found[('constant', True)]
assert usual == runs and masked == 1, found
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{calls.capitalize()}</td><td>' +
    ('Not set' if value == 'not set' else f'<code>{value}</code>') +
    f'</td><td>{count} of {total}</td></tr>\n' for calls, value, total, count in rows))
(here / 'result.html').write_text(
    '{{m d-runs|' f'With constant results from the random calls of the system, {runs} runs gave {usual} different results. '
    f'With a value of <code>OPENSSL_ia32cap</code> that removes RDRAND, {runs} runs gave {masked} result.' '}}\n')
