#!/usr/bin/env python3
"""results-of-notes.py COMMIT: how the result of each note of the site starts, at one commit.

Run it in a clone of the repository of the site. For each note of the commit, it prints the
category of the note in the home page, the first words of its result, and if the result has
the words "Before the commit" or "With the fix". A result with these words tells of a fault
that a commit repaired.
"""
import html, re, subprocess, sys
commit = sys.argv[1]
git = lambda *a: subprocess.run(['git', *a], capture_output=True, text=True, check=True).stdout
index = git('show', f'{commit}:index.html')
category = {}
for name, body in re.findall(r'<h2 id="[^"]*">(?:<a id="[^"]*"></a>)?([^<]*)</h2>\s*<ul class="list">(.*?)</ul>', index, re.S):
    for note in re.findall(r'href="notes/([^/"]+)/"', body):
        category.setdefault(note, name.strip())
print('RESULT-HEAD|note|category|the result tells of a repaired fault|first words of the result')
count = {}
for path in git('ls-tree', '--name-only', commit, 'notes/').split():
    note = path.split('/')[-1]
    page = git('show', f'{commit}:{path}/index.html')
    m = re.search(r'<p class="result"[^>]*>(.*?)</p>', page, re.S)
    text = re.sub(r'<sup class="basis">.*?</sup>', '', m.group(1), flags=re.S)
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', '', text)).split())
    repaired = 'yes' if re.search(r'Before the commit|With the (two )?fix', text) else 'no'
    cat = category.get(note, 'not in the home page')
    count.setdefault(cat, [0, 0])
    count[cat][0] += 1
    count[cat][1] += repaired == 'yes'
    print(f'RESULT|{note}|{cat}|{repaired}|{" ".join(text.split()[:9])}')
print('COUNT-HEAD|category|notes|notes whose result tells of a repaired fault')
for cat, (n, r) in sorted(count.items()):
    print(f'COUNT|{cat}|{n}|{r}')
