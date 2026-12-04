#!/usr/bin/env python3
"""gen.py: write rows.html and runs.html of this note from evidence/results.table.txt."""
import html
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'FORKBUFFER':
        rows[f[1]] = {'child': f[2], 'before': f[3], 'buffered': f[4], 'after': f[5], 'files': f[6]}
LABEL = {'f876f59': 'before the write of the buffer in <code>save()</code>', 'c531d99': 'the commit that adds it',
         '6318243': '<code>main</code> on December 3, 2026'}
out = []
for c, r in rows.items():
    files = ', '.join(f'<code>{html.escape(x.split("=")[0])}</code> {x.split("=")[1]} bytes' for x in r['files'].split())
    out.append(f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td class="n">{r["child"]}</td><td>{r["before"]}</td>'
               f'<td>{r["buffered"]}</td><td>{r["after"]}</td><td>{files}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['f876f59'], rows['c531d99']
has = lambda v: 'had' if v == 'yes' else 'did not have'
size = lambda r: r['files'].split()[0].split('=')[1]
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-reload">'
    f'At the commit before that write, the child failed with the exit status {old["child"]}, and the reload '
    f'{has(old["buffered"])} the update that was in the buffer. It {has(old["before"])} the update before the save, '
    f'and it {has(old["after"])} the update after the save. The first events file had {size(old)} bytes. With the '
    f'write, the reload {has(new["buffered"])} the buffered update, and that file had {size(new)} bytes.'
    '<sup class="basis"><a href="#d-reload">run</a></sup></span>\n', encoding='utf-8')
