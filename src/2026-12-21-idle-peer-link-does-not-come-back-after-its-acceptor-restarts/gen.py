#!/usr/bin/env python3
"""gen.py: write property.html, rows.html, runs.html, old.html, first.html and raw.html of this note from the three
tables of evidence/."""
import html
import pathlib

here = pathlib.Path(__file__).resolve().parent
evidence = here.parent.parent / 'notes' / here.name / 'evidence'
RUNS = [('results.table.txt', 'TERM'), ('results-ping.table.txt', 'TERM'), ('results-ping-kill.table.txt', 'KILL')]
runs = []
for name, signal in RUNS:
    lines = (evidence / name).read_text(encoding='utf-8').splitlines()
    run = {'signal': signal, 'lines': lines}
    for line in lines:
        f = line.split('|')
        if f[0] == 'VERSION':
            run['commit'] = f[1][:7]
        elif f[0] == 'SIGNAL':
            assert f[1] == signal, (name, f[1])
        elif f[0] == 'PEERLINK':
            run[f[1]] = {'wait': int(f[2]), 'new': int(f[3]), 'other': int(f[4]), 'first': f[5],
                         'state_new': f[6], 'state_other': f[7]}
    runs.append(run)
old, term, kill = runs
LABEL = {'acceptor-restarts': 'the acceptor', 'dialer-restarts': 'the dialer'}


def first(r):
    return 'no line' if r['first'] == 'none' else f'{r["first"]} s'


def code(x):
    return f'<code>{x}</code>'


def mark(name, text):
    (here / name).write_text(f'<span data-b="measured" data-d="d-link">{text}'
                             '<sup class="basis"><a href="#d-link">run</a></sup></span>\n', encoding='utf-8')


out = [f'    <tr><td>{code(run["commit"])}</td><td>SIG{run["signal"]}</td><td>{LABEL[c]}</td><td>{run[c]["wait"]} s</td>'
       f'<td>{run[c]["new"]}</td><td>{run[c]["other"]}</td><td>{first(run[c])}</td>'
       f'<td>{code(run[c]["state_new"])}</td><td>{code(run[c]["state_other"])}</td></tr>'
       for run in runs for c in LABEL]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')

# The sentences below are written for these values. Another result needs another text.
a, d = old['acceptor-restarts'], old['dialer-restarts']
assert (a['new'], a['other'], a['first'], a['state_new'], a['state_other']) == (0, 0, 'none', 'down', 'up'), a
assert (d['new'], d['other'], d['state_new'], d['state_other']) == (1, 1, 'up', 'up'), d
new = [run[c] for run in (term, kill) for c in LABEL]
assert all(r['new'] == 1 and r['other'] == 1 and (r['state_new'], r['state_other']) == ('up', 'up') for r in new), new
assert term['commit'] == kill['commit']
times = sorted(float(r['first']) for r in new)
base = [run['first-link'] for run in runs]
assert all((b['new'], b['other'], b['state_new'], b['state_other']) == (1, 1, 'up', 'up') for b in base), base

mark('property.html', 'An idle /ces/peer/1 link comes back by itself after a restart of either of its two servers.')
mark('runs.html', f'In two runs at {code(term["commit"])}, the acceptor restarted and then the dialer restarted. The '
     f'servers stopped with SIGTERM in one run and with SIGKILL in the other. Each new process had its link '
     f'{times[0]} s to {times[-1]} s after its start, and the two servers reported the link as {code("up")}.')
mark('old.html', f'At {code(old["commit"])}, {a["wait"]} s after a restart of the acceptor, the dialer still reported the '
     f'link as {code(a["state_other"])}, and the new process of the acceptor reported it as {code(a["state_new"])}.')
mark('first.html', 'Before the first restart of each run, the dialer and the acceptor each had 1 line '
     '<code>peer-link up</code> in their logs, and the two servers reported the link as <code>up</code>.')
(here / 'raw.html').write_text(''.join(
    f'<pre id="d-raw-{i}" data-b="measured"><code>' + html.escape('\n'.join(run['lines']), quote=False) + '</code></pre>\n'
    for i, run in enumerate(runs, 1)), encoding='utf-8')
