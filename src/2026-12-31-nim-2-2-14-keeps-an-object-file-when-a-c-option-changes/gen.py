#!/usr/bin/env python3
"""Write the rows and the numbers of the note from results.table.txt in evidence/."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence'
rows = [l.split('\t') for l in (data / 'results.table.txt').read_text().splitlines()]
names = lambda items: ', '.join(items[:-1]) + ' and ' + items[-1]
versions = list(dict.fromkeys(r[0] for r in rows))
bad = [v for v in versions if any(r[0] == v and 'old' in r[3:5] for r in rows)]
good = [v for v in versions if v not in bad]
before = [v for v in good if versions.index(v) < versions.index(bad[0])]
after = [v for v in good if v not in before]
assert before and after and bad == ['2.2.14', '2.2.16'] and after[0] == '2.4.0'
cell = {(v, case, way): result for v, case, way, *result in rows}
groups = [('before', before), ('bad', bad), ('after', after)]
def of(group, case, way):
    """The result of a group, which must be the same for each version of it."""
    seen = {tuple(cell[v, case, way]) for v in group}
    assert len(seen) == 1, (group, case, way, seen)
    return seen.pop()
ways = list(dict.fromkeys(r[2] for r in rows))
# Only the same command gives an old file, and only for a module of Nim.
assert {(r[2], *r[3:]) for r in rows if 'old' in r[3:5]} == \
    {('same command', 'old', 'new', 'kept', 'no comment'), ('same command', 'old', '-', 'kept', 'no comment')}
assert all(r[5] in ('made', '-') for r in rows if 'old' not in r[3:5])
label = {'option': 'A new value in <code>--passC</code>',
         'pragma': 'A new value in <code>{.passC.}</code> of an imported module',
         'sanitizer': 'The options of the address sanitizer after a build with no sanitizer, for a program that reads after the end of an array'}
shown = {('option', 'new'): 'new value', ('option', 'old'): '<strong>old value</strong>',
         ('pragma', 'new'): 'new value', ('pragma', 'old'): '<strong>old value</strong>',
         ('sanitizer', 'new'): 'a report', ('sanitizer', 'old'): '<strong>no report</strong>'}
same = lambda group: [of(group, case, 'same command') for case in label]
facts = {
    'The C file of <code>{.compile.}</code>, after a new value in <code>--passC</code> or <code>{.passC.}</code>':
        lambda g: {'new': 'new value'}[({r[1] for r in same(g)} - {'-'}).pop()],
    'The object file of the Nim module, in the three cases of the rows 1 to 3':
        lambda g: {'kept': '<strong>the old file</strong>', 'made': 'a new file'}[
            (lambda s: s.pop() if len(s) == 1 else None)({r[2] for r in same(g)})],
    'The command of the C compiler is a comment in the C file':
        lambda g: {'comment': 'yes', 'no comment': '<strong>no</strong>'}[
            (lambda s: s.pop() if len(s) == 1 else None)({r[3] for r in same(g)})],
    'The compiler has the option <code>--spawnCodegen</code>':
        lambda g: 'no' if of(g, 'option', 'spawnCodegen off')[0] == '-' else 'yes'}
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{text}</td>' + ''.join(
        f'<td>{shown[case, of(group, case, "same command")[0]]}</td>' for _, group in groups) + '</tr>\n'
    for case, text in label.items()) + ''.join(
    f'    <tr><td>{text}</td>' + ''.join(f'<td>{show(group)}</td>' for _, group in groups) + '</tr>\n'
    for text, show in facts.items()))
way_label = {'same command': 'no other change', '-f': '<code>-f</code> in the second build',
             'new cache': 'a different <code>--nimcache</code> for the second build',
             'spawnCodegen off': '<code>--spawnCodegen:off</code> in the two builds'}
(here / 'ways.html').write_text(''.join(
    f'    <tr><td>{way_label[way]}</td>' + ''.join(
        f'<td>{shown[case, of(bad, case, way)[0]]}</td>' for case in label) + '</tr>\n' for way in ways))
(here / 'heads.html').write_text(
    f'<th>Nim {before[0]} to {before[-1]}</th><th>Nim {names(bad)}</th><th>Nim {after[0]} to {after[-1]}</th>\n')
(here / 'versions.html').write_text(
    '{{m d-runs|' f'The runs have {len(versions)} releases of Nim: {names(versions)}.' '}}\n')
(here / 'result.html').write_text(
    '{{m d-runs|' f'With Nim {names(bad)}, a second <code>nim c</code> with a new value in <code>--passC</code> gives a program with the old value. '
    f'With each of the {len(good)} other releases in the test, it gives the new value.' '}} '
    '{{m d-runs|' f'With these two releases, a second build with the address sanitizer gives no report for a program that reads after the end of an array.' '}} '
    '{{m d-ways|With <code>-f</code> in the second build, the program gives the report.}}\n')
(here / 'property.html').write_text(
    '{{m d-runs|' f'In Nim {names(bad)}, <code>nim c</code> uses the old object file of a module when only an option of the C compiler changed.' '}} '
    '{{n|Use <code>-f</code>, or a <code>--nimcache</code> for each set of C options.}}\n')
