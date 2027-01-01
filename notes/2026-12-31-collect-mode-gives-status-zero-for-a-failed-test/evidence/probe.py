"""Run each form of status.nim with each Nim, and write the exit status and the number of failures.

python3 probe.py WORK UNITTEST2 NIM_DIR...
WORK is a directory for the programs. The results go to this directory."""
import concurrent.futures, os, pathlib, re, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
work, library, *nims = (pathlib.Path(a).resolve() for a in sys.argv[1:])
forms = re.findall(r'form == "(.*)"', (here / "status.nim").read_text())
modes = {"compatibility": [], "collect": ["-d:unittest2Compat=false"],
         "collect, with the remedy": ["-d:unittest2Compat=false", "-d:remedy"]}


def version(nim):
    text = subprocess.run([nim / "bin" / "nim", "--version"], capture_output=True, text=True)
    return re.search(r"Version (\S+)", text.stdout)[1]


def outcome(nim, key):
    _, manager, mode, form = key
    place = work / re.sub(r"\W+", "-", " ".join(key))
    done = subprocess.run(
        [nim / "bin" / "nim", "c", "--hints:off", "--warnings:off", f"--mm:{manager}",
         f"--nimcache:{place}.cache", f"-o:{place}", f"--path:{library}", f"-d:form:{form}",
         *modes[mode], here / "status.nim"], capture_output=True, text=True)
    if done.returncode:
        return "does not compile", done.stdout.strip().splitlines()[-1]
    done = subprocess.run([place], capture_output=True, text=True, timeout=60)
    found = re.search(r"(\d+) OK, (\d+) FAILED", done.stdout)
    return str(done.returncode), found[2] if found else "no summary"


jobs = {}
with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
    for nim in nims:
        name = version(nim)
        for manager in ("orc", "arc", "refc"):
            for mode in modes:
                for form in forms:
                    key = (name, manager, mode, form)
                    jobs[key] = pool.submit(outcome, nim, key)
with open(here / "results.table.txt", "w") as out:
    out.write("\t".join(["nim", "manager", "mode", "form", "status", "failures"]) + "\n")
    for key, job in jobs.items():
        out.write("\t".join([*key, *job.result()]) + "\n")
