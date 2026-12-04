#!/usr/bin/env python3
"""gen.py: write rows.html and result.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'FORKREAP':
        rows[f[1]] = {'ret': f[2], 'errno': f[3], 'exit': f[4]}
LABEL = {'c531d99': 'before the fix', 'f44c157': 'with the fix', '6318243': 'main on December 3, 2026'}
out = [f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td>{r["ret"]}</td><td><code>{r["errno"]}</code></td>'
       f'<td>{r["exit"] if r["exit"] != "none" else "none, because waitpid() failed"}</td></tr>' for c, r in rows.items()]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['c531d99'], rows['f44c157']
(here / 'result.html').write_text(
    '<span data-b="measured" data-d="d-reap">'
    f'Before the commit <code>f44c157</code>, a <code>forkSave</code> took the exit status of a child process '
    f'that the application started, and not the store. Then the <code>waitpid()</code> of the application for '
    f'that child returned {old["ret"]} with <code>errno</code> {old["errno"]}, and the application did not get '
    f'the exit status. With the fix, <code>waitpid()</code> returned {new["ret"]}, and the exit status '
    f'{new["exit"]}.<sup class="basis"><a href="#d-reap">run</a></sup></span>\n', encoding='utf-8')
