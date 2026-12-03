#!/bin/sh
# gen.sh: the table row and the number of the example note, from the line that count.sh printed.
# Run it in the root of the repository. A number of a note comes from its data in this way.
here=src/2026-12-03-example-note
data=notes/2026-12-03-example-note/evidence/count.table.txt
awk -F'|' '{ printf "    <tr><td><code>%s</code></td><td><code>%s</code></td><td><code>%s</code></td><td class=\"n\">%s</td></tr>\n", $2, substr($3, 1, 8), $4, $5 }' "$data" > "$here/rows.html"
awk -F'|' '{ printf "%s", $5 }' "$data" > "$here/lines.txt"
