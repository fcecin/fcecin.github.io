#!/usr/bin/env python3
"""gen.py: write rows.html and result.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
runs, mode = {}, None
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'RUN':
        mode = f[1]
        runs[mode] = {'how': f[2], 'rows': {}}
    elif f[0] == 'END':
        runs[mode]['rows'][f[1]] = {'status': f[2], 'error': f[3]}
WHAT = {'delete': 'The store is deleted at once after each save', 'rmdir': 'The directory is removed at once after each save'}
LABEL = {'d039666': 'before the first fix', 'd3e8311': 'with the first fix', '45144c9': 'with the second fix',
         '6318243': 'main on December 3, 2026'}
out = []
for m, run in runs.items():
    for c, r in run['rows'].items():
        end = 'the process came to its end' if r['error'] == 'no error' else r['error']
        out.append(f'    <tr><td>{WHAT[m]} ({run["how"]})</td><td><code>{c}</code>, {LABEL[c]}</td>'
                   f'<td>{r["status"]}</td><td>{end}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
d, rm = runs['delete']['rows'], runs['rmdir']['rows']
(here / 'result.html').write_text(
    '<span data-b="measured" data-d="d-thread">'
    f'Before the commit <code>d3e8311</code>, a program that deleted its store just after an <code>asyncClear</code> '
    f'save got a {d["d039666"]["error"].split(": ")[-1]} from AddressSanitizer. Before the commit <code>45144c9</code>, '
    f'a program that removed the directory just after the save ended with the exit status '
    f'{rm["d3e8311"]["status"].split()[-1]}, from an exception that no code caught. With the two fixes, both runs '
    f'came to their end.<sup class="basis"><a href="#d-thread">run</a></sup></span>'
    ' <span data-b="inferred">The cause of both was the detached thread of the save, which ran after the store or '
    'its directory was gone.<sup class="basis">inferred</sup></span>\n', encoding='utf-8')
