#!/usr/bin/env python3
"""gen.py: write rows.html and result.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'BIGVALUE':
        rows.setdefault(f[1], {})[f[2]] = f[3:]
LABEL = {'d039666': 'before the fix', 'd3e8311': 'with the fix', '6318243': 'main on December 3, 2026'}
ends = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'END':
        ends[f[1]] = f[3]
out = []
for c, r in rows.items():
    write = ('returned, and <code>getEventsFileSize()</code> gave ' + r['write'][1].split()[2] + ' bytes'
             if r['write'][0] == 'returned' else 'the process ended with the ' + r['write'][0])
    reload = ', '.join(r['reload']) if 'reload' in r else 'no reload, because the write ended the process'
    out.append(f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td>{write}</td><td>{reload}</td>'
               f'<td>{ends[c]}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['d039666'], rows['d3e8311']
size = old['write'][1].split()[2]
keys = old['reload'][1].split()[1]
(here / 'result.html').write_text(
    '<span data-b="measured" data-d="d-big">'
    f'Before the commit <code>d3e8311</code>, <code>update()</code> and <code>flush()</code> of the large value of '
    f'the probe did not throw, and <code>getEventsFileSize()</code> gave {size} bytes. The next <code>load()</code> '
    f'returned <code>{old["reload"][0].split()[1]}</code>, and the reloaded store '
    f'{"did not have" if keys == "0" else "had"} the key. With the fix, the same write ended the process with the '
    f'{new["write"][0]}, after the message “{ends["d3e8311"]}”.'
    '<sup class="basis"><a href="#d-big">run</a></sup></span>\n', encoding='utf-8')
