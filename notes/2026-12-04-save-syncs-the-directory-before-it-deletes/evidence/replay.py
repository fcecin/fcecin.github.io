#!/usr/bin/env python3
"""replay.py PROBE LOADER COMMIT: crash states of a flush(true) + save(), after the method of Pillai et al.
(OSDI 2014, "All File Systems Are Not Created Equal").

It traces BINARY (probe.cpp) with strace -y. Before "--- save" it is setup, durable (the
probe flushed with sync). After it, each create, rename and unlink of a name in the store
directory is a metadata operation that a power loss may or may not have kept, unless an
fsync of the directory (an fsync on a descriptor of the directory) came after it: then it and
all operations before it are kept. A file whose data was fsync'd keeps its data when its
name is kept. For each crash state that this model allows, it builds the directory and runs
loader (the real load()), and prints the states where the entry k=v is lost.
"""
import itertools, os, re, shutil, subprocess, sys

HERE = os.getcwd()
binary, loader = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
commit = sys.argv[3] if len(sys.argv) > 3 else "-"
work = os.path.join(HERE, "w"); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
d = os.path.join(work, "d")
tr = subprocess.run(["strace", "-f", "-y", "-e", "trace=openat,fsync,fdatasync,rename,renameat,renameat2,unlink,unlinkat",
                     binary, d], capture_output=True, text=True).stderr
after = tr[tr.index("--- save"):]
ops, barrier = [], 0
for line in after.splitlines():
    line = re.sub(r"^\[pid +\d+\] ", "", line)
    m = re.match(r'openat\(AT_FDCWD[^,]*, "([^"]+)", [^)]*O_CREAT', line)
    if m and m.group(1).startswith(d + "/"):
        ops.append(("create", os.path.basename(m.group(1))))
    m = re.match(r'rename\("([^"]+)", "([^"]+)"\)', line)
    if m:
        ops.append(("rename", os.path.basename(m.group(1)), os.path.basename(m.group(2))))
    m = re.match(r'unlink\("([^"]+)"\)', line)
    if m:
        ops.append(("unlink", os.path.basename(m.group(1))))
    m = re.match(r'f(?:data)?sync\(\d+<([^>]+)>\)', line)
    if m and m.group(1) == d:
        barrier = len(ops)  # all operations so far are durable
kind = lambda op: op[0] + " " + (op[2] if op[0] == "rename" else op[1]).split("_")[0]
print("OPS|" + commit + "|" + ", ".join(kind(op) for op in ops))
print("SYNCED|" + commit + "|" + str(barrier) + "|" + str(len(ops)))
final = os.listdir(d)  # the state after the save, for the data of each name
contents = {}
for n in final:
    contents[n] = open(os.path.join(d, n), "rb").read()


def state(kept):
    """The directory after a crash that kept the operations in `kept`."""
    names = {}
    base = os.path.join(work, "base")
    for n in os.listdir(base):
        names[n] = open(os.path.join(base, n), "rb").read()
    tmpdata = {}
    for op in ops:
        if op[0] == "create" and op[1] not in final:
            tmpdata[op[1]] = next((contents[o[2]] for o in ops if o[0] == "rename" and o[1] == op[1]), b"")
    for i, op in enumerate(ops):
        if i not in kept:
            continue
        if op[0] == "create":
            names[op[1]] = contents.get(op[1], tmpdata.get(op[1], b""))
        elif op[0] == "rename":  # a kept rename gives the target name, with the data of the file
            names[op[2]] = names.pop(op[1], tmpdata.get(op[1], b""))
        elif op[0] == "unlink":
            names.pop(op[1], None)
    return names


# the setup state: run the probe again only up to the save, as a copy of the durable directory
shutil.rmtree(d)
pre = subprocess.run([binary, d], capture_output=True, text=True)  # a second run to get files; then rebuild base below
# Rebuild the base: the directory as it was before save(): the trace's first events file with its data.
base = os.path.join(work, "base"); os.makedirs(base)
first_events = next(op[1] for op in ops if op[0] == "unlink")
# the data of the first events file: replay the setup in a fresh directory with no save
subprocess.run([binary, os.path.join(work, "setup"), "--no-save"], capture_output=True)
src = os.path.join(work, "setup", first_events)
shutil.copy(src, os.path.join(base, first_events))

free = [i for i in range(len(ops)) if i >= barrier]
lost = 0
for r in range(len(free) + 1):
    for sub in itertools.combinations(free, r):
        kept = set(range(barrier)) | set(sub)
        names = state(kept)
        sd = os.path.join(work, "s"); shutil.rmtree(sd, ignore_errors=True); os.makedirs(sd)
        for n, data in names.items():
            open(os.path.join(sd, n), "wb").write(data)
        out = subprocess.run([loader, sd], capture_output=True, text=True).stdout.strip()
        if "k=v" not in out:
            lost += 1
            print("LOST|" + commit + "|" + " ".join(sorted(n.split("_")[0] for n in names)) + "|" + out)
total = 2 ** len(free)
print(f"STATES|{commit}|{lost}|{total}")
