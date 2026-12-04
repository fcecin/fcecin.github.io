#!/usr/bin/env python3
"""score.py DIR: for each answer of DIR/answers, say which elements of DIR/key.json it has."""
import json, pathlib, re, sys
here = pathlib.Path(sys.argv[1]).resolve()
key = json.loads((here / 'key.json').read_text(encoding='utf-8'))
print('READPATH-HEAD|kind of session|run|element|found|words of the answer that match')
for f in sorted((here / 'answers').glob('*.txt')):
    kind, run = f.stem.rsplit('-', 1)
    text = f.read_text(encoding='utf-8')
    for name, pat in key.items():
        m = re.search(pat, text, re.I)
        words = ' '.join(text[max(0, m.start() - 40):m.end() + 40].split())[:170] if m else ''
        print(f'READPATH|{kind}|{run}|{name}|{"yes" if m else "no"}|{words}')
