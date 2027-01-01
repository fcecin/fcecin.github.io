#!/usr/bin/env python3
"""Write the rows and the numbers of the note from the table in evidence/."""
import pathlib
here = pathlib.Path(__file__).resolve().parent
data = here.parents[1] / 'notes' / here.name / 'evidence' / 'results.table.txt'
runs = [l.split('\t') for l in data.read_text().splitlines()[1:]]
unique = lambda i: list(dict.fromkeys(r[i] for r in runs))
nims, memory = unique(0), unique(1)
cases = [c for c in unique(2) if not c.startswith('growth')]
old, new = nims[:nims.index('2.2.12')], nims[nims.index('2.2.12'):]
def one(versions, managers, case):
    found = {r[3] for r in runs if r[0] in versions and r[1] in managers and r[2] == case}
    assert len(found) == 1, (versions, managers, case, found)
    return found.pop()
WORDS = {
    'none': 'A thread of C code. No call of the two procedures',
    'once': 'A thread of C code. Setup at its start, teardown at its end',
    'each': 'A thread of C code. Setup and teardown around each procedure of Nim',
    'only-setup': 'A thread of C code. Setup before each procedure of Nim, no teardown',
    'after-down': 'A thread of C code. A procedure of Nim after the teardown',
    'nested': 'A thread of C code. A second pair of calls in the first pair',
    'main': 'The main thread. Setup, teardown, and then a procedure of Nim',
    'nim-thread': 'A thread from <code>createThread</code>. Setup, teardown, and then a procedure of Nim',
}
assert list(WORDS) == cases
show = lambda r: {'correct': 'correct', 'SIGSEGV': '<strong>SIGSEGV</strong>'}[r]
arcs = ['orc', 'arc']
assert all(one(nims, ['orc, useMalloc'], c) == 'correct' for c in cases)
bad = [c for c in cases if one(new, arcs, c) != 'correct']
assert bad == ['none', 'after-down', 'nested', 'main', 'nim-thread'] and all(one(old, arcs, c) == 'correct' for c in cases)
(here / 'rows.html').write_text(''.join(
    f'    <tr><td>{w}</td><td>{show(one(old, arcs, c))}</td><td>{show(one(new, arcs, c))}</td><td>{show(one(nims, ["refc"], c))}</td></tr>\n'
    for c, w in WORDS.items()))
size = lambda versions, managers, case: [int(r[3]) for r in runs if r[0] in versions and r[1] in managers and r[2] == 'growth, ' + case]
span = lambda sizes: f'{min(sizes)} MiB' if min(sizes) == max(sizes) else f'{min(sizes)} to {max(sizes)} MiB'
(here / 'growth.html').write_text(''.join(
    f'    <tr><td>{w}</td>' + ''.join(f'<td>{span(size(v, m, c))}</td>' for v, m in ((old, arcs), (new, arcs), (nims, ['refc']))) + '</tr>\n'
    for c, w in (('no teardown', 'No teardown'), ('teardown', 'Teardown at the end of each thread'))))
(here / 'result.html').write_text(
    '{{m d-runs|' f'{len(bad)} of the {len(cases)} cases of the first table end with SIGSEGV from Nim {new[0]}. '
    f'The same {len(bad)} cases give a correct result with the releases from {old[0]} to {old[-1]}.' '}}\n')
(here / 'builds.html').write_text(
    '{{m d-runs|' f'The releases {", ".join(nims[:-1])} and {nims[-1]} of Nim compiled {len(runs)} programs, {len(unique(2))} programs for each of {len(memory)} forms of the memory. The forms are ORC, ARC, ORC with <code>-d:useMalloc</code>, and refc. ORC and ARC gave the same results. With <code>-d:useMalloc</code>, each case is correct in each release.' '}}\n')
