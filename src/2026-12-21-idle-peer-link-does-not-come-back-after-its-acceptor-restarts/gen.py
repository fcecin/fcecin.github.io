#!/usr/bin/env python3
"""gen.py: write property.html, rows.html, runs.html, first.html and raw.html of this note from
evidence/results.table.txt."""
import html
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
lines = table.read_text(encoding='utf-8').splitlines()
rows = {}
for line in lines:
    f = line.split('|')
    if f[0] == 'PEERLINK':
        rows[f[1]] = {'wait': int(f[2]), 'new': int(f[3]), 'other': int(f[4]), 'first': f[5],
                      'state_new': f[6], 'state_other': f[7]}
base, acc, dial = rows['first-link'], rows['acceptor-restarts'], rows['dialer-restarts']
assert acc['wait'] == dial['wait']
LABEL = {'acceptor-restarts': 'the acceptor', 'dialer-restarts': 'the dialer'}


def first(r):
    return 'no line' if r['first'] == 'none' else f'{r["first"]} s'


def code(x):
    return f'<code>{x}</code>'


out = [f'    <tr><td>{LABEL[c]}</td><td>{rows[c]["wait"]} s</td><td>{rows[c]["new"]}</td><td>{rows[c]["other"]}</td>'
       f'<td>{first(rows[c])}</td><td>{code(rows[c]["state_new"])}</td><td>{code(rows[c]["state_other"])}</td></tr>'
       for c in LABEL]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')

# The sentences below are written for these values. Another result needs another text.
assert (acc['new'], acc['other'], acc['first'], acc['state_new'], acc['state_other']) == (0, 0, 'none', 'down', 'up'), acc
assert (dial['new'], dial['other'], dial['state_new'], dial['state_other']) == (1, 1, 'up', 'up') and dial['first'] != 'none', dial
assert (base['new'], base['other'], base['state_new'], base['state_other']) == (1, 1, 'up', 'up'), base
mark = '<sup class="basis"><a href="#d-link">run</a></sup></span>\n'
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-link">'
    f'In a run with two servers, the acceptor restarted. {acc["wait"]} s later, its new process had {acc["new"]} lines '
    f'<code>peer-link up</code> in its log and reported the link as {code(acc["state_new"])}. The process of the dialer had '
    f'{acc["other"]} new lines, and it still reported the link as {code(acc["state_other"])}. In the second case, the '
    f'dialer restarted. Its new process logged {dial["new"]} line {first(dial)} after its start, the acceptor logged '
    f'{dial["other"]} new line, and the two servers reported the link as {code(dial["state_new"])}.' + mark, encoding='utf-8')
prop = (f'An idle /ces/peer/1 link does not come back when the server that accepted it restarts: {acc["wait"]} s later, '
        f'the dialer still reports the link as {acc["state_other"]}, and its peer reports it as {acc["state_new"]}. '
        'A restart of the dialer makes a new link.')
assert len(prop) <= 240, len(prop)
(here / 'property.html').write_text('<span data-b="measured" data-d="d-link">' + prop + mark.rstrip('\n'), encoding='utf-8')
(here / 'first.html').write_text(
    '<span data-b="measured" data-d="d-link">'
    f'Before the first restart, the dialer and the acceptor each had {base["new"]} line <code>peer-link up</code> in '
    f'their logs. The line of the dialer came {first(base)} after its start, and the two servers reported the link as '
    f'{code(base["state_new"])}.' + mark, encoding='utf-8')
(here / 'raw.html').write_text(
    '<pre id="d-raw" data-b="measured"><code>' + html.escape('\n'.join(lines), quote=False) + '</code></pre>\n',
    encoding='utf-8')
