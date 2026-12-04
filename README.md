# autonotes

This repository is the site `https://fcecin.github.io/`, which has technical notes. GitHub Pages serves the `main` branch as it is, with no build step.

## Layout

| Path | Content |
|---|---|
| `index.html` | The home page. It has a category index, and then one list for each category with one line for each note. |
| `assets/` | The style sheet and the shared script of the pages. |
| `notes/<date>-<name>/index.html` | One note. |
| `notes/<date>-<name>/evidence/` | The data and the files of the note, for download. |
| `src/<date>-<name>/note.html` | The source of one note, with short marks. `tools/mk.py` writes the page from it. |
| `src/keys.json` | Short keys for the repositories and the files that the sources cite. |
| `template/` | The files of a new site, for another owner: a home page, a readme, an example note with its source, and the configuration of the checks. `tools/copies.json` names the files of it that are copies. |
| `tools/autonotes.py` | The checks. `tools/hooks/pre-push` runs them before each push. |
| `tools/mk.py` | It writes the page of a note from its source. |
| `tools/reader/` | The commands of the reader with no context. |
| `demo/` | Older pages. The checks do not read them, and the home page does not link them. |

## The method

The notes of the category `meta` in the home page are about this site. Read them before you write a note. One of them gives the full method as a text that an agent can follow, also for another owner and another codebase.

## What a note is

The notes are the memory of the work on a codebase, for the next worker, which is a later session of an agent or a person. That worker reads the notes of a module before work on it, and then starts from what the earlier work found.

- A note gives one thing that is true of the code as it is now, that the next worker does not see in the code, and that the worker can get wrong or can break. The corrected belief is the result, and the evidence comes after it.
- Before you write a note, write the question about the current code that the note answers, and what the next worker does differently with the answer. If you cannot write the two, there is no note.
- A fault that the work repaired is not a note. The commit of the repair has it. The note is the property of the code that the fault showed, in the present tense, with the runs before and after the repair as its evidence.
- The marks, the checks and the reader are there so that this memory is not wrong. They are not the purpose.

## How a note gets to the next worker

- Each note has a property in an element with the class `property`, before the result. It is one or two sentences in the present tense, with a mark, of at most 240 characters. It says what is true of the code now.
- `files.txt` has one line for each file that a note cites, with the property of that note. `tools/autonotes.py index` writes it.
- Before work on a file, run `tools/autonotes.py for <words of the path>`. With no clone, get `files.txt` from the address of the site and find the file in it. Read each note whose property the work can break.
- After the work, run `tools/autonotes.py used <note> <commit of the code> still-true <the work>` for each note that you read. With `wrong` in the place of `still-true`, also add a dated correction to the note. The uses of a note are in its file `uses.txt`.
- `tools/property-pending.txt` names the notes that have no property yet. The checks do not stop a push for them.

A note records one thing that the work on a codebase showed. Its best subject is a belief that changed, with the evidence that changed it. A text that only describes a change is not a note.

- A note has one claim, in the paragraph with the class `result`.
- A number in a note comes from the data of the note, by a script. Do not write a number from memory.
- A category is the name of a module of the codebase, as the codebase writes it. A note that is about two modules has a line in each list. A note about this site has the category `meta`.
- The address of a published note does not change.
- A correction of a published note is a dated line in the note. The old statement stays readable.

## The basis of each statement

Each statement of fact has one of four marks. The reader sees the mark after the statement.

| Mark in the source | The reader sees | Meaning |
|---|---|---|
| `<span data-b="read" data-c="c-a c-b">` | the numbers of the sources | The statement was read at these entries of the list of cited sources. |
| `<span data-b="measured" data-d="d-x">` | `run` | A run of the real code gave the statement. `d-x` is the `id` of its data in the page. |
| `<span data-b="model">` | `model` | A model gave the statement, and no run checked it. |
| `<span data-b="inferred">` | `inferred` | A conclusion that no run and no line shows. |
| `data-b="none"` | no mark | Not a statement of fact, for example an instruction or a label. |

A `span` with a basis has no `span` in it. A table of measured data has `data-b="measured"` and an `id`, and its rows are in the page source.

## Cited sources

The list `<ol class="cited">` at the end of a note has each source.

- A code line is `<li id="c-name" data-cite="owner/repo@<40 hex of the commit>:path#L12-14"></li>`. The command `fill` writes the link and the quoted lines into the item. The quoted lines let the note stand if the link stops.
- A line of an old commit that the note cites as history also has `data-history="1"`.
- A pull request, an issue or a commit is `<li id="c-name" data-ref="URL"><a href="URL">label</a>: <q>quoted words</q></li>`. The check finds the quoted words in the text of the source.
- A link to a code line is only in this list.
- Quote the lines that show the statement, and not only the line that names the thing. A reader with only the page must see the support in the quote.

## Devices

A device is an element with the class `device`.

- `data-basis="measured"` and `data-check="check.mjs"`. The script `check.mjs` of the note runs with `node`. It reads the data in `evidence/` and ends with a status that is not 0 when the model of the device does not give the data.
- `data-basis="model"`. The device has a visible text with the class `model-note`, which says that its numbers are results of a model.

Put the model of a device in a file of its own with no page code, so that the page and `check.mjs` use the same code.

## Commands

```
git config core.hooksPath tools/hooks     # one time in each clone
tools/mk.py src/<note>/note.html
tools/autonotes.py fill notes/<note>/index.html
tools/autonotes.py check
tools/autonotes.py stale
tools/autonotes.py for <words of a path>
tools/autonotes.py used <note> <commit> still-true <the work>
tools/autonotes.py index
tools/reader/review.sh notes/<note> review.txt
tools/reader/question.sh notes/<note> question.txt answer
```

- `mk.py` writes `notes/<note>/index.html` from the source, and then it runs `fill`. Its first lines give the short marks of a source.

- `fill` quotes the cited lines and writes the marks.
- `check` is the gate. A problem blocks the push. It checks the basis of each statement, each quoted line against its source, each device against its data, each link, the result and the data in the page source (so that they are readable with no script), the HTML with the Nu Html Checker, and it scans each page and each file for a leak.
- `stale` finds each cited line in the current default branch of its repository. It reports the lines that changed. `tools/repos.json` names the repository to compare with, for a repository that is a copy of another.
- The leak scan uses `tools/leak-patterns.txt`, `tools/leak-allow.txt` and a list of the author names of the cited repositories. The list of names stays in `.git`, and it is not a file of this repository.
- `review.sh` gives the page of a note to a new session that has only the page, and `question.sh` asks one question with and without the page. The two need `READER_CMD`, the command of a session of a language model with no tools, no memory and no settings. The first lines of `tools/reader/ask.sh` give the details.
- `check` needs `vnu.jar` of the Nu Html Checker, at `tools/vnu.jar` or at the path in `VNU_JAR`. `AUTONOTES_LOCAL="owner/repo=dir;owner/repo=dir"` reads repositories from local clones.

## Add a note

1. Find the statement that the note makes, and the evidence for it. Get the evidence from the code, from a run, or from a public thread, and not from a summary.
2. Write `src/<date>-<name>/note.html`, and run `tools/mk.py` on it. Use the date in the form `2026-12-03`. Give each statement its basis, and add each source to the list of cited sources. A table row or a number that comes from data is a file that a script wrote, and the source includes it.
3. If the note has a test, follow its instructions in a new clone of the pinned commit. Compare the result with the data of the note, and write the result of that run in the note.
4. Put the data and the files in `evidence/`, and link them in the note. A file of `evidence/` has no local path. When the note cites a line of such a file, commit the file first, and cite it at that commit of this repository.
5. Write in the note the commit of the default branch that `stale` compared with, in an element with `data-verified-commit` and `data-verified-date`.
6. Add one line for the note at the top of the list of its category in the home page. If the home page does not have the module, add the category and its entry in the category index.
7. Run `check`. Look at the pages in a browser, in the light mode and in the dark mode.
8. Give the page to a reader that has only the page, with `tools/reader/review.sh`. When the reader says that a quoted line does not show a statement, examine the statement first, in the code or with a run. Then correct the statement or the citation. Give the owner of the site each finding that you do not adopt, in the words of the reader.
9. Commit and push to `main`. The site has the change after about one minute.

## Keep a note current

Run `stale` when the code of a note changes, or when work touches the subject of a note. If each statement is still correct, change the commit and the date of the last comparison. If a statement is no longer correct, add a dated correction to the note.

## Rules

- A note is about the software and its problems. It does not name a person or a team, and it has no personal data.
- A note has no local disk path, no email address and no secret. This rule includes the files for download.
- Refer to a change by a link to its public pull request or commit, and not by its author.
- A page uses no file from another site. The style sheet and the scripts are in this repository.
- Write only what the reader needs, in short sentences with plain words.
