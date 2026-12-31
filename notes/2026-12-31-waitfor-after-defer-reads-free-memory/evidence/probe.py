#!/usr/bin/env python3
"""probe.py --nim NAME=FILE... --chronos NAME=DIR... --path DIR... --out DIR

Build ends.nim with each compiler, each checkout of nim-chronos and the memory managers
ORC and ARC, and run each of its forms. Each build is done three times: with the address
sanitizer, with `-d:useMalloc`, and with the allocator of Nim. `--path` gives the packages
that Chronos needs (results, stew, bearssl, httputils). Each line of results.table.txt has
the version of Chronos, the version of Nim, the memory manager, the kind of the build, the
form, and the result. The result is `correct`, `free memory` (the report of the sanitizer)
or `other` (a different output or status). Each line of plain.table.txt has the same for
plain.nim, which uses no library, with no version of Chronos and no form.
"""
import argparse, concurrent.futures, os, pathlib, re, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
KINDS = {
    'sanitizer': ['-d:useMalloc', '--passC:-fsanitize=address', '--passL:-fsanitize=address'],
    'malloc': ['-d:release', '-d:useMalloc'],
    'allocator of Nim': ['-d:release'],
}
FORMS = re.findall(r'^of "(.*)":', (HERE / 'ends.nim').read_text(), re.M)

p = argparse.ArgumentParser()
for name in ('--nim', '--chronos', '--path'):
    p.add_argument(name, action='append', required=True)
p.add_argument('--out', required=True, type=pathlib.Path)
p.add_argument('--jobs', type=int, default=6)
a = p.parse_args()
pairs = lambda items: [i.split('=', 1) for i in items]

def result(program, *arguments):
    done = subprocess.run([program, *arguments], capture_output=True, timeout=60,
                          env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'})
    if b'heap-use-after-free' in done.stderr:
        return 'free memory'
    is_correct = done.returncode == 0 and done.stdout == b'the correct value\n'
    return 'correct' if is_correct else 'other'

with tempfile.TemporaryDirectory(dir='.') as work:
    work = pathlib.Path(work).resolve()

    def run(job):
        source, label, nim, paths, forms = job
        *_, mm, kind = label
        out = work / re.sub(r'\W', '-', '-'.join((source, *label)))
        done = subprocess.run(
            [nim, 'c', '--skipParentCfg', '--skipUserCfg', '--skipProjCfg', '--hints:off',
             '--warnings:off', '--noNimblePath', '--clearNimblePath', f'--mm:{mm}',
             *KINDS[kind], *(f'--path:{d}' for d in paths), f'--nimcache:{out}.cache',
             f'-o:{out}', HERE / source], capture_output=True, text=True)
        if done.returncode != 0:
            raise SystemExit(f'{label} does not build\n{done.stdout[-2000:]}{done.stderr[-2000:]}')
        if forms:
            return ''.join('\t'.join((*label, f, result(out, f))) + '\n' for f in forms)
        return '\t'.join((*label, result(out))) + '\n'

    grid = [(version, nim, mm, kind) for version, nim in pairs(a.nim)
            for mm in ('orc', 'arc') for kind in KINDS]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for name, jobs in {
            'plain': [('plain.nim', (v, mm, kind), nim, [], []) for v, nim, mm, kind in grid],
            'results': [('ends.nim', (chronos, v, mm, kind), nim, [*a.path, tree], FORMS)
                        for chronos, tree in pairs(a.chronos) for v, nim, mm, kind in grid],
        }.items():
            (a.out / f'{name}.table.txt').write_text(''.join(pool.map(run, jobs)))
