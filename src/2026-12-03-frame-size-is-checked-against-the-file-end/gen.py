#!/usr/bin/env python3
"""gen.py: write rows.html and runs.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'GARBAGETAIL':
        rows[f[1]] = {'declared': int(f[2]), 'file': int(f[3]), 'before': int(f[4]), 'after': int(f[5]),
                      'load': f[6], 'good': f[7]}
LABEL = {'f44c157': 'with no check of the end', 'aaf6934': 'the commit that adds the check',
         '6318243': '<code>main</code> on December 3, 2026'}
out = [f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td class="n">{r["declared"]}</td><td class="n">{r["file"]}</td>'
       f'<td class="n">{r["before"]}</td><td class="n">{r["after"]}</td><td class="n">{r["after"] - r["before"]}</td>'
       f'<td><code>{r["load"]}</code></td><td>{r["good"]}</td></tr>' for c, r in rows.items()]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['f44c157'], rows['aaf6934']
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-load">'
    f'At a commit with no such check, a garbage header that gave {old["declared"]} bytes, in a file of '
    f'{old["file"]} bytes, made the peak memory of the process grow by {old["after"] - old["before"]} KiB, which is '
    f'about {round((old["after"] - old["before"]) / 1024)} MiB. With the check, it grew by '
    f'{new["after"] - new["before"]} KiB. In each run, <code>load()</code> returned <code>{new["load"]}</code> and '
    f'kept the good record.<sup class="basis"><a href="#d-load">run</a></sup></span>\n', encoding='utf-8')
