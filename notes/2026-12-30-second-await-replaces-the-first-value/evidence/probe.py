#!/usr/bin/env python3
"""probe.py --nim NAME=FILE... --chronos NAME=DIR... --path DIR... --out DIR

Build twoawait.nim with each compiler, each checkout of nim-chronos and each memory
manager, and run it. Then do the same with a copy of each checkout in which `await`
copies the value. `--path` gives the packages that Chronos needs (results, stew,
bearssl, httputils). Each line of results.table.txt has the version of Chronos, `stock`
or `copy`, the version of Nim, the memory manager, the form, the value and the correct
value. Each line of mixed.table.txt is for a run of mixed.nim with stock Chronos. It has
the version of Chronos, the version of Nim, the memory manager, the order of the types,
the exit status and the first line of the output. Then build and run late.nim, which
uses no library. Each line of late.table.txt has the version of Nim, the memory manager,
a result type, the value and a kind of node.
"""
import argparse, concurrent.futures, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
p = argparse.ArgumentParser()
for name in ('--nim', '--chronos', '--path'):
    p.add_argument(name, action='append', required=True)
p.add_argument('--out', required=True, type=pathlib.Path)
a = p.parse_args()
pairs = lambda items: [i.split('=', 1) for i in items]

with tempfile.TemporaryDirectory(dir='.') as work:
    work = pathlib.Path(work).resolve()
    trees = []
    for name, source in pairs(a.chronos):
        trees.append((name, 'stock', pathlib.Path(source).resolve()))
        copy = work / f'copy-{name}'
        shutil.copytree(source, copy, ignore=shutil.ignore_patterns('.git'))
        macro = copy / 'chronos/internal/asyncmacro.nim'
        text, count = re.subn(
            r'^      (cast\[type\((?:f|fut)\)\]\(chronosInternalRetFuture\.internalChild\)\.value\(\))$',
            r'      let copied = \1\n      copied', macro.read_text(), flags=re.M)
        assert count == 2, count
        macro.write_text(text)
        trees.append((name, 'copy', copy))

    def build(source, label, nim, mm, paths):
        out = work / '-'.join(label)
        subprocess.run(
            [nim, 'c', '--skipParentCfg', '--skipUserCfg', '--skipProjCfg', '--hints:off',
             '--warnings:off', '--noNimblePath', '--clearNimblePath', f'--mm:{mm}',
             *(f'--path:{d}' for d in paths), f'--nimcache:{out}.cache',
             f'-o:{out}', HERE / source], check=True, capture_output=True)
        return out

    def run(source, label, nim, mm, paths):
        out = build(source, label, nim, mm, paths)
        text = subprocess.run([out], check=True, capture_output=True, text=True, timeout=30).stdout
        return ''.join('\t'.join((*label, line)) + '\n' for line in text.splitlines())

    def mixed(source, label, nim, mm, paths):
        out = build(source, ('mixed', *label), nim, mm, paths)
        lines = ''
        for order in ('int first', 'string first'):
            done = subprocess.run([out, order], capture_output=True, text=True, timeout=30)
            first = (done.stdout.splitlines() or [''])[0]
            lines += '\t'.join((*label, order, str(done.returncode), first)) + '\n'
        return lines

    managers = ('orc', 'arc', 'refc')
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for name, (call, jobs) in {
            'results': (run, [('twoawait.nim', (chronos, kind, version, mm), nim, mm, [*a.path, tree])
                        for chronos, kind, tree in trees for version, nim in pairs(a.nim)
                        for mm in managers]),
            'mixed': (mixed, [('mixed.nim', (chronos, version, mm), nim, mm, [*a.path, tree])
                              for chronos, kind, tree in trees if kind == 'stock'
                              for version, nim in pairs(a.nim) for mm in managers]),
            'late': (run, [('late.nim', (version, mm), nim, mm, [])
                     for version, nim in pairs(a.nim) for mm in managers]),
        }.items():
            lines = pool.map(lambda job: call(*job), jobs)
            (a.out / f'{name}.table.txt').write_text(''.join(lines))
