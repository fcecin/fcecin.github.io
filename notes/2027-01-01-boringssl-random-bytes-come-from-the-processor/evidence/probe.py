#!/usr/bin/env python3
"""Does BoringSSL give the same bytes in each run if the random calls of the system do?

Use, in the directory with the four files, on Linux:
  git clone --recurse-submodules https://github.com/vacp2p/nim-boringssl
  git -C nim-boringssl checkout --recurse-submodules beaa95d71cbda430c0906871eaacbf43e7170406
  nim c --threads:on --path:nim-boringssl -o:bytes bytes.nim
  cc -shared -fPIC -o fixed.so fixed.c -ldl
  python3 probe.py > bytes.table.txt
Each row has the random calls, the variable OPENSSL_ia32cap, and the number of different results.
"""
import os
import subprocess

RUNS = 20
WITHOUT_RDRAND = "~0x4000000000000000"


def count(calls, value):
    env = dict(os.environ)
    env.pop("OPENSSL_ia32cap", None)
    if calls == "constant":
        env["LD_PRELOAD"] = os.path.abspath("fixed.so")
    if value:
        env["OPENSSL_ia32cap"] = value
    return len({subprocess.run(["./bytes"], env=env, check=True, capture_output=True).stdout
                for _ in range(RUNS)})


for calls in ("of the system", "constant"):
    for value in ("", WITHOUT_RDRAND):
        print(calls, value or "not set", RUNS, count(calls, value), sep="\t")
