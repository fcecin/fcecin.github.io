#!/usr/bin/env python3
"""The checks of autonotes. Python 3 standard library, plus git, curl, node and java.

  tools/autonotes.py fill FILE...   Quote the cited lines in a note and write the marks of its statements.
  tools/autonotes.py check          The gate. It runs before each push, and a problem blocks the push.
  tools/autonotes.py ledger         Count the statements of each note by their basis.
  tools/autonotes.py stale          Compare each cited line with the current default branch of its repository.
  tools/autonotes.py for WORDS...   Before work on a file: the property of each note that cites a file with these words in its path.
  tools/autonotes.py used NOTE COMMIT still-true|wrong TEXT
                                    After the work: record that a session read the note, and what it found at that commit.
  tools/autonotes.py index          Write files.txt, the list of the cited files with the property of each note.

README.md has the form of a note that these commands read.

Environment:
  AUTONOTES_LOCAL   "owner/repo=dir;owner/repo=dir". Read these repositories from local clones.
  VNU_JAR           The path of vnu.jar, the Nu Html Checker. The default is tools/vnu.jar, which git ignores.
"""
import html, json, os, pathlib, re, subprocess, sys, time, urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASES = ('measured', 'read', 'model', 'inferred', 'none')
MARK = {'model': 'model', 'inferred': 'inferred'}
# Text in these elements is not a statement of the note.
SKIP_TAGS = {'script', 'style', 'svg', 'button', 'select', 'label', 'output', 'h1', 'h2', 'h3', 'h4', 'th', 'sup'}
SKIP_CLASSES = {'cited', 'legend', 'back', 'basis'}
VOID = {'meta', 'link', 'input', 'br', 'img', 'hr', 'source', 'col', 'wbr'}


def cache_dir():
    # In a work tree of git, `.git` is a file. The directory of git is then in another place.
    git_dir = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    d = (ROOT / git_dir if git_dir else ROOT / '.git') / 'autonotes-cache'
    d.mkdir(parents=True, exist_ok=True)
    return d


def local_repos():
    out = {}
    for item in os.environ.get('AUTONOTES_LOCAL', '').split(';'):
        if '=' in item:
            k, v = item.split('=', 1)
            out[k.strip()] = v.strip()
    return out


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def fetch(url):
    r = run(['curl', '-fsSL', '--max-time', '40', '-A', 'autonotes-check', url])
    return r.stdout if r.returncode == 0 else None


def api(path):
    """A GitHub API answer as text, with the login of `gh` when it is available."""
    r = run(['gh', 'api', path])
    if r.returncode == 0:
        return r.stdout
    return fetch('https://api.github.com/' + path)


def source(repo, commit, path):
    """The lines of a file at a commit, from a local clone or from GitHub."""
    d = local_repos().get(repo)
    if d:
        r = run(['git', '-C', d, 'show', f'{commit}:{path}'])
        if r.returncode == 0:
            return r.stdout.split('\n')
    f = cache_dir() / 'src' / repo / commit / path
    if not f.exists():
        text = fetch(f'https://raw.githubusercontent.com/{repo}/{commit}/{path}')
        if text is None:
            return None
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding='utf-8')
    return f.read_text(encoding='utf-8').split('\n')


def line_range(spec):
    a, _, b = spec.partition('-')
    return int(a), int(b or a)


def cited_text(repo, commit, path, spec):
    lines = source(repo, commit, path)
    a, b = line_range(spec)
    if lines is None or b > len(lines):
        return None
    return '\n'.join(x.rstrip() for x in lines[a - 1:b])


def ref_text(url):
    """The text of a GitHub pull request, issue or commit, for the check of quoted words."""
    f = cache_dir() / 'ref' / re.sub(r'[^\w.-]', '_', url)
    if f.exists() and time.time() - f.stat().st_mtime < 86400:
        return f.read_text(encoding='utf-8')
    m = re.fullmatch(r'https://github\.com/([\w.-]+/[\w.-]+)/(pull|issues|commit)/(\w+)', url)
    if not m:
        return None
    repo, kind, key = m.groups()
    base = f'repos/{repo}/commits/{key}' if kind == 'commit' else f'repos/{repo}/issues/{key}'
    paths = [base] if kind == 'commit' else [base, base + '/comments?per_page=100', f'repos/{repo}/pulls/{key}/comments?per_page=100']
    parts = []
    for path in paths:
        text = api(path)
        if text is None:
            continue
        d = json.loads(text)
        for item in (d if isinstance(d, list) else [d]):
            parts += [str(item.get('title') or ''), str(item.get('body') or ''), str((item.get('commit') or {}).get('message') or '')]
    if not parts:
        return None
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('\n'.join(parts), encoding='utf-8')
    return f.read_text(encoding='utf-8')


def blob_url(repo, commit, path, spec):
    a, b = line_range(spec)
    return f'https://github.com/{repo}/blob/{commit}/{path}#L{a}' + (f'-L{b}' if b != a else '')


# ---- A small tree of the page ----
class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.kids = tag, dict(attrs), parent, []

    def classes(self):
        return set((self.attrs.get('class') or '').split())

    def walk(self):
        yield self
        for k in self.kids:
            if isinstance(k, Node):
                yield from k.walk()

    def text(self):
        return ''.join(k if isinstance(k, str) else k.text() for k in self.kids)

    def find(self, pred):
        return [n for n in self.walk() if pred(n)]

    def up(self):
        n = self.parent
        while n is not None:
            yield n
            n = n.parent


class Tree(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node('#root', {}, None)
        self.cur = self.root
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not None and n.tag != tag:
            n = n.parent
        if n is not None and n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def note_pages():
    return sorted(ROOT.glob('notes/*/index.html'))


def pages():
    return [ROOT / 'index.html'] + note_pages()


def rel(p):
    return str(pathlib.Path(p).resolve().relative_to(ROOT))


# ---- fill ----
CITE_LI = re.compile(r'<li id="(c-[\w-]+)" data-cite="([^"@]+)@([0-9a-f]{40}):([^"#]+)#L([\d-]+)"( data-history="1")?>.*?</li>', re.S)
SPAN = re.compile(r'<span data-b="(\w+)"((?: data-[cd]="[^"]*")*)>(.*?)</span>', re.S)
SUP = re.compile(r'\s*<sup class="basis">.*?</sup>', re.S)


def fill(path):
    s = pathlib.Path(path).read_text(encoding='utf-8')
    order, problems = [], []

    def li(m):
        cid, repo, commit, fpath, spec, history = m.groups()
        text = cited_text(repo, commit, fpath, spec)
        if text is None:
            problems.append(f'{cid}: no source for {repo}@{commit[:8]}:{fpath}#L{spec}')
            return m.group(0)
        name = fpath.split('/')[-1]
        a, b = line_range(spec)
        where = f'line {a}' if a == b else f'lines {a} to {b}'
        return (f'<li id="{cid}" data-cite="{repo}@{commit}:{fpath}#L{spec}"{history or ""}>'
                f'<a href="{blob_url(repo, commit, fpath, spec)}">{name}, {where}</a>, '
                f'at <code>{commit[:8]}</code> of <code>{repo}</code>'
                f'<pre><code>{html.escape(text, quote=False)}</code></pre></li>')

    s = CITE_LI.sub(li, s)
    order = re.findall(r'<li id="(c-[\w-]+)" data-(?:cite|ref)="', s)
    number = {cid: i + 1 for i, cid in enumerate(order)}

    def span(m):
        basis, extra, body = m.groups()
        body = SUP.sub('', body)
        attrs = dict(re.findall(r'data-([cd])="([^"]*)"', extra))
        if basis == 'read':
            ids = attrs.get('c', '').split()
            for cid in ids:
                if cid not in number:
                    problems.append(f'a statement cites {cid}, which is not in the list of cited code')
            mark = ', '.join(f'<a href="#{cid}">{number.get(cid, "?")}</a>' for cid in ids)
        elif basis == 'measured':
            d = attrs.get('d', '')
            mark = f'<a href="#{d}">run</a>'
        else:
            mark = MARK.get(basis, '')
        sup = f'<sup class="basis">{mark}</sup>' if mark else ''
        return f'<span data-b="{basis}"{extra}>{body}{sup}</span>'

    s = SPAN.sub(span, s)
    pathlib.Path(path).write_text(s, encoding='utf-8')
    print(f'{rel(path)}: {len(order)} cited sources, {len(SPAN.findall(s))} statements')
    for p in problems:
        print('  PROBLEM', p)
    return len(problems)


# ---- the parts of a note ----
def basis_of(node):
    for n in [node] + list(node.up()):
        b = n.attrs.get('data-b')
        if b:
            return b, n
    return None, None


def skipped(node):
    for n in [node] + list(node.up()):
        if n.tag in SKIP_TAGS or n.classes() & SKIP_CLASSES:
            return True
    return False


def statements(tree):
    """Each element with a basis that has no ancestor with a basis."""
    main = tree.root.find(lambda n: n.tag == 'main')
    out = []
    for n in (main[0].walk() if main else []):
        if n.attrs.get('data-b') and not any(a.attrs.get('data-b') for a in n.up()):
            out.append(n)
    return out


def citations(tree):
    out = []
    for n in tree.root.find(lambda n: n.tag == 'li' and 'data-cite' in n.attrs):
        m = re.fullmatch(r'([^@]+)@([0-9a-f]{40}):([^#]+)#L([\d-]+)', n.attrs['data-cite'])
        pre = n.find(lambda k: k.tag == 'pre')
        out.append((n, m.groups() if m else None, pre[0].text() if pre else None))
    return out


def check_note(path, tree, problems):
    name = rel(path)

    def bad(msg):
        problems.append(f'{name}: {msg}')

    main = tree.root.find(lambda n: n.tag == 'main')
    if not main:
        return bad('no <main>')
    result = tree.root.find(lambda n: 'result' in n.classes())
    if not result or not result[0].text().strip():
        bad('no result sentence (class "result")')
    # Each text of the note has a basis, and no text has code of a template that did not run.
    template = re.compile(r"""\{\{|\}\}|\$\{|'\s*\+\s*\w|[\w\]]\s*\+\s*'""")
    def texts(n):
        for k in n.kids:
            if isinstance(k, str):
                if re.search(r'[A-Za-z]{3}', k) and not skipped(n) and basis_of(n)[0] is None:
                    bad(f'text with no basis: "{" ".join(k.split())[:70]}"')
                if n.tag not in ('pre', 'code', 'script', 'style') and not any(u.tag in ('pre', 'code', 'script') for u in n.up()):
                    m = template.search(k)
                    if m:
                        bad(f'text with template code: "{" ".join(k[max(0, m.start() - 25):m.end() + 25].split())}"')
            else:
                texts(k)
    texts(main[0])
    ids = {n.attrs['id'] for n in tree.root.walk() if 'id' in n.attrs}
    cited = {}
    squash = lambda t: ' '.join(t.split())
    for li in tree.root.find(lambda n: n.tag == 'li' and 'data-ref' in n.attrs):
        cited[li.attrs.get('id')] = None
        text = ref_text(li.attrs['data-ref'])
        links = li.find(lambda k: k.tag == 'a')
        if not links or links[0].attrs.get('href') != li.attrs['data-ref']:
            bad(f'{li.attrs.get("id")}: the link is not the link of the cited source')
        for q in li.find(lambda k: k.tag == 'q'):
            if text is None:
                bad(f'{li.attrs.get("id")}: the cited source is not available: {li.attrs["data-ref"]}')
            elif squash(q.text()) not in squash(text):
                bad(f'{li.attrs.get("id")}: the cited source does not have the quoted words "{squash(q.text())[:50]}"')
    for li, parts, quoted in citations(tree):
        if not parts or quoted is None:
            bad(f'cited code {li.attrs.get("id")} is not filled. Run "tools/autonotes.py fill".')
            continue
        cited[li.attrs.get('id')] = parts
        text = cited_text(*parts)
        if text is None:
            bad(f'{li.attrs.get("id")}: the source is not available: {parts[0]}@{parts[1][:8]}:{parts[2]}#L{parts[3]}')
        elif text.rstrip('\n') != quoted.rstrip('\n'):
            bad(f'{li.attrs.get("id")}: the quoted text is not the text of the source line')
        links = li.find(lambda k: k.tag == 'a')
        if not links or links[0].attrs.get('href') != blob_url(*parts):
            bad(f'{li.attrs.get("id")}: the link is not the link of the cited line')
    for n in statements(tree):
        b = n.attrs['data-b']
        if b not in BASES:
            bad(f'unknown basis "{b}"')
        if b == 'read':
            cs = (n.attrs.get('data-c') or '').split()
            if not cs:
                bad(f'a read statement cites no line: "{" ".join(n.text().split())[:60]}"')
            for c in cs:
                if c not in cited:
                    bad(f'a statement cites {c}, which is not in the list of cited code')
        if b == 'measured':
            d = n.attrs.get('data-d') or n.attrs.get('id')
            if not d or d not in ids:
                bad(f'a measured statement names no data of the page: "{" ".join(n.text().split())[:60]}"')
        if n.tag == 'span' and b in ('read', 'measured', 'model', 'inferred'):
            if not n.find(lambda k: k.tag == 'sup' and 'basis' in k.classes()):
                bad('a statement has no visible mark. Run "tools/autonotes.py fill".')
        if n.tag == 'table' and b == 'measured' and not n.find(lambda k: k.tag == 'td'):
            bad('a table of measured data has no row in the page source')
    # A link to a code line is only in the list of cited code.
    for a in tree.root.find(lambda n: n.tag == 'a' and re.search(r'/blob/[0-9a-f]{7,40}/.*#L\d', n.attrs.get('href', ''))):
        if not any('data-cite' in u.attrs for u in a.up()):
            bad(f'a code line link is outside the list of cited code: {a.attrs["href"][-60:]}')
    for dev in tree.root.find(lambda n: 'device' in n.classes()):
        kind = dev.attrs.get('data-basis')
        if kind == 'measured':
            script = dev.attrs.get('data-check')
            f = path.parent / (script or '')
            if not script or not f.is_file():
                bad('a measured device names no check script (data-check)')
            else:
                r = run(['node', f.name], cwd=path.parent)
                print(f'  device check {name[:-10]}{script}: exit {r.returncode}')
                for line in (r.stdout + r.stderr).strip().split('\n')[-4:]:
                    print('    ' + line)
                if r.returncode != 0:
                    bad(f'the device does not reproduce its data ({script})')
        elif kind == 'model':
            if not dev.find(lambda k: 'model-note' in k.classes()):
                bad('a model device has no visible text that says that it is a model (class "model-note")')
        else:
            bad('a device has no data-basis ("measured" or "model")')
    ver = tree.root.find(lambda n: 'data-verified-commit' in n.attrs)
    if not ver or not re.fullmatch(r'[0-9a-f]{40}', ver[0].attrs['data-verified-commit']) or not ver[0].attrs.get('data-verified-date'):
        bad('no commit and date of the last verification (data-verified-commit, data-verified-date)')


def own_commit_has(url):
    """True for a link to a file of this repository at a commit that the next push sends."""
    origin = run(['git', 'remote', 'get-url', 'origin'], cwd=ROOT).stdout.strip()
    m = re.search(r'github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$', origin)
    if not m:
        return False
    link = re.fullmatch(r'https://github\.com/' + re.escape(m.group(1)) + r'/blob/([0-9a-f]{40})/([^#]+)(?:#.*)?', url)
    if not link:
        return False
    sha, path = link.groups()
    in_head = run(['git', 'merge-base', '--is-ancestor', sha, 'HEAD'], cwd=ROOT).returncode == 0
    return in_head and run(['git', 'cat-file', '-e', f'{sha}:{path}'], cwd=ROOT).returncode == 0


def check_links(path, tree, problems, offline, status):
    name = rel(path)
    ids_of = {}

    def ids(p):
        if p not in ids_of:
            t = Tree(p.read_text(encoding='utf-8'))
            ids_of[p] = {n.attrs['id'] for n in t.root.walk() if 'id' in n.attrs}
        return ids_of[p]

    for n in tree.root.walk():
        for attr in ('href', 'src'):
            url = n.attrs.get(attr)
            if not url or url.startswith(('mailto:', 'data:')):
                continue
            if url.startswith(('http://', 'https://')):
                if own_commit_has(url):
                    continue
                if offline:
                    continue
                key = url.split('#')[0]
                if key not in status:
                    r = run(['curl', '-s', '-o', '/dev/null', '-L', '--max-time', '30', '-A', 'autonotes-check', '-w', '%{http_code}', key])
                    status[key] = r.stdout.strip()
                if status[key] != '200':
                    problems.append(f'{name}: link answers {status[key]}: {url}')
                continue
            target, _, frag = url.partition('#')
            p = (path.parent / target).resolve() if target else path
            if p.is_dir():
                p = p / 'index.html'
            if not p.is_file():
                problems.append(f'{name}: the link target is not a file: {url}')
            elif frag and p.suffix == '.html' and frag not in ids(p):
                problems.append(f'{name}: no element with the id "{frag}" in {rel(p)}')


def check_index(problems):
    tree = Tree((ROOT / 'index.html').read_text(encoding='utf-8'))
    listed = {a.attrs.get('href', '').rstrip('/') for a in tree.root.find(lambda n: n.tag == 'a')}
    for p in note_pages():
        if f'notes/{p.parent.name}' not in listed:
            problems.append(f'index.html: the note {p.parent.name} is not in the list')


# ---- the read path ----
PROPERTY_BAD = re.compile(r'Before the (commit|fix)|With the (two )?fix')
PROPERTY_MAX = 240
FILES_HEAD = (
    '# Each line: a repository, a file that a note cites, the note, the uses of the note, and the property\n'
    '# that the note gives. Before work on a file, read each line with its path.\n'
    '# The fields have a tab between them. tools/autonotes.py index writes this file.\n'
)


def property_of(tree):
    """The property of a note, from its element with the class "property"."""
    found = tree.root.find(lambda n: 'property' in n.classes())

    def text(n):
        return ''.join(k if isinstance(k, str) else ('' if k.tag == 'sup' else text(k)) for k in n.kids)

    return ' '.join(text(found[0]).split()) if found else ''


def pending_properties():
    """The notes that still have no property. `tools/property-pending.txt` has one name of a note in each line."""
    f = ROOT / 'tools' / 'property-pending.txt'
    if not f.exists():
        return set()
    return {l.strip() for l in f.read_text(encoding='utf-8').split('\n') if l.strip() and not l.startswith('#')}


def uses_of(note_dir):
    """The uses of a note: the lines of its file `uses.txt`, each with a date, a commit, a result and a text."""
    f = note_dir / 'uses.txt'
    if not f.exists():
        return []
    return [l.split('\t') for l in f.read_text(encoding='utf-8').split('\n') if l.strip() and not l.startswith('#')]


def files_index():
    """One row for each file that a note cites. A file under `notes/` of this repository is evidence, and has no row."""
    track = json.loads((ROOT / 'tools' / 'repos.json').read_text())
    own = {}

    def is_own(commit):
        if commit not in own:
            own[commit] = run(['git', 'cat-file', '-e', commit + '^{commit}'], cwd=ROOT).returncode == 0
        return own[commit]

    rows = []
    for p in note_pages():
        tree = Tree(p.read_text(encoding='utf-8'))
        prop = property_of(tree) or 'This note has no property yet.'
        uses = uses_of(p.parent)
        used = f'{len(uses)} uses' + (f', last {uses[-1][0]} at {uses[-1][1][:8]}: {uses[-1][2]}' if uses else '')
        files = set()
        for n, parts, _ in citations(tree):
            if not parts:
                continue
            repo, commit, path, spec = parts
            if path.startswith('notes/') and is_own(commit):
                continue
            files.add((track.get(repo, repo), path))
        for repo, path in files:
            rows.append((repo, path, f'notes/{p.parent.name}/', used, prop))
    return sorted(rows)


def files_text():
    return FILES_HEAD + ''.join('\t'.join(r) + '\n' for r in files_index())


def write_index():
    (ROOT / 'files.txt').write_text(files_text(), encoding='utf-8')
    return 0


def check_read_path(problems):
    pending = pending_properties()
    for p in note_pages():
        name = p.parent.name
        prop = property_of(Tree(p.read_text(encoding='utf-8')))
        if not prop:
            if name not in pending:
                problems.append(f'{rel(p)}: no property (class "property"), and the note is not in tools/property-pending.txt')
            continue
        if name in pending:
            problems.append(f'tools/property-pending.txt: the note {name} has a property. Remove its line.')
        if PROPERTY_BAD.search(prop):
            problems.append(f'{rel(p)}: the property tells of a repaired fault. Give what is true of the code now.')
        if len(prop) > PROPERTY_MAX:
            problems.append(f'{rel(p)}: the property has {len(prop)} characters, and the limit is {PROPERTY_MAX}')
    f = ROOT / 'files.txt'
    if not f.exists() or f.read_text(encoding='utf-8') != files_text():
        problems.append('files.txt is not current. Run "tools/autonotes.py index".')
    print(f'  read path: {len(files_index())} lines of files.txt, {len(pending)} notes with no property yet')


def notes_for(words):
    """Print the property of each note that cites a file with each of `words` in its repository and path."""
    hits = {}
    for repo, path, note, used, prop in files_index():
        if all(w.lower() in f'{repo}/{path}'.lower() for w in words):
            hits.setdefault((note, used, prop), []).append(f'{repo}: {path}')
    if not hits:
        print('No note cites a file with these words in its path.')
        return 0
    for (note, used, prop), files in sorted(hits.items()):
        print(f'{note}  ({used})')
        print(f'  {prop}')
        for f in files:
            print(f'    {f}')
    print()
    print('After the work, record what you found for each note that you read:')
    print('  tools/autonotes.py used NOTE COMMIT still-true TEXT   (COMMIT is the commit of the code that you worked on)')
    print('  tools/autonotes.py used NOTE COMMIT wrong TEXT        (and add a dated correction to the note)')
    return 0


def record_use(note, commit, result, text):
    if result not in ('still-true', 'wrong'):
        sys.exit('used: the result is "still-true" or "wrong"')
    if not re.fullmatch(r'[0-9a-f]{7,40}', commit):
        sys.exit('used: give the commit of the code as 7 to 40 hex characters')
    d = ROOT / 'notes' / pathlib.Path(note.rstrip('/')).name
    if not (d / 'index.html').exists():
        sys.exit(f'used: no note {d.name}')
    f = d / 'uses.txt'
    head = '' if f.exists() else '# Each line: the date, the commit of the code, the result, and the work that read the note.\n'
    line = '\t'.join([time.strftime('%Y-%m-%d'), commit, result.replace('-', ' '), ' '.join(text.split())])
    with open(f, 'a', encoding='utf-8') as out:
        out.write(head + line + '\n')
    return write_index()


# ---- copies ----
def check_copies(problems):
    """`tools/copies.json` is a list of pairs. The second file of a pair must be a copy of the first."""
    f = ROOT / 'tools' / 'copies.json'
    if not f.exists():
        return
    for a, b in json.loads(f.read_text(encoding='utf-8')):
        if not (ROOT / b).exists() or (ROOT / a).read_bytes() != (ROOT / b).read_bytes():
            problems.append(f'{b} is not a copy of {a}')


# ---- leak scan ----
def cited_repos():
    repos = set()
    for p in note_pages():
        for _, parts, _ in citations(Tree(p.read_text(encoding='utf-8'))):
            if parts:
                repos.add(parts[0])
    return sorted(repos)


def deny_list():
    """Names, logins and email addresses of the authors of the cited repositories. It stays in .git."""
    f = cache_dir() / 'deny.json'
    repos = cited_repos()
    if f.exists():
        d = json.loads(f.read_text())
        if d.get('repos') == repos and time.time() - d.get('at', 0) < 7 * 86400:
            return d
    names, logins, emails, missing = set(), set(), set(), []
    for repo in repos:
        local = local_repos().get(repo)
        if local:
            r = run(['git', '-C', local, 'log', '--all', '--format=%aN%x09%aE%x09%cN%x09%cE'])
            for line in set(r.stdout.split('\n')):
                parts = line.split('\t')
                if len(parts) == 4:
                    names.update((parts[0], parts[2]))
                    emails.update((parts[1], parts[3]))
        for kind, pages in (('contributors', 10), ('commits', 5)):
            for page in range(1, pages + 1):
                text = api(f'repos/{repo}/{kind}?per_page=100&page={page}')
                try:
                    items = json.loads(text) if text else None
                except ValueError:
                    items = None
                if not isinstance(items, list):
                    missing.append(f'{repo} {kind}')
                    break
                if not items:
                    break
                for i in items:
                    if kind == 'contributors':
                        logins.add(i.get('login') or '')
                    else:
                        for who in ('author', 'committer'):
                            logins.add((i.get(who) or {}).get('login') or '')
                            person = (i.get('commit') or {}).get(who) or {}
                            names.add(person.get('name') or '')
                            emails.add(person.get('email') or '')
    clean = lambda xs, n: sorted({x.strip() for x in xs if len(x.strip()) >= n and '[bot]' not in x and x.strip() != 'GitHub'})
    d = {'repos': repos, 'at': time.time(), 'names': clean(names, 5), 'logins': clean(logins, 4),
         'emails': clean((e for e in emails if 'noreply' not in e), 6), 'missing': missing}
    if not missing:
        f.write_text(json.dumps(d))
    return d


def leak_scan(problems):
    patterns = [l.strip() for l in (ROOT / 'tools' / 'leak-patterns.txt').read_text().split('\n') if l.strip() and not l.startswith('#')]
    allow = [l.strip() for l in (ROOT / 'tools' / 'leak-allow.txt').read_text().split('\n') if l.strip() and not l.startswith('#')]
    deny = deny_list()
    for m in deny.get('missing', []):
        problems.append(f'the list of author names is not complete, no answer for {m}')
    words = []
    for n in deny['names']:
        words.append((n, re.compile(r'(?<![\w-])' + re.escape(n) + r'(?![\w-])', re.I)))
        first = n.split()[0]
        if len(n.split()) > 1 and len(first) >= 4 and first.isalpha():
            words.append((first, re.compile(r'(?<![\w-])' + re.escape(first) + r'(?![\w-])')))
    for n in deny['logins'] + deny['emails']:
        words.append((n, re.compile(r'(?<![\w.-])' + re.escape(n) + r'(?![\w-])', re.I)))
    files = set(run(['git', 'ls-files'], cwd=ROOT).stdout.split('\n')) | set(run(['git', 'ls-files', '-o', '--exclude-standard'], cwd=ROOT).stdout.split('\n'))
    n_files = 0
    for name in sorted(f for f in files if f and not f.startswith('demo/') and 'tools/leak-' not in f):
        p = ROOT / name
        try:
            text = p.read_text(encoding='utf-8')
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        n_files += 1
        for a in allow:
            text = re.sub(a, ' ', text)
        for pat in patterns:
            for m in re.finditer(pat, text):
                problems.append(f'{name}: leak pattern /{pat}/ matches "{m.group(0)[:50]}"')
        seen = set()
        for word, rx in words:
            if word not in seen and rx.search(text):
                seen.add(word)
                problems.append(f'{name}: the text has a name of the deny list ({len(word)} characters, starts with "{word[:2]}")')
    print(f'  leak scan: {n_files} files, {len(patterns)} patterns, {len(words)} names of {len(deny["repos"])} repositories')


def vnu(problems):
    jar = os.environ.get('VNU_JAR', str(ROOT / 'tools' / 'vnu.jar'))
    if not os.path.isfile(jar):
        problems.append('vnu.jar is not available. Get it from the releases of github.com/validator/validator, and set VNU_JAR.')
        return
    r = run(['java', '-jar', jar, '--errors-only', '--format', 'gnu'] + [str(p) for p in pages()])
    for line in (r.stdout + r.stderr).split('\n'):
        if line.strip():
            problems.append('html: ' + line.replace(f'file:{ROOT}/', '').strip()[:230])
    print(f'  html check: {len(pages())} pages with the Nu Html Checker')


def check(offline=False):
    problems, status = [], {}
    f = cache_dir() / 'links.json'
    if f.exists() and time.time() - f.stat().st_mtime < 86400:
        status = {k: v for k, v in json.loads(f.read_text()).items() if v == '200'}
    for p in pages():
        tree = Tree(p.read_text(encoding='utf-8'))
        if p.parent != ROOT:
            check_note(p, tree, problems)
        check_links(p, tree, problems, offline, status)
    f.write_text(json.dumps(status))
    print(f'  links: {len(status)} external links answer 200')
    check_index(problems)
    check_read_path(problems)
    check_copies(problems)
    leak_scan(problems)
    vnu(problems)
    ledger()
    for p in problems:
        print('PROBLEM', p)
    print('GATE PASS' if not problems else f'GATE FAIL, {len(problems)} problems')
    return 1 if problems else 0


def ledger():
    for p in note_pages():
        counts = dict.fromkeys(BASES, 0)
        for n in statements(Tree(p.read_text(encoding='utf-8'))):
            counts[n.attrs['data-b']] = counts.get(n.attrs['data-b'], 0) + 1
        print(f'  ledger {p.parent.name}: ' + ', '.join(f'{k} {v}' for k, v in counts.items()))


def stale():
    """Find each cited line in the current default branch of its repository."""
    track = json.loads((ROOT / 'tools' / 'repos.json').read_text())
    heads = {}

    def head(repo):
        if repo not in heads:
            info = json.loads(api(f'repos/{repo}') or '{}')
            branch = info.get('default_branch')
            c = json.loads(api(f'repos/{repo}/commits/{branch}') or '{}') if branch else {}
            if not c.get('sha'):
                sys.exit(f'stale: no answer for the default branch of {repo}')
            heads[repo] = (branch, c.get('sha'))
        return heads[repo]

    for p in note_pages():
        tree = Tree(p.read_text(encoding='utf-8'))
        counts, lines = {}, []
        for li, parts, quoted in citations(tree):
            if not parts or quoted is None:
                continue
            repo, commit, path, spec = parts
            if li.attrs.get('data-history'):
                # A line of an old commit, cited as history.
                counts['history'] = counts.get('history', 0) + 1
                continue
            target = track.get(repo, repo)
            branch, sha = head(target)
            now = source(target, sha, path) if sha else None
            want = [x.strip() for x in quoted.rstrip('\n').split('\n')]
            if now is None:
                state = 'file not found'
            else:
                stripped = [x.strip() for x in now]
                at = [i + 1 for i in range(len(stripped) - len(want) + 1) if stripped[i:i + len(want)] == want]
                a = line_range(spec)[0]
                if not at:
                    state = 'not in the default branch' if target != repo else 'changed'
                elif a in at and target == repo:
                    state = 'same line'
                else:
                    state = f'same text, line {min(at, key=lambda x: abs(x - a))}'
            key = state.split(',')[0]
            counts[key] = counts.get(key, 0) + 1
            if key not in ('same line', 'same text'):
                lines.append(f'    {li.attrs.get("id")}: {state} ({target}@{(sha or "?")[:8]}:{path.split("/")[-1]}#L{spec})')
        heads_text = ', '.join(f'{r} {b}@{(s or "?")[:8]}' for r, (b, s) in sorted(heads.items()))
        print(f'  stale {p.parent.name}: ' + (', '.join(f'{k} {v}' for k, v in sorted(counts.items())) or 'no cited line'))
        for l in lines:
            print(l)
    print('  default branches: ' + heads_text)
    return 0


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    if args[0] == 'fill':
        return 1 if sum(fill(f) for f in args[1:]) else 0
    if args[0] == 'check':
        return check(offline='--offline' in args)
    if args[0] == 'ledger':
        ledger()
        return 0
    if args[0] == 'stale':
        return stale()
    if args[0] == 'index':
        return write_index()
    if args[0] == 'for' and len(args) > 1:
        return notes_for(args[1:])
    if args[0] == 'used' and len(args) >= 5:
        return record_use(args[1], args[2], args[3], ' '.join(args[4:]))
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
