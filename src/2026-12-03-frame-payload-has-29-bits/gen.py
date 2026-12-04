#!/usr/bin/env python3
"""gen.py: write rows.html and runs.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows, ends = {}, {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'BIGVALUE':
        rows.setdefault(f[1], {})[f[2]] = f[3:]
    elif f[0] == 'END':
        ends[f[1]] = f[3]
LABEL = {'d039666': 'with no limit', 'd3e8311': 'the commit that adds the limit', '6318243': '<code>main</code> on December 3, 2026'}
out = []
for c, r in rows.items():
    write = ('returned, and <code>getEventsFileSize()</code> gave ' + r['write'][1].split()[2] + ' bytes'
             if r['write'][0] == 'returned' else 'the process ended with the ' + r['write'][0])
    if 'reload' in r:
        reload = (f'<code>load()</code> returned <code>{r["reload"][0].split()[1]}</code>, and the store '
                  f'{"did not have" if r["reload"][1].split()[1] == "0" else "had"} the key')
    else:
        reload = 'no load, because the write ended the process'
    out.append(f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td>{write}</td><td>{reload}</td><td>{ends[c]}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['d039666'], rows['d3e8311']
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-big">'
    f'At a commit with no limit, <code>update()</code> and <code>flush()</code> of a larger value did not throw, and '
    f'the next <code>load()</code> returned <code>{old["reload"][0].split()[1]}</code>, with no key. With the limit, '
    f'the same write ended the process with the {new["write"][0]}, after the message “{ends["d3e8311"]}”.'
    '<sup class="basis"><a href="#d-big">run</a></sup></span>\n', encoding='utf-8')
