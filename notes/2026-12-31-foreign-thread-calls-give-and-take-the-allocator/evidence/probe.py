#!/usr/bin/env python3
"""probe.py WORKDIR NIM...: build foreign.nim and growth.nim with each Nim, and write the results.

WORKDIR is an empty directory for the programs. Each NIM is the directory of a release of Nim.
The result of a program is `correct`, or the signal that stopped it. The result of `growth` is
the memory in MiB that the process has after 300 threads."""
import concurrent.futures as cf
import os
import pathlib
import signal
import subprocess
import sys

work = pathlib.Path(sys.argv[1]).resolve()
here = pathlib.Path(__file__).resolve().parent
FORMS = ["none", "once", "each", "only-setup", "after-down", "nested", "main", "nim-thread"]
MEMORY = {"orc": ["--mm:orc"], "arc": ["--mm:arc"], "orc, useMalloc": ["--mm:orc", "-d:useMalloc"],
          "refc": ["--mm:refc"]}


def program(nim, name, source, label, options):
    version = pathlib.Path(nim).name.removeprefix("nim-")
    out = work / f"{version}-{name.replace(', ', '-')}-{label}"
    subprocess.run([f"{nim}/bin/nim", "c", "--hints:off", "--warnings:off", "--threads:on", *MEMORY[name],
                    *options, f"--nimcache:{out}.cache", f"-o:{out}", str(here / source)],
                   check=True, capture_output=True)
    return version, subprocess.run([str(out)], capture_output=True, text=True, timeout=60)


def form_of(job):
    nim, name, form = job
    version, done = program(nim, name, "foreign.nim", form, [f"-d:form={form}"])
    if done.returncode < 0:
        return version, name, form, signal.Signals(-done.returncode).name
    return version, name, form, "correct" if done.stdout.split() == [form, "2000"] else "wrong"


def growth_of(job):
    nim, name, down = job
    version, done = program(nim, name, "growth.nim", f"growth{down}", ["-d:down"] * down)
    return version, name, "growth, " + ("teardown" if down else "no teardown"), done.stdout.strip()


with cf.ThreadPoolExecutor(int(os.environ.get("JOBS", "4"))) as pool:
    rows = list(pool.map(form_of, [(n, m, f) for n in sys.argv[2:] for m in MEMORY for f in FORMS]))
    rows += pool.map(growth_of, [(n, m, d) for n in sys.argv[2:] for m in MEMORY for d in (0, 1)])
(here / "results.table.txt").write_text(
    "nim\tmemory\tcase\tresult\n" + "".join("\t".join(row) + "\n" for row in rows))
