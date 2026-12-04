#!/usr/bin/env python3
"""gen_readpath.py: the rows and the counted sentence of the two tests of the read path. Run it in the root."""
import collections, pathlib
SL = '2026-12-03-autonotes-as-a-public-skill'
src = pathlib.Path(f'src/{SL}')
rows, count = [], {}
for test, label in (('a', 'A change of a line of the selection'), ('b', 'A test with a test node')):
    c = collections.OrderedDict()
    for l in open(f'notes/{SL}/evidence/readpath/{test}/score.table.txt', encoding='utf-8'):
        f = l.rstrip('\n').split('|')
        if f[0] == 'READPATH':
            c.setdefault(f[3], collections.Counter())[f[1]] += f[4] == 'yes'
            c[f[3]]['n-' + f[1]] += 1
    for name, k in c.items():
        rows.append(f'    <tr><td>{label}</td><td>{name.split(" ", 1)[1].capitalize()}</td><td class="n">{k["with"]} of {k["n-with"]}</td><td class="n">{k["without"]} of {k["n-without"]}</td></tr>')
        count[(test, name.split(' ')[0])] = (k['with'], k['without'], k['n-with'])
(src / 'readpath-rows.html').write_text('\n'.join(rows) + '\n', encoding='utf-8')
same = sum(1 for w, o, n in count.values() if w == o)
(src / 'readpath-findings.html').write_text(
    '{{m d-readpath|In ' + str(same) + ' of the ' + str(len(count)) + ' elements, the answers with the lines of the lookup and the answers without them had the same count. '
    + 'In the test with a test node, ' + str(count[("b", "K2")][0]) + ' of ' + str(count[("b", "K2")][2]) + ' answers with the lines gave the cause, and ' + str(count[("b", "K2")][1]) + ' of ' + str(count[("b", "K2")][2]) + ' without them.}}', encoding='utf-8')
print(open(src / 'readpath-findings.html').read())
