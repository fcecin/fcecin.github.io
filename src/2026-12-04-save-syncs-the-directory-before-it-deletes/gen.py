#!/usr/bin/env python3
"""gen.py: write rows.html, runs.html and platforms.html of this note from evidence/results.table.txt
and evidence/platforms.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
ev = here.parent.parent / 'notes' / here.name / 'evidence'
LABEL = {'5e83fe6': '<code>5e83fe6</code>, before the sync of the directory',
         'a9a2787': '<code>a9a2787</code>, with the sync of the directory'}
runs = {}
for line in (ev / 'results.table.txt').read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    r = runs.setdefault(f[1], {'lost': []})
    if f[0] == 'SYNCED':
        r['synced'], r['ops'] = int(f[2]), int(f[3])
    elif f[0] == 'STATES':
        r['bad'], r['total'] = int(f[2]), int(f[3])
    elif f[0] == 'LOST':
        r['lost'].append((f[2] or '(no file)', f[3]))
    elif f[0] == 'OPS':
        r['opnames'] = f[2].split(', ')
rows = []
for c, r in runs.items():
    clean = sum(1 for _, out in r['lost'] if out == 'clean')
    rows.append(f'    <tr><td>{LABEL[c]}</td><td>{r["synced"]} of {r["ops"]}</td><td>{r["total"]}</td>'
                f'<td>{r["bad"]}</td><td>{clean}</td></tr>')
(here / 'rows.html').write_text('\n'.join(rows) + '\n', encoding='utf-8')
b, a = runs['5e83fe6'], runs['a9a2787']
clean = sum(1 for _, out in b['lost'] if out == 'clean')
NAME = {'create tmp': 'the new temporary snapshot file', 'rename 00000000000000000001.snapshot': 'its rename to <code>00000000000000000001.snapshot</code>',
        'create 00000000000000000001.events': 'the new events file <code>00000000000000000001.events</code>',
        'unlink 00000000000000000000.events': 'the deletion of the old events file <code>00000000000000000000.events</code>'}
ops = ', '.join(NAME[o] for o in b['opnames'])
(here / 'ops.html').write_text('<span data-b="measured" data-d="d-states">The trace of the save at each commit has '
    f'{b["ops"]} changes of names in the directory, in this order: {ops}.<sup class="basis"><a href="#d-states">run</a></sup></span>\n', encoding='utf-8')
FILE = lambda n: 'the temporary snapshot file' if n == 'tmp' else f'<code>{n}</code>'
lost = []
for names, out in b['lost']:
    files = 'no file' if names == '(no file)' else ', '.join(FILE(n) for n in names.split())
    lost.append(f'    <tr><td>{files}</td><td><code>{out.split()[0] == "clean" and "true" or "false"}</code></td><td>none</td></tr>')
(here / 'lost.html').write_text('\n'.join(lost) + '\n', encoding='utf-8')
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-states">'
    f'At <code>5e83fe6</code>, {b["bad"]} of the {b["total"]} crash states of one save lost the entry, and in {clean} of '
    f'them <code>load()</code> returned <code>true</code>. At <code>a9a2787</code>, a sync of the directory made {a["synced"]} of '
    f'the {a["ops"]} changes durable, so only the last one could be lost, and {a["bad"]} of the {a["total"]} crash states '
    'lost the entry.<sup class="basis"><a href="#d-states">run</a></sup></span>\n', encoding='utf-8')
plat = []
for line in (ev / 'platforms.table.txt').read_text(encoding='utf-8').splitlines():
    os_, text = line.split('|', 1)
    rest = text.split(': ', 1)[1]
    what, result = rest.rsplit(': ', 1) if ': ' in rest else rest.rsplit(' is ', 1)
    plat.append(f'    <tr><td>{os_}</td><td>{what}</td><td>{result}</td></tr>')
(here / 'platforms.html').write_text('\n'.join(plat) + '\n', encoding='utf-8')
