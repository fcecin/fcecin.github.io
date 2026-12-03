#!/usr/bin/env python3
"""score.py KEY OUT_DIR: score the answers of the transfer test with the patterns of the key.

An answer file has the name TASK-CONDITION-RUN.txt. For the tasks "review" and "setup", an element
is found when its pattern of the key matches the answer, with no difference between capital and small
letters. For the task "triage", an element is found when the answer gives the word of the key for the
candidate. The script prints one line for each element and each answer, with the words that matched.
"""
import json, pathlib, re, sys
key = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
out = pathlib.Path(sys.argv[2])
print('SCORE-HEAD|task|condition|run|element|found|words of the answer that match')
total = {}
for f in sorted(out.glob('*.txt')):
    task, cond, run = f.stem.split('-')
    text = f.read_text(encoding='utf-8')
    found = 0
    if task == 'triage':
        got = dict(re.findall(r'(?m)^\W*([1-6])\W{1,6}(WRITE|DROP|RUN-FIRST)', text))
        for n, word in key['triage'].items():
            ok = got.get(n) == word
            found += ok
            print(f'SCORE|{task}|{cond}|{run}|candidate {n} is {word}|{"yes" if ok else "no"}|{got.get(n, "no word")}')
    else:
        for name, pat in key[task].items():
            m = re.search(pat, text, re.I)
            found += bool(m)
            words = ' '.join(text[max(0, m.start() - 30):m.end() + 30].split())[:160] if m else ''
            print(f'SCORE|{task}|{cond}|{run}|{name}|{"yes" if m else "no"}|{words}')
    total[(task, cond, run)] = (found, len(key[task]))
print('TOTAL-HEAD|task|condition|run|elements found|elements')
for (task, cond, run), (a, b) in sorted(total.items()):
    print(f'TOTAL|{task}|{cond}|{run}|{a}|{b}')
