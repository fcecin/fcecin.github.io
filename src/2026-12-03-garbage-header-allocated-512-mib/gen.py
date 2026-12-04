#!/usr/bin/env python3
"""gen.py: write rows.html and result.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'GARBAGETAIL':
        rows[f[1]] = {'declared': int(f[2]), 'file': int(f[3]), 'before': int(f[4]), 'after': int(f[5]),
                      'load': f[6], 'good': f[7]}
LABEL = {'f44c157': 'before the fix', 'aaf6934': 'with the fix', '6318243': 'main on December 3, 2026'}
out = [f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td class="n">{r["declared"]}</td><td class="n">{r["file"]}</td>'
       f'<td class="n">{r["before"]}</td><td class="n">{r["after"]}</td><td class="n">{r["after"] - r["before"]}</td>'
       f'<td><code>{r["load"]}</code></td><td>{r["good"]}</td></tr>' for c, r in rows.items()]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['f44c157'], rows['aaf6934']
(here / 'result.html').write_text(
    '<span data-b="measured" data-d="d-load">'
    f'Before the commit <code>aaf6934</code>, a garbage frame header at the end of an events file made <code>load()</code> '
    f'take about {round((old["after"] - old["before"]) / 1024)} MiB of memory. The header '
    f'gave a payload size of {old["declared"]} bytes, in a file of {old["file"]} bytes. With the fix, the peak '
    f'memory of the process grew by {new["after"] - new["before"]} KiB from the reading before the store to the reading after <code>load()</code>. In each run, '
    f'<code>load()</code> returned <code>{new["load"]}</code> and kept the good record.'
    '<sup class="basis"><a href="#d-load">run</a></sup></span>\n', encoding='utf-8')
