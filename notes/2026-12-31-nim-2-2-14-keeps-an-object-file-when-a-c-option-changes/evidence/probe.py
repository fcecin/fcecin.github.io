#!/usr/bin/env python3
"""probe.py --nim FILE... --out DIR

Build a program two times with each compiler, and change one thing between the two builds.
Look if the second program has the change. The cases are these.

- option: `--passC:-DLEVEL=1` becomes `--passC:-DLEVEL=2` in the command.
- pragma: `{.passC.}` in a module that the program imports gets a new value.
- sanitizer: the second command has the options of the address sanitizer.

The ways are these.

- same command: the second build has no other change.
- -f: the second build has the option `-f`.
- new cache: the second build has a different directory for `--nimcache`.
- spawnCodegen off: the two builds have `--spawnCodegen:off`.

Each line of results.table.txt has the version of Nim, the case, the way, the result for the
modules of Nim, and the result for the C file of a `{.compile.}` pragma. A result is `new` or
`old`. Then come the object file of the module, which is `kept` or `made` in the second build,
and the comment with the command in its C file, which is `comment` or `no comment`. Each of
the four is `-` for a compiler that does not have the option or a program with no such file.
"""
import argparse, concurrent.futures, pathlib, re, shutil, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
WAYS = {'same command': ([], []), '-f': ([], ['-f']), 'new cache': ([], []),
        'spawnCodegen off': (['--spawnCodegen:off'], ['--spawnCodegen:off'])}
ASAN = ['--passC:-fsanitize=address', '--passL:-fsanitize=address']

p = argparse.ArgumentParser()
p.add_argument('--nim', action='append', required=True)
p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--jobs', type=int, default=6)
a = p.parse_args()

def version_of(nim):
    text = subprocess.run([nim, '--version'], capture_output=True, text=True).stdout
    return re.search(r'Version (\S+)', text)[1]

def build(nim, place, source, cache, options):
    """Give the output of the program, or None if the compiler does not know an option."""
    done = subprocess.run(
        [nim, 'c', '--hints:off', '--warnings:off', f'--nimcache:{place / cache}',
         f'-o:{place / "program"}', *options, place / source], capture_output=True, text=True)
    if 'invalid command line option' in done.stdout + done.stderr:
        return None
    assert done.returncode == 0, done.stdout + done.stderr
    ran = subprocess.run([place / 'program'], capture_output=True, text=True,
                         env={'ASAN_OPTIONS': 'detect_leaks=0'})
    return ran.stdout + ran.stderr

def state_of(place, cache, source):
    """Give the time of the object file of a module, and tell if its C file has the comment."""
    file, = [f for f in (place / cache).iterdir() if f.name in (f'@m{source}.c', f'{source}.c')]
    made = file.with_name(file.name + '.o').stat().st_mtime_ns
    return made, 'comment' if 'Command for C compiler' in file.read_text() else 'no comment'

def run(nim, case, way):
    first, second = WAYS[way]
    caches = ('one', 'two') if way == 'new cache' else ('one', 'one')
    with tempfile.TemporaryDirectory(dir='.') as place:
        place = pathlib.Path(place).resolve()
        for file in ('app.nim', 'flags.nim', 'part.c', 'over.nim'):
            shutil.copy(HERE / file, place)
        if case == 'sanitizer':
            text = build(nim, place, 'over.nim', caches[0], ['-d:useMalloc', *first])
            if text is None:
                return ('-',) * 4
            assert 'AddressSanitizer' not in text
            before, _ = state_of(place, caches[0], 'over.nim')
            text = build(nim, place, 'over.nim', caches[1], ['-d:useMalloc', *second, *ASAN])
            after, comment = state_of(place, caches[1], 'over.nim')
            return ('new' if 'heap-buffer-overflow' in text else 'old', '-',
                    'kept' if before == after else 'made', comment)
        levels, states = [], []
        for level, cache, options in zip((1, 2), caches, (first, second)):
            if case == 'pragma':
                (place / 'flags.nim').write_text('{.passC: "-DLEVEL=%d".}\n' % level)
            else:
                options = [*options, f'--passC:-DLEVEL={level}']
            text = build(nim, place, 'app.nim', cache, options)
            if text is None:
                return ('-',) * 4
            levels.append(text.split())
            states.append(state_of(place, cache, 'app.nim'))
        assert levels[0] == ['1', '1']
        return (*('new' if n == '2' else 'old' for n in levels[1]),
                'kept' if states[0][0] == states[1][0] else 'made', states[1][1])

nims = {version_of(nim): nim for nim in a.nim}
cases = [(v, case, way) for v in sorted(nims, key=lambda v: [int(n) for n in v.split('.')])
         for case in ('option', 'pragma', 'sanitizer') for way in WAYS]
with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
    results = list(pool.map(lambda c: run(nims[c[0]], *c[1:]), cases))
(a.out / 'results.table.txt').write_text(
    ''.join('\t'.join([*case, *result]) + '\n' for case, result in zip(cases, results)))
