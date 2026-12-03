#!/usr/bin/env python3
"""gen.py: the table rows and the counted sentences of this note, from the lines of its runs.

Run it in the root of the repository.
"""
import collections, html, pathlib
SL = '2026-12-03-sends-fail-next-to-a-working-peer'
src = pathlib.Path(f'src/{SL}')
runs, cur = [], None
for l in open(f'notes/{SL}/evidence/silent-peers.table.txt', encoding='utf-8'):
    c = l.rstrip('\n').split('|')
    if c[0] == 'RUN':
        cur = {'commit': c[1], 'label': c[2], 'sends': []}
        runs.append(cur)
    elif c[0] == 'SEND':
        cur['sends'].append(c)
W = {0: 'no', 1: 'one', 2: 'two', 3: 'three', 4: 'four'}
rows, stat = [], collections.OrderedDict()
for r in runs:
    s = r['sends']
    once = [c for c in s if c[6] == 'Propagated' and c[4] == '1']
    late = [c for c in s if c[6] == 'Propagated' and c[4] != '1']
    fail = [c for c in s if c[6].startswith('Error')]
    assert len(once) + len(late) + len(fail) == len(s)
    assert all(c[2] == '1' and c[3] == '0' for c in once) and all(c[2] == '1' and c[3] == '1' and c[4] == '2' for c in late)
    assert all(c[2] == '0' and c[3] == '2' and c[4] == '2' for c in fail)
    tl = sorted({c[5].strip() for c in late}); tf = sorted({c[5].strip() for c in fail}); to = sorted({c[5].strip() for c in once})
    r.update(once=len(once), late=len(late), fail=len(fail), n=len(s), tl=tl, tf=tf, to=to)
    rows.append(f'    <tr><td><code>{r["commit"]}</code></td><td>{html.escape(r["label"].capitalize())}</td><td class="n">{len(s)}</td><td class="n">{len(once)}</td><td class="n">{len(late)}</td><td class="n">{len(fail)}</td></tr>')
(src / 'rows.html').write_text('\n'.join(rows) + '\n', encoding='utf-8')
m = [r for r in runs if r['commit'] == 'cbed6963'][0]
h = [r for r in runs if r['commit'] == 'a938b589'][0]
p = [r for r in runs if r['commit'] == '7730fcac']
assert h['once'] == h['n'] and len(p) == 2
span = lambda xs: xs[0] if len(xs) == 1 else f'{xs[0]} s or {xs[-1]}'
(src / 'result.html').write_text(
    '{{m d-silent|An Edge client had a connection to one lightpush peer that works, and it knew four lightpush peers that do not answer a dial. On <code>master</code>, ' + f'{m["fail"]} of {m["n"]}' + ' sends failed. With connected peers first, ' + f'{h["once"]} of {h["n"]}' + ' sends propagated at ' + h['to'][0] + ' s.}} '
    '{{m d-silent|With the record of a failed request and the random order, ' + f'{p[0]["fail"]} and {p[1]["fail"]} of {p[0]["n"]}' + ' sends failed in two runs.}}', encoding='utf-8')
(src / 'master-findings.html').write_text(
    '{{m d-silent|On <code>master</code>, ' + f'{m["once"]}' + ' sends propagated at ' + m['to'][0] + ' s with one attempt. ' + f'{m["late"]}' + ' sends made one dial to a silent peer, and then propagated at ' + span(m['tl']) + ' s. '
    + f'{m["fail"]}' + ' sends made two dials to silent peers and no request to the peer that works, and they ended with an error at ' + span(m['tf']) + ' s.}}', encoding='utf-8')
(src / 'train-findings.html').write_text(
    '{{m d-silent|At that commit, ' + f'{p[0]["fail"]} and {p[1]["fail"]} of {p[0]["n"]}' + ' sends failed in two runs, and ' + f'{p[0]["late"]} and {p[1]["late"]}' + ' propagated after one dial to a silent peer.}}', encoding='utf-8')
(src / 'head-findings.html').write_text(
    '{{m d-silent|There, ' + f'{h["once"]} of {h["n"]}' + ' sends propagated at ' + h['to'][0] + ' s, and no silent peer got a connection.}}', encoding='utf-8')
(src / 'second-pick.html').write_text(
    '{{m d-silent|In the two runs at that commit, ' + ' and '.join(f'{r["late"]} of {r["late"] + r["fail"]}' for r in p) + ' sends with a silent first pick went to the peer that works at the second attempt.}} <span data-b="none">The first count is high for a pick of one peer in four, and the second run was made for that reason.</span>', encoding='utf-8')
times = lambda key: sorted({t for r in runs for t in r[key]})
(src / 'caption-times.html').write_text('A send with one attempt ended at ' + span(times('to')) + ' s. A send with one dial to a silent peer ended at ' + span(times('tl')) + ' s, and a send that failed ended at ' + span(times('tf')) + ' s.', encoding='utf-8')
print(open(src / 'result.html').read()); print(open(src / 'master-findings.html').read()); print(open(src / 'train-findings.html').read())
