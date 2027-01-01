#!/usr/bin/env python3
"""Write the rows and the numbers of the note from the table in evidence/."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'results.table.txt'
runs = [l.split('\t') for l in data.read_text().splitlines()[1:]]
unique = lambda i, some=runs: list(dict.fromkeys(r[i] for r in some))
names = lambda items: ', '.join(items[:-1]) + ' and ' + items[-1]
FREE = 'heap-use-after-free'
nims, modes = unique(0), [m for m in unique(3) if m != 'plain']
forms = unique(4, [r for r in runs if r[3] != 'plain'])
def result(**want):
    """The one result of these runs."""
    at = {'nim': 0, 'manager': 1, 'mode': 3, 'form': 4}
    found = {r[5] for r in runs if all(r[at[k]] in v for k, v in want.items())}
    assert len(found) == 1, (want, found)
    return found.pop()
new = ['orc', 'arc']
for form in forms:
    assert result(mode=['compatibility'], form=[form], manager=new) == 'correct'
    assert result(mode=modes, form=[form], manager=['refc']) == 'correct'
show = lambda text: {'correct': 'correct', FREE: '<strong>freed memory</strong>'}[text]
collect, procs, quits = modes[1:]
per = {(m, f): result(mode=[m], form=[f], manager=new) for m in (collect, procs) for f in forms}
# With `quit` at the end, only the variable of a suite depends on the version of Nim.
suite = 'a variable of the suite'
assert all(result(mode=[quits], form=[f], manager=new) == 'correct' for f in forms if f != suite)
by_nim = {n: result(nim=[n], mode=[quits], form=[suite], manager=new) for n in nims}
assert [n for n in nims if by_nim[n] == 'correct'] == nims[-1:]
at_end = lambda f: 'correct' if f != suite else f'{show(FREE)}, and correct with Nim {nims[-1]}'
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{f[0].upper() + f[1:]}</td><td>{show(per[collect, f])}</td><td>{show(per[procs, f])}</td><td>{at_end(f)}</td></tr>\n'
    for f in forms))
plain = {
    (q, name): result(mode=['plain'], form=[q], manager=some)
    for q in ('no quit', 'with quit') for name, some in (('ORC and ARC', new), ('refc', ['refc']))}
(here / 'plain-rows.html').write_text(''.join(
    f'    <tr><td>{label}</td><td>{show(plain[q, "ORC and ARC"])}</td><td>{show(plain[q, "refc"])}</td></tr>\n'
    for q, label in (('no quit', 'The module ends'), ('with quit', 'The module ends with <code>quit(0)</code>'))))
bad = [f for f in forms if per[collect, f] == FREE]
assert per[procs, suite] == 'correct' and sum(per[procs, f] == FREE for f in forms) == len(bad) - 1
(here / 'result.html').write_text(
    '{{m d-runs|' f'With ORC and ARC and the option <code>-d:unittest2Compat=false</code>, the address sanitizer reports a read of freed memory for {len(bad)} of the {len(forms)} kinds of a variable. '
    f'This is so with each of the {len(nims)} versions of Nim. In the default mode, each kind gives the correct value.' '}}\n')
plains = [r for r in runs if r[3] == 'plain']
assert len(runs) - len(plains) == len(nims) * 3 * len(modes) * len(forms) and len(plains) == len(nims) * 3 * 2
(here / 'builds.html').write_text(
    '{{m d-runs|' f'The runs have the versions {names(nims)} of Nim and the memory managers ORC, ARC and refc. There are {len(runs) - len(plains)} programs with a test, for {len(modes)} modes and {len(forms)} kinds of a variable, and {len(plains)} programs with no test library. '
    'The first table has the collect mode with ORC and ARC. In the default mode, each program gave the correct value.' '}}\n')
(here / 'refc.html').write_text(
    '{{m d-runs|' 'With refc, each program gives the correct value in each mode.' '}} {{i|refc has no destructor for these values, so it does not free them at the end of the module.}}\n')
