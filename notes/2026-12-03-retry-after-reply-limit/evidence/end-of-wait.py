#!/usr/bin/env python3
"""end-of-wait.py: the log lines that show what ended the wait of a send, from the logs of two runs.

It prints one line for each chosen log line of the second send ("A publishes, and never replies").
The time is in seconds after the line "starting keepalive" of that send. The time of day, the
thread id, the peer ids and the message hash of the log are not in the output.
"""
import datetime, html, json, re, sys
WANT = [
    ('starting keepalive', ['randomPeersKeepalive', 'allPeersKeepalive']),
    ('All pings failed', ['consecutiveFailures']),
    ('Too many consecutive ping failures, node likely disconnected. Killing all connections', ['consecutiveIterationFailures', 'maxAllowedConsecutiveFailures']),
    ('Failed to read response from peer', ['error']),
    ('Lightpush send attempt failed', ['tryCount', 'error']),
    ('Failed to send message', ['error']),
]
ANSI = re.compile(r'\x1b\[[0-9;]*m')
LINE = re.compile(r'^(\w{3}) (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\S* (.*)$')

def fields(rest):
    return dict((k, v if not v.startswith('"') else v[1:-1]) for k, v in re.findall(r'(\w+)=("(?:[^"\\]|\\.)*"|\S+)', rest))

def block(path, send):
    lines = [ANSI.sub('', l.rstrip('\n')) for l in open(path, encoding='utf-8', errors='replace')]
    ends = [i for i, l in enumerate(lines) if l.startswith('DUP|')]
    names = [lines[i].split('|')[1] for i in ends]
    k = names.index(send)
    return lines[ends[k - 1] + 1:ends[k] + 1]

def rows(path, send):
    out, t0 = [], None
    for l in block(path, send):
        if l.startswith('DUP|'):
            c = l.split('|')
            out.append((None, 'test', 'the result line of the send', f'last event at {c[9].strip()} s after the send: {c[10]}'))
            continue
        m = LINE.match(l)
        if not m:
            continue
        level, stamp, rest = m.groups()
        for text, keys in WANT:
            if rest.startswith(text + ' ') or rest == text:
                t = datetime.datetime.strptime(stamp, '%Y-%m-%d %H:%M:%S.%f')
                if text == 'starting keepalive':
                    t0 = t
                f = fields(rest[len(text):])
                src = f.get('file', '')
                out.append(((t - t0).total_seconds(), src, text, ', '.join(f'{k}={f[k]}' for k in keys if k in f)))
    return out

runs = json.load(open(sys.argv[1]))
send = 'A publishes, and never replies'
text, page, stats = ['WAIT-HEAD|run|seconds after the start of the keepalive|source line of the log call|log text|fields'], [], {}
for label, path in runs:
    rs = rows(path, send)
    stats[label] = [(None if t is None else f'{t:.2f}', src, msg, fl) for t, src, msg, fl in rs]
    for t, src, msg, fl in rs:
        at = '' if t is None else f'{t:.2f}'
        text.append(f'WAIT|{label}|{at}|{src}|{msg}|{fl}')
        page.append(f'    <tr><td>{html.escape(label)}</td><td class="n">{at}</td><td>{html.escape(msg)}</td><td>{html.escape(fl)}</td></tr>')
open(sys.argv[2], 'w').write('\n'.join(text) + '\n')
open(sys.argv[3], 'w').write('\n'.join(page) + '\n')
json.dump(stats, open(sys.argv[4], 'w'), indent=1)
print('\n'.join(text))
