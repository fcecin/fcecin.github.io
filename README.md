# autonotes

This repository is the site `https://fcecin.github.io/`, which has technical notes. GitHub Pages serves the `main` branch as it is, with no build step.

## Layout

| Path | Content |
|---|---|
| `index.html` | The home page. It has a category index, and then one list for each category with one line for each note. |
| `assets/autonotes.css` | The style sheet of the home page and of each note. |
| `notes/<date>-<name>/index.html` | One note. |
| `notes/<date>-<name>/evidence/` | The data and the files of the note, for download. |
| `demo/` | Older pages. They do not use the style sheet, and the home page does not link them. |

## What a note is

A note is a technical note about the software and its problems. A note has no fixed form. These parts are available, and a note uses them when they help the reader.

- A device that the reader can operate. Examples are a model with controls, a chart with a tooltip, and a drawing of a state machine.
- Data in the page, as JSON in a `<script type="application/json">` element, with a table and a query.
- Files for download, in `evidence/`.
- Links to the sources, with a commit and a line.

## Add a note

1. Copy the directory of the newest note to `notes/<date>-<name>/`. Use the date in the form `2026-12-03`.
2. Write `index.html`. Keep the link to `../../assets/autonotes.css`, and use its classes and its colors.
3. If the note has data or files, put them in `evidence/` and link them in the note.
4. Add one line for the note at the top of the list of its category in the home page. If no category fits, add a category with a short name, and add it to the category index at the top.
5. Open the two pages in a browser, in the light mode and in the dark mode. Look for an error in the console.
6. Commit and push to `main`. The site has the change after about one minute.

## Rules

- A note is about the software and its problems. It does not name a person or a team, and it has no personal data.
- A note has no local disk path, no email address and no secret. This rule includes the files for download.
- Refer to a change by a link to its public PR or commit, and not by its author.
- A note gives the commit of each code line that it quotes.
- A page uses no file from another site. The style sheet and the scripts are in this repository.
- Write only what the reader needs, in short sentences with plain words.
