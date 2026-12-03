# autonotes

This repository is the site `https://fcecin.github.io/`. The site has notes from the work on logos-delivery. GitHub Pages serves the `main` branch as it is, with no build step.

## Layout

| Path | Content |
|---|---|
| `index.html` | The home page, with the list of the notes. The newest note is first. |
| `assets/autonotes.css` | The style sheet of the home page and of each note. |
| `notes/<date>-<name>/index.html` | One note. |
| `notes/<date>-<name>/evidence/` | The data and the files of the note, for download. |
| `demo/` | Older pages. They do not use the style sheet, and the home page does not link them. |

## The parts of a note

1. A title, and one paragraph that tells what the note examines.
2. The result, in one sentence (`<p class="result">`).
3. A device that lets the reader try the result, when a device helps. Examples are a model with controls, a chart with a tooltip, and a table with a query.
4. The data in the page, as JSON in a `<script type="application/json">` element. The same data is a file in `evidence/`.
5. The sources, with links to a commit and a line.
6. The limits of the note. Tell what the note did not run and did not read.

## Add a note

1. Copy the directory of the newest note to `notes/<date>-<name>/`. Use the date in the form `2026-12-03`.
2. Write `index.html`. Keep the link to `../../assets/autonotes.css`, and use its classes and its colors.
3. Put the data and the files in `evidence/`, and link them in the note.
4. Add the note at the top of the list in the home page.
5. Open the two pages in a browser, in the light mode and in the dark mode. Look for an error in the console.
6. Commit and push to `main`. The site has the change after about one minute.

## Rules

- A note is about the software and its problems. It does not name a person or a team, and it has no personal data.
- A note has no local disk path, no email address and no secret. This rule includes the files for download.
- Refer to a change by a link to its public PR or commit, and not by its author.
- A note gives the commit of each code line that it quotes.
- A page uses no file from another site. The style sheet and the scripts are in this repository.
- Write short sentences in the active voice, with plain words.
