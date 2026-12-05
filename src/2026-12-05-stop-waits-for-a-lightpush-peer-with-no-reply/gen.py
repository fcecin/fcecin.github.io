#!/usr/bin/env python3
"""gen.py: the table rows and the numbers of this note, from the lines of its runs.

Run it in the root of the repository.
"""
import html, pathlib, re
SL = '2026-12-05-stop-waits-for-a-lightpush-peer-with-no-reply'
src = pathlib.Path(f'src/{SL}')
ev = pathlib.Path(f'notes/{SL}/evidence')

def lines(name):
    return [l.rstrip('\n') for l in open(ev / name, encoding='utf-8')]

# The stop of the send service, at two commits.
rows, stops = [], {}
for commit, label, name in [
    ('5c3295c6', '<code>master</code>', 'master-stop.lines.txt'),
    ('f47fa33f', 'the proposed change', 'proposed-change.lines.txt'),
]:
    scenario = None
    for l in lines(name):
        c = l.split('|')
        if c[0] == 'STOP':
            scenario, secs = c[1], c[2]
        elif l.startswith('[Summary]') and scenario:
            test = re.search(r'\(([0-9.]+)s\)', l).group(1)
            stops[(commit, scenario[:2])] = secs
            rows.append(f'    <tr><td><code>{commit}</code>, {label}</td><td>{html.escape(scenario[3:].capitalize())}</td><td class="n">{secs}</td><td class="n">{test}</td></tr>')
            scenario = None
assert len(rows) == 4, rows
(src / 'rows-stop.html').write_text('\n'.join(rows) + '\n', encoding='utf-8')
m10, m26 = float(stops[('5c3295c6', '10')]), float(stops[('5c3295c6', '26')])
assert 500 < m10 < 620 and 500 < m26 < 620
assert stops[('f47fa33f', '10')] == '0.00' and stops[('f47fa33f', '26')] == '0.00'
(src / 'stop-master.html').write_text(f'{m10:.2f} s and {m26:.2f} s', encoding='utf-8')

# The debug lines of one run on master, with the time from the start of the stop.
dbg = [l for l in lines('debug-run.lines.txt') if l.startswith('DBGM') or l.startswith('STOP')]
start = next(i for i, l in enumerate(dbg) if 'stop: cancel of' in l)
t0 = int(dbg[start].split()[-1])
out = []
for l in dbg[start:]:
    if l.startswith('STOP'):
        out.append('    <tr><td class="n"></td><td>The test waits 30 s for the stop. Then it completes the future that the handler of the peer waits for.</td></tr>')
        continue
    words = l.split()
    t = int(words[-1]) - t0
    text = ' '.join(words[1:-1])
    out.append(f'    <tr><td class="n">{t}</td><td><code>{html.escape(text)}</code></td></tr>')
assert any('closeWithEOF end' in o and '>30<' in o for o in out), out
(src / 'rows-debug.html').write_text('\n'.join(out) + '\n', encoding='utf-8')

# The mutation that puts the close of master back, against the two forms of the test.
mut = lines('mutation.lines.txt')
first = next(l for l in mut[:mut.index('# The test with a stream that gives no reply and does not end:')] if 'A3 ' in l)
second = next(l for l in mut[mut.index('# The test with a stream that gives no reply and does not end:'):] if 'A3 ' in l)
assert first.startswith('SURVIVED') and second.startswith('KILLED')
(src / 'rows-mut.html').write_text(
    '    <tr><td>A real stream, and a cancel just after the server read the request</td><td>Passed</td></tr>\n'
    '    <tr><td>A stream that gives no reply and does not end</td><td>Failed</td></tr>\n', encoding='utf-8')
print('rows written')
