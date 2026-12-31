#!/usr/bin/env python3
"""Run seed.nim with two builds of BearSSL, and with constant random calls.

Use, on Linux and x86-64, in an empty directory with a copy of the files of this note:

  git clone https://github.com/status-im/nim-bearssl
  git -C nim-bearssl checkout 93da07e89dcb2dbe7f965787da9e149f30e54d08
  git -C nim-bearssl submodule update --init
  python3 probe.py nim-bearssl > seed.table.txt

It needs Nim and a C compiler. Each line of the table has the build, the random calls,
the seeder that BearSSL selected, and the number of different results of 20 runs.
"""
import os
import pathlib
import subprocess
import sys

RUNS = 20
here = pathlib.Path.cwd()
library = here / "fixed.so"
subprocess.run(["cc", "-shared", "-fPIC", "-O2", "-o", library, "fixed.c"], check=True)
for build, flags in [("default", []), ("BR_RDRAND=0", ["--passC:-DBR_RDRAND=0"])]:
    program = here / f"seed-{len(flags)}"
    subprocess.run(["nim", "c", "--hints:off", "--warnings:off", f"--path:{sys.argv[1]}",
                    f"--nimcache:cache-{len(flags)}", f"-o:{program}", *flags,
                    "seed.nim"], check=True, stdout=sys.stderr)
    for calls, extra in [("of the system", {}), ("constant", {"LD_PRELOAD": str(library)})]:
        lines = [subprocess.run([program], check=True, capture_output=True, text=True,
                                env={**os.environ, **extra}).stdout.strip().split("\t")
                 for _ in range(RUNS)]
        seeders = {seeder for seeder, _ in lines}
        assert len(seeders) == 1
        print(build, calls, seeders.pop(), len({data for _, data in lines}), sep="\t")
