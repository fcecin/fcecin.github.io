#!/usr/bin/env python3
"""Write the rows and the numbers of the note from evidence/results.table.txt."""
import html, pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = [l.split('\t') for l in data.read_text().splitlines()]
builds = {k: sorted({tuple(r[:4]) for r in rows if r[1] == k}) for k in ('stock', 'copy')}
forms = list(dict.fromkeys(r[4] for r in rows))
out, wrong, two = [], 0, 0
for form in forms:
    value = {}
    for kind in builds:
        found = {(r[5], r[6]) for r in rows if r[4] == form and r[1] == kind}
        assert len(found) == 1, (form, found)   # each build gave the same value
        value[kind], correct = found.pop()
    assert value['copy'] == correct, form
    is_two = not form.startswith('let')
    two += is_two
    bad = value['stock'] != correct
    wrong += bad
    cell = f'<strong>{html.escape(value["stock"])}</strong>' if bad else html.escape(value['stock'])
    out.append(f'    <tr><td><code>{html.escape(form)}</code></td><td>{html.escape(correct)}</td>'
               f'<td>{cell}</td><td>{html.escape(value["copy"])}</td></tr>')
(here / 'rows.html').write_text('\n'.join(out) + '\n')
names = lambda i: sorted({b[i] for b in builds['stock']}, key=lambda v: [int(x) if x.isdigit() else x for x in v.split('.')] if i == 2 else v)
nims = names(2)
late = [l.split('\t') for l in (data.parent / 'late.table.txt').read_text().splitlines()]
values = {kind: {r[3] for r in late if r[2] == kind} for kind in ('lent int', 'int')}
assert all(len(v) == 1 for v in values.values()), values
count = len({tuple(r[:2]) for r in late})
assert {(r[2], r[4]) for r in late} == {('lent int', 'nnkHiddenDeref'), ('int', 'nnkCall')}
cells = {(v, m): {r[2]: r[3] for r in late if r[:2] == [v, m]} for v, m in dict.fromkeys((r[0], r[1]) for r in late)}
(here / 'late-rows.html').write_text(''.join(
    f'    <tr><td>{v}</td><td>{m}</td><td>{c["lent int"]}</td><td>{c["int"]}</td></tr>\n' for (v, m), c in cells.items()))
(here / 'late.html').write_text(
    '{{m d-late|' f'In {count} builds, <code>late.nim</code> gives <code>{values["lent int"].pop()}</code> when the function that reads the variable has the result type <code>lent int</code>. '
    f'It gives the correct <code>{values["int"].pop()}</code> when the result type is <code>int</code>.' '}}\n')
(here / 'result.html').write_text(
    '{{m d-runs|' f'In {wrong} of {two} forms with two <code>await</code> of the same type in one expression, the expression got the value of the second '
    f'<code>await</code> two times. The {len(builds["stock"])} builds agree, and each of these runs ended with no error.' '}} '
    '{{m d-runs|' 'With one <code>let</code> for each <code>await</code>, the values were correct.}}\n')
(here / 'builds.html').write_text(
    '{{m d-runs|' f'Each of the {len(builds["stock"])} builds has one of two versions of Chronos (4.6.0, and <code>931be224</code>, the head of <code>master</code> '
    f'on December 30, 2026), one of {len(nims)} versions of Nim ({", ".join(nims)}), and one of three memory managers (ORC, ARC and refc).' '}}\n')
(here / 'copy.html').write_text(
    '{{m d-runs|' f'With this copy, all {len(forms)} forms of the first table gave the correct value, in {len(builds["copy"])} more builds.' '}}\n')

mixed = [l.split('\t') for l in (data.parent / 'mixed.table.txt').read_text().splitlines()]
total = len({tuple(r[:3]) for r in mixed})
crash = [r for r in mixed if r[3] == 'string first']
assert all(r[4] == '-11' for r in crash), crash
ints = {mm: {r[5] for r in mixed if r[3] == 'int first' and r[2] == mm} for mm in ('orc', 'arc', 'refc')}
assert ints['orc'] == ints['arc'] == {'2 ab'} and all(r[4] == '0' for r in mixed if r[3] == 'int first')
assert all(int(v.split()[0]) > 2 ** 32 for v in ints['refc'])
(here / 'mixed.html').write_text(
    '{{m d-mixed|' f'When the two futures have different types, the program reads the second value as the type of the first. '
    f'With a string first and an integer second, the program stopped with a memory error (SIGSEGV) in the {total} builds. '
    'With an integer first and the string <code>ab</code> second, it continued with a wrong integer.' '}}\n')
(here / 'mixed-rows.html').write_text(
    f'    <tr><td><code>g(await number(3), await text("ab"))</code></td><td>3 ab</td><td>2 ab</td><td>a number larger than 2<sup>32</sup>, which was different in the runs, and ab</td></tr>\n'
    f'    <tr><td><code>h(await text("ab"), await number(3))</code></td><td>ab 3</td><td>SIGSEGV</td><td>SIGSEGV</td></tr>\n')
