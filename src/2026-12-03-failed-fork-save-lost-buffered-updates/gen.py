#!/usr/bin/env python3
"""gen.py: write rows.html and result.html of this note from evidence/results.table.txt."""
import html
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'FORKBUFFER':
        rows[f[1]] = {'child': f[2], 'before': f[3], 'buffered': f[4], 'after': f[5], 'files': f[6]}
LABEL = {'f876f59': 'before the fix', 'c531d99': 'with the fix', '6318243': 'main on December 3, 2026'}
out = []
for c, r in rows.items():
    files = ', '.join(f'<code>{html.escape(x.split("=")[0])}</code> {x.split("=")[1]} bytes' for x in r['files'].split())
    out.append(f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td class="n">{r["child"]}</td><td>{r["before"]}</td>'
               f'<td>{r["buffered"]}</td><td>{r["after"]}</td><td>{files}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['f876f59'], rows['c531d99']
has = lambda v: 'had' if v == 'yes' else 'did not have'
(here / 'result.html').write_text(
    '<span data-b="measured" data-d="d-reload">'
    f'Before the commit <code>c531d99</code>, a <code>forkSave</code> whose child process failed lost the update '
    f'that was still in the buffer of the store. The child ended with the exit status {old["child"]}. A reload '
    f'{has(old["before"])} the update before the save, {has(old["after"])} the update after the save, and '
    f'{has(old["buffered"])} the buffered update. With the fix, the reload {has(new["before"])} the update before '
    f'the save, {has(new["after"])} the update after it, and {has(new["buffered"])} the buffered update.'
    '<sup class="basis"><a href="#d-reload">run</a></sup></span>'
    '\n',
    encoding='utf-8')
size = lambda r: r['files'].split()[0].split('=')[1]
(here / 'sizes.html').write_text(
    '<span data-b="measured" data-d="d-reload">'
    f'Before the fix, the events file of time 0 had {size(old)} bytes, which is the first update only. '
    f'With the fix, it had {size(new)} bytes, which is the first update and the buffered update.'
    '<sup class="basis"><a href="#d-reload">run</a></sup></span>\n', encoding='utf-8')
