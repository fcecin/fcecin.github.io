#!/usr/bin/env python3
"""mk.py SOURCE [NOTE_DIR]: write the page of a note from its source, then fill it.

SOURCE is `src/<note>/note.html`. Without NOTE_DIR, the page goes to `notes/<note>/index.html`.
The source is the page with short marks in the place of the long markup:

  {{r id id|sentence}}   a statement read at the cited sources
  {{m id|sentence}}      a measured statement, with the id of its data in the page
  {{o|sentence}}         a result of a model
  {{i|sentence}}         an inferred statement
  {{n|sentence}}         not a statement of fact
  {{cite ID REF}}        a cited line. REF is KEY:FILE:LINES with the keys of `src/keys.json`,
                         or owner/repo@<40 hex of the commit>:path:LINES. Add ` history` for an old commit.
  {{ref ID URL|label|quoted words}}   a cited thread or commit
  {{include FILE}}       the text of a file, with a path from the directory of the source

A table row or a number that comes from data is a file that a script wrote, and the source includes it.
"""
import json, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
src = pathlib.Path(sys.argv[1]).resolve()
out_dir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'notes' / src.parent.name
keys = json.loads((ROOT / 'src' / 'keys.json').read_text(encoding='utf-8'))
REPOS, FILES = keys['repos'], keys['files']

s = src.read_text(encoding='utf-8')
include = re.compile(r'\{\{include ([\w./-]+)\}\}')
for _ in range(8):  # an included file can include a file
    if not include.search(s):
        break
    s = include.sub(lambda m: (src.parent / m.group(1)).read_text(encoding='utf-8'), s)

def cite(m):
    cid, ref = m.group(1), m.group(2)
    if '@' in ref:
        repo_sha, path, lines = ref.rsplit(':', 2)
        repo, sha = repo_sha.split('@')
    else:
        base, key, lines = ref.split(':')
        repo, sha = REPOS[base]
        path = FILES[key]
    assert len(sha) == 40, ref
    history = ' data-history="1"' if m.group(3) else ''
    return f'<li id="{cid}" data-cite="{repo}@{sha}:{path}#L{lines}"{history}></li>'

s = re.sub(r'\{\{cite (c-[\w-]+) (\S+)( history)?\}\}', cite, s)
s = re.sub(r'\{\{ref (c-[\w-]+) (\S+)\|([^|]*)\|([^}]*)\}\}',
           lambda m: f'<li id="{m.group(1)}" data-ref="{m.group(2)}"><a href="{m.group(2)}">{m.group(3)}</a>' + (f': <q>{m.group(4)}</q>' if m.group(4) else '') + '</li>', s)
KIND = {'r': 'read', 'm': 'measured', 'o': 'model', 'i': 'inferred', 'n': 'none'}

def span(m):
    k, ids, text = m.group(1), m.group(2).split(), m.group(3)
    extra = ''
    if k == 'r':
        assert ids, text[:40]
        extra = f' data-c="{" ".join(ids)}"'
    elif k == 'm':
        assert len(ids) == 1, text[:40]
        extra = f' data-d="{ids[0]}"'
    else:
        assert not ids, text[:40]
    return f'<span data-b="{KIND[k]}"{extra}>{text}</span>'

s = re.sub(r'\{\{([rmoin])((?: [\w-]+)*)\|(.*?)\}\}', span, s, flags=re.S)
left = re.findall(r'\{\{[^}]{0,60}', s)
assert not left, left[:5]
out_dir.mkdir(parents=True, exist_ok=True)
out = out_dir / 'index.html'
out.write_text(s, encoding='utf-8')
sys.exit(subprocess.run([sys.executable, str(ROOT / 'tools' / 'autonotes.py'), 'fill', str(out)]).returncode)
