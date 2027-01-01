"""Run each form of forms.nim, and plain.nim, with each Nim, and write the results.

python3 probe.py WORK UNITTEST2=DIR... -- NIM_DIR...
WORK is a directory for the programs. The results go to this directory."""
import concurrent.futures, os, pathlib, re, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
work = pathlib.Path(sys.argv[1]).resolve()
split = sys.argv.index("--")
libraries = [a.split("=", 1) for a in sys.argv[2:split]]
nims = [pathlib.Path(n).resolve() for n in sys.argv[split + 1:]]
forms = re.findall(r'form == "(.*)"', (here / "forms.nim").read_text())
ASAN = ["-d:useMalloc", "--passC:-fsanitize=address", "--passL:-fsanitize=address"]
modes = {"compatibility": [], "collect": ["-d:unittest2Compat=false"],
         "collect, unittest2ProcSuite": ["-d:unittest2Compat=false", "-d:unittest2ProcSuite=true"],
         "collect, quit at the end": ["-d:unittest2Compat=false", "-d:withQuit"]}


def outcome(nim, source, options, manager, name):
    place = work / re.sub(r"\W+", "-", name)
    sanitizer = ASAN if manager != "refc" else []  # refc has no memory that it frees at once.
    done = subprocess.run(
        [nim / "bin" / "nim", "c", "--hints:off", "--warnings:off", f"--mm:{manager}",
         f"--nimcache:{place}.cache", f"-o:{place}", *sanitizer, *options, here / source],
        capture_output=True, text=True)
    if done.returncode:
        return "does not compile: " + (done.stdout + done.stderr).strip().splitlines()[-1]
    done = subprocess.run([place], capture_output=True, text=True, errors="replace", timeout=60,
                          env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
    text = done.stdout + done.stderr
    if found := re.search(r"AddressSanitizer: (\S+)", text):
        return found[1]
    good = " 1 OK" in text or text.strip() == "true"
    return "correct" if good and done.returncode == 0 else f"wrong, status {done.returncode}"


def version(nim):
    text = subprocess.run([nim / "bin" / "nim", "--version"], capture_output=True, text=True)
    return re.search(r"Version (\S+)", text.stdout)[1]


jobs = {}
with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
    for nim in nims:
        for manager in ("orc", "arc", "refc"):
            for quits in (False, True):
                key = (version(nim), manager, "-", "plain", "with quit" if quits else "no quit")
                jobs[key] = pool.submit(outcome, nim, "plain.nim",
                                        ["-d:withQuit"] if quits else [], manager, " ".join(key))
            for library, path in libraries:
                for mode, options in modes.items():
                    for form in forms:
                        key = (version(nim), manager, library, mode, form)
                        jobs[key] = pool.submit(
                            outcome, nim, "forms.nim",
                            [f"--path:{path}", f"-d:form:{form}", *options], manager,
                            " ".join(key))
with open(here / "results.table.txt", "w") as out:
    out.write("\t".join(["nim", "manager", "unittest2", "mode", "form", "result"]) + "\n")
    for key, job in jobs.items():
        out.write("\t".join([*key, job.result()]) + "\n")
