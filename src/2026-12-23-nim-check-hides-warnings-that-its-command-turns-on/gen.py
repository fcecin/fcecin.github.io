#!/usr/bin/env python3
"""gen.py: writes the table rows and the measured sentences of the note from the lines of probe.py.

It reads notes/<note>/evidence/results.table.txt, the output of evidence/probe.py for three compilers.
"""
import pathlib, re

here = pathlib.Path(__file__).resolve().parent
root = here.parent.parent
lines = (root / "notes" / here.name / "evidence" / "results.table.txt").read_text().splitlines()

ALL = ["UnusedImport", "Deprecated", "CStringConv", "ResultUsed", "User"]
RELEASED, DEVEL = ["2.2.14", "2.4.4"], "devel"
LEVELS = ["none", "0", "1"]
PLACE = {
    "none": "no flag turns them on",
    "command-line-before-verbosity": "the command line, before <code>--verbosity</code>",
    "command-line-after-verbosity": "the command line, after <code>--verbosity</code>",
    "command-line-beside-config.nims": "the command line. The project has a <code>config.nims</code> with a different flag",
    "command-line-and-config.nims": "the command line and the <code>config.nims</code> of the project",
    "nim.cfg": "the <code>nim.cfg</code> of the project, which has no <code>config.nims</code>",
    "nim.cfg-beside-config.nims": "the <code>nim.cfg</code> of the project. The project also has a <code>config.nims</code> with a different flag",
    "config.nims": "the <code>config.nims</code> of the project",
}
runs = {}
for line in lines:
    version, command, place, level, shown, hidden = re.fullmatch(
        r"RUN nim=(\S+) command=(\S+) turned-on-in=(\S+) verbosity=(\S+) reported=(\S+) not-reported=(\S+)", line).groups()
    names = lambda text: frozenset() if text == "none" else frozenset(text.split(","))
    assert names(shown) | names(hidden) == set(ALL) and not names(shown) & names(hidden)
    assert (version, command, place, level) not in runs
    runs[version, command, place, level] = names(shown)
assert len(runs) == len(lines) == 3 * 2 * len(PLACE) * len(LEVELS)
assert {key[0] for key in runs} == {*RELEASED, DEVEL} and {key[2] for key in runs} == set(PLACE)
# Levels 0 and 1 give the same result, the two released versions give the same result,
# and all three compilers give the same result with no `--verbosity`.
for (version, command, place, level), shown in runs.items():
    assert level == "none" or shown == runs[version, command, place, "0"]
    assert version == DEVEL or shown == runs[RELEASED[0], command, place, level]
    assert level != "none" or shown == runs[DEVEL, command, place, "none"]
OLD = RELEASED[0]


def cell(shown):
    if shown == set(ALL):
        return f"all {len(ALL)}"
    if len(shown) == 1:
        return f"only <code>{min(shown)}</code>"
    missing, = set(ALL) - shown
    return f"{len(shown)}, all but <code>{missing}</code>"


def row(command, place, name):
    cells = [cell(runs[OLD, command, place, "none"]), cell(runs[OLD, command, place, "0"]), cell(runs[DEVEL, command, place, "0"])]
    return f"    <tr><td><code>nim {command}</code></td><td>{name}</td>" + "".join(f"<td>{text}</td>" for text in cells) + "</tr>"


rows = [row("check", place, name) for place, name in PLACE.items()]
rows.append(row("c", "none", PLACE["none"]))
# `nim c` reports all the warnings for each other place, so it has one row for all of them.
assert all(shown == set(ALL) for (_, command, place, _), shown in runs.items() if command == "c" and place != "none")
rows.append(row("c", "config.nims", "each of the other places"))
(here / "rows.html").write_text("\n".join(rows) + "\n")

flag = "command-line-before-verbosity"
bad, default, alone = runs[OLD, "check", flag, "0"], runs[OLD, "check", "none", "0"], runs[OLD, "check", flag, "none"]
beside = runs[DEVEL, "check", "command-line-beside-config.nims", "0"]
assert bad == beside == {"User"} and alone == runs[OLD, "c", flag, "0"] == set(ALL)
assert runs[DEVEL, "check", flag, "0"] == set(ALL)
total = len(ALL)
(here / "result.html").write_text(
    f"{{{{m d-runs|The runs of this note used a module that has a cause for each of {total} warnings. "
    f"With Nim {RELEASED[0]} and Nim {RELEASED[1]}, <code>nim check --verbosity:0</code> with a flag for each warning reported "
    f"only <code>{min(bad)}</code>. With none of the five flags, it reported {len(default)}. With the flags and no <code>--verbosity</code>, "
    f"it reported all {total}. <code>nim c --verbosity:0</code> with the flags also reported all {total}. The "
    f"<code>devel</code> compiler, with <code>nim check --verbosity:0</code> and the flags, reported only <code>{min(beside)}</code> when the project had a "
    f"<code>config.nims</code>, and all {total} when it had none.}}}}\n")
(here / "answer.html").write_text(
    f"{{{{m d-runs|The code can have a cause. In the runs, such a command did not report {total - len(bad)} warnings "
    f"that the code has a cause for.}}}}\n")
lost = [name for name in ALL if name in default - bad]
text = [f"<code>{name}</code>" for name in lost]
(here / "lost.html").write_text(
    f"{{{{m d-runs|In the runs with the two released versions, the flags removed {len(lost)} warnings from the output of "
    f"<code>nim check --verbosity:0</code>. They are {', '.join(text[:-1])} and {text[-1]}, which are on by default.}}}}\n")
