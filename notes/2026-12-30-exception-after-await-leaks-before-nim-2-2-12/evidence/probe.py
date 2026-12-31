#!/usr/bin/env python3
"""Build and run leak.nim and plain.nim with each version of Chronos and of Nim. It needs Linux.

  probe.py --nim 2.2.6=<nim> --chronos 4.6.0=<clone> --path <dir of results> --out <dir>

Give --nim, --chronos and --path one time for each item. The option --path names the
directories of the packages that Chronos imports. Each line of the output has the version
of Chronos, the version of Nim, the memory manager, and one line of the program. The
file plain.table.txt has no version of Chronos, because plain.nim does not use it.
"""
import argparse, concurrent.futures, pathlib, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROGRAMS = ['leak', 'plain']
p = argparse.ArgumentParser()
for name in ('--nim', '--chronos', '--path'):
    p.add_argument(name, action='append', required=True)
p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args()
pairs = lambda items: [i.split('=', 1) for i in items]

def run(job):
    program, chronos, tree, version, nim, mm = job
    label = (chronos, version, mm) if tree else (version, mm)
    out = pathlib.Path(work) / '-'.join((program, *label))
    paths = [*a.path, pathlib.Path(tree).resolve()] if tree else []
    subprocess.run(
        [nim, 'c', '--skipParentCfg', '--skipUserCfg', '--skipProjCfg', '--hints:off',
         '--warnings:off', '--noNimblePath', '--clearNimblePath', f'--mm:{mm}',
         *(f'--path:{d}' for d in paths), f'--nimcache:{out}.cache', f'-o:{out}',
         HERE / f'{program}.nim'], check=True, capture_output=True)
    text = subprocess.run([out], check=True, capture_output=True, text=True, timeout=300).stdout
    return ''.join('\t'.join((*label, line)) + '\n' for line in text.splitlines())

with tempfile.TemporaryDirectory(dir='.') as work, \
        concurrent.futures.ThreadPoolExecutor(6) as pool:
    work = pathlib.Path(work).resolve()
    for program in PROGRAMS:
        trees = [('', '')] if program == 'plain' else pairs(a.chronos)
        jobs = [(program, chronos, tree, version, nim, mm) for chronos, tree in trees
                for version, nim in pairs(a.nim) for mm in ('orc', 'arc', 'refc')]
        (a.out / f'{program}.table.txt').write_text(''.join(pool.map(run, jobs)))
