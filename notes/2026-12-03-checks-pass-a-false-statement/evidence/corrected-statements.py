#!/usr/bin/env python3
"""corrected-statements.py [--gate WORK_DIR]: the statements that the notes of this site corrected.

Run it in a clone of the repository of the site. For each statement of the list CASES, it reads
the page of the note at the last commit that had the statement, and it prints the statement with
its basis mark. With --gate, it also makes a clone at that commit in WORK_DIR, and it runs the
checks of the site as they were at that commit (`tools/autonotes.py check`). The result of the
checks is the last line that they print. Then it prints, for each note of the commit NOTES_AT, the
number of the dated corrections of its page.
"""
import html, pathlib, re, shutil, subprocess, sys

# The commit of the site whose notes are counted. It has the six notes that this note is about.
NOTES_AT = '1451a4aa6f1d37926b0fabbc21bb5d1ea35244df'

# The note, the commit that corrected the statement, and words of the statement.
# The script reads the statement at the parent of that commit.
CASES = [
    ('2026-12-03-lightpush-send-time-budget', '10fbcc9', 'It failed when that request started at 4.7 s'),
    ('2026-12-03-exceptions-in-a-failure-count', '0cec736', 'No line there reads the cause'),
    ('2026-12-03-test-passed-without-its-code', '3015158', 'which is not a part of this list'),
    ('2026-12-03-resend-needs-another-peer', 'baa68fc', 'The peer that a send prefers'),
    ('2026-12-03-retry-after-reply-limit', 'e772890', 'creates a result that'),
    ('2026-12-03-retry-after-reply-limit', 'e772890', "it propagated at '+"),
    ('2026-12-03-retry-after-reply-limit', '3015158', 'after more than two such rounds in sequence'),
]

def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, check=True).stdout

def statement(page, words):
    i = page.index(words)
    a, b = page.rfind('<span data-b="', 0, i), page.find('</span>', i)
    raw = page[a:b]
    mark = re.match(r'<span data-b="(\w+)"', raw).group(1)
    raw = re.sub(r'<sup class="basis">.*?</sup>', '', raw, flags=re.S)
    return mark, ' '.join(html.unescape(re.sub(r'<[^>]+>', '', raw)).split())

gate_dir = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 and sys.argv[1] == '--gate' else None
gates = {}
print('STATEMENT-HEAD|note|last commit with the statement|basis mark|statement|checks of the site at that commit|commit of the correction')
for note, fix, words in CASES:
    before = git('rev-parse', fix + '~1').strip()
    mark, text = statement(git('show', f'{before}:notes/{note}/index.html'), words)
    result = 'not run'
    if gate_dir:
        if before not in gates:
            tree = gate_dir / before[:8]
            if not tree.exists():
                # A clone and not a work tree, because the older checks need `.git` as a directory.
                git('clone', '--quiet', '--no-checkout', '.', str(tree))
                subprocess.run(['git', 'checkout', '--quiet', '--detach', before], cwd=tree, check=True)
                cache = pathlib.Path('.git/autonotes-cache')
                if cache.is_dir():  # the names and the thread texts that the checks keep
                    shutil.copytree(cache, tree / '.git' / 'autonotes-cache')
            run = subprocess.run([sys.executable, 'tools/autonotes.py', 'check'], cwd=tree, capture_output=True, text=True)
            last = [l for l in (run.stdout + run.stderr).splitlines() if l.strip()]
            gates[before] = last[-1].strip() if last else f'no output, exit {run.returncode}'
        result = gates[before]
    print(f'STATEMENT|{note}|{before[:8]}|{mark}|{text}|{result}|{git("rev-parse", fix).strip()[:8]}')
print('CORRECTIONS-HEAD|note|dated corrections in the page|a correction names a reader with no knowledge of the work')
for note in git('ls-tree', '--name-only', NOTES_AT, 'notes/').split():
    page = git('show', f'{NOTES_AT}:{note}/index.html')
    m = re.search(r'<h2>Corrections</h2>(.*?)</section>', page, re.S)
    body = m.group(1) if m else ''
    dated = len(re.findall(r'<p[^>]*>\s*(?:January|February|March|April|May|June|July|August|September|October|November|December) \d+, \d{4}', body))
    reader = 'yes' if 'reader with no knowledge of the work' in body else 'no'
    print(f'CORRECTIONS|{pathlib.Path(note).name}|{dated}|{reader}')
