#!/usr/bin/env python3
"""gen.py: write rows.html and runs.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'RATE':
        rows[f[2]] = {'rate': f[3], 'burst': f[4], 'sent': int(f[5])}


def num(x):
    return f'{int(x):,}' if x.isdigit() else x


out = [f'    <tr><td>{num(r["rate"])}</td><td>{num(r["burst"])}</td><td>{r["sent"]:,}</td></tr>'
       for r in (rows[c] for c in ('none', 'rate', 'burst', 'both'))]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
none, rate, burst, both = (rows[c]['sent'] for c in ('none', 'rate', 'burst', 'both'))
# The sentence below is written for this result. Another result needs another text.
assert none == rate == burst and both < none / 10, rows
budget = 2 * int(rows['both']['rate']) + int(rows['both']['burst'])
assert both <= budget + 1280, (both, budget)
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-rate">'
    f'In 2 s, a channel with a rate of {num(rows["rate"]["rate"])} bytes per second and no limit on the burst sent '
    f'{rate:,} bytes. A channel with no limit sent the same number. With the same rate and a burst of '
    f'{num(rows["both"]["burst"])} bytes, a channel sent {both:,} bytes.'
    '<sup class="basis"><a href="#d-rate">run</a></sup></span>\n', encoding='utf-8')
