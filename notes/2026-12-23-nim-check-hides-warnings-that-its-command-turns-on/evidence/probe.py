#!/usr/bin/env python3
"""probe.py NAME=NIM [NAME=NIM ...]: says which warnings Nim reports, for each command and each set of flags.

NIM is the path of a `nim` program, and NAME is its name in the output.

It compiles one module that has a cause for each warning of the list `WARNINGS`.
A run turns on none of them, or it turns on all of them in one place of the list `PLACES`.
In a place with `beside-config.nims`, the directory has a `config.nims` that sets a different option.
For each run, it prints one line with the warnings that the output has and the ones that it does not have.
"""
import concurrent.futures, pathlib, subprocess, sys, tempfile

WARNINGS = {
    "UnusedImport": "import std/strutils",
    "Deprecated": "proc old() {.deprecated.} = discard\nold()",
    "CStringConv": 'var text = "a"\nlet other: cstring = text\ndiscard other',
    "ResultUsed": "proc one(): int = result = 1\ndiscard one()",
    "User": '{.warning: "text".}',
}
COMMANDS = {"check": ["check"], "c": ["c", "--compileOnly"]}
PLACES = [
    "none",
    "command-line-before-verbosity",
    "command-line-after-verbosity",
    "command-line-beside-config.nims",
    "nim.cfg",
    "nim.cfg-beside-config.nims",
    "config.nims",
    "command-line-and-config.nims",
]
VERBOSITY = [None, 0, 1]


def reported(nim, command, place, verbosity):
    with tempfile.TemporaryDirectory() as work:
        module = pathlib.Path(work, "module.nim")
        module.write_text("\n".join(WARNINGS.values()) + "\n")
        flags = [] if verbosity is None else [f"--verbosity:{verbosity}"]
        warnings = [f"--warning:{name}:on" for name in WARNINGS]
        if place == "command-line-after-verbosity":
            flags = flags + warnings
        elif place.startswith("command-line"):
            flags = warnings + flags
        if place.startswith("nim.cfg"):
            pathlib.Path(work, "nim.cfg").write_text("\n".join(warnings) + "\n")
        script = pathlib.Path(work, "config.nims")
        if place.endswith("beside-config.nims"):
            script.write_text('switch("threads", "on")\n')
        elif place.endswith("config.nims"):
            script.write_text("".join(f'switch("warning", "{name}:on")\n' for name in WARNINGS))
        run = subprocess.run(
            [nim, *COMMANDS[command], *flags, f"--nimcache:{work}/cache", str(module)],
            capture_output=True, text=True, cwd=work)
    assert run.returncode == 0, run.stdout + run.stderr
    return {name for name in WARNINGS if f"[{name}]" in run.stdout + run.stderr}


def main():
    todo = []
    for argument in sys.argv[1:]:
        name, nim = argument.split("=", 1)
        todo += [(nim, name, command, place, verbosity)
                 for command in COMMANDS for place in PLACES for verbosity in VERBOSITY]
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        results = pool.map(lambda case: reported(case[0], *case[2:]), todo)
        for (_, name, command, place, verbosity), names in zip(todo, results):
            shown = ",".join(warning for warning in WARNINGS if warning in names) or "none"
            hidden = ",".join(warning for warning in WARNINGS if warning not in names) or "none"
            print(f"RUN nim={name} command={command} turned-on-in={place}"
                  f" verbosity={'none' if verbosity is None else verbosity}"
                  f" reported={shown} not-reported={hidden}", flush=True)


main()
