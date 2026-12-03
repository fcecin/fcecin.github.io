#!/bin/sh
# new-site.sh DIR: make a new site in the new directory DIR, from the template and the tools of
# this repository. Then run the checks of the new site four times: as it is, and with each of three
# planted defects. Run it in the root of a clone of this repository. The checks need VNU_JAR, node
# and gh, as the readme says. Each line that it prints has the case, the last line of the checks,
# and the first problem that the checks give.
set -eu
dir=$1
mkdir "$dir"
cp -r template/. "$dir/"
mkdir -p "$dir/tools"
cp tools/autonotes.py tools/mk.py "$dir/tools/"
cp -r tools/hooks tools/reader "$dir/tools/"
cd "$dir"
git init -q
git config core.hooksPath tools/hooks
page=notes/2026-12-03-example-note/index.html
cp "$page" "$page.keep"
run() {
  out=$(python3 tools/autonotes.py check 2>&1 || true)
  last=$(printf '%s\n' "$out" | tail -1)
  first=$(printf '%s\n' "$out" | grep '^PROBLEM' | head -1 | cut -c1-150)
  echo "NEWSITE|$1|$last|$first"
  cp "$page.keep" "$page"
}
run "the site as the template and the tools make it"
sed -i 's/Its best subject is a belief that changed/Its best subject is a list of changes/' "$page"
run "a quoted line that is not the line of its source"
sed -i 's|</main>|<p>The readme has 999 lines.</p>\n</main>|' "$page"
run "a sentence with no mark"
path=$(printf '/%s/someone/notes' home)
sed -i "s|</main>|<p data-b=\"none\">The file is in $path.</p>\n</main>|" "$page"
run "a local path"
rm "$page.keep"
