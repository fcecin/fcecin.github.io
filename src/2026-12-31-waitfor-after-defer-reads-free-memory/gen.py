#!/usr/bin/env python3
"""Write the rows and the numbers of the note from the two tables in evidence/."""
import html, pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence'
read = lambda name: [l.split('\t') for l in (data / f'{name}.table.txt').read_text().splitlines()]
runs, plain = read('results'), read('plain')
order = lambda v: [int(x) for x in v.split('.')]
nims = sorted({r[1] for r in runs}, key=order)
last = nims[-1]
old = nims[:-1]
versions = sorted({r[0] for r in runs})
wrong = sorted({r[4] for r in runs if r[5] == 'free memory'})
forms = list(dict.fromkeys(r[4] for r in runs))
names = lambda items: ', '.join(items[:-1]) + ' and ' + items[-1]
rows = []
for form in forms:
    seen = {is_old: {r[5] for r in runs if r[4] == form and r[3] == 'sanitizer' and (r[1] != last) == is_old}
            for is_old in (True, False)}
    # Each build with the sanitizer gives the same result, and the last version is correct.
    assert len(seen[True]) == 1 and seen[False] == {'correct'}, (form, seen)
    is_wrong = seen[True] == {'free memory'}
    assert is_wrong == (form in wrong)
    text = lambda bad: '<strong>freed memory</strong>' if bad else 'correct'
    rows.append(f'    <tr><td><code>{html.escape(form)}</code></td><td>{text(is_wrong)}</td><td>{text(False)}</td></tr>')
(here / 'rows.html').write_text('\n'.join(rows) + '\n')
builds = {tuple(r[:4]) for r in runs}
kinds = lambda kind, some: len({b for b in builds if b[3] == kind and (b[1] in some)})
silent = [r for r in runs if r[3] != 'sanitizer']
assert all(r[5] == 'correct' for r in silent)
(here / 'result.html').write_text(
    '{{m d-runs|' f'With Nim {names(old)}, the address sanitizer reports a read of freed memory for {len(wrong)} of the {len(forms)} forms of the table, '
    f'in each of {kinds("sanitizer", old)} builds. With Nim {last} it reports none.' '}} '
    '{{m d-runs|' f'Without the sanitizer, the {len(silent)} runs of all the forms gave the correct value.' '}}\n')
(here / 'builds.html').write_text(
    '{{m d-runs|' f'The runs have {len(builds)} builds: {len(versions)} versions of Chronos ({names(versions)}), {len(nims)} versions of Nim ({names(nims)}), '
    'the memory managers ORC and ARC, and three kinds of a build. The kinds are the address sanitizer, the option <code>-d:useMalloc</code>, and the allocator of Nim.' '}}\n')
kind = lambda k, mm, some: {r[3] for r in plain if r[2] == k and r[1] == mm and r[0] in some}
assert all(kind('sanitizer', mm, old) == {'free memory'} for mm in ('orc', 'arc'))
assert kind('malloc', 'arc', old) == {'other'} and kind('malloc', 'orc', old) == {'correct'}
assert all(kind('allocator of Nim', mm, old) == {'correct'} for mm in ('orc', 'arc'))
assert {r[3] for r in plain if r[0] == last} == {'correct'}
(here / 'plain.html').write_text(
    '{{m d-plain|' f'The sanitizer reports the same read for this program with each of the {len(old)} earlier versions of Nim, and not with {last}.' '}} '
    '{{m d-plain|' 'With ARC and <code>-d:useMalloc</code>, and with no sanitizer, those versions print a wrong text.}}\n')
label = {'sanitizer': 'address sanitizer', 'malloc': '<code>-d:useMalloc</code>', 'allocator of Nim': 'allocator of Nim'}
shown = {'free memory': '<strong>freed memory</strong>', 'other': '<strong>a wrong text</strong>', 'correct': 'correct'}
(here / 'plain-rows.html').write_text(''.join(
    f'    <tr><td>{label[k]}</td><td>{mm.upper()}</td><td>{shown[kind(k, mm, old).pop()]}</td><td>{shown[kind(k, mm, [last]).pop()]}</td></tr>\n'
    for k in label for mm in ('orc', 'arc')))
