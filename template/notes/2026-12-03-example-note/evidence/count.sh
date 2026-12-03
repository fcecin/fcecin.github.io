#!/bin/sh
# count.sh: the number of lines of one file of a public repository, at one commit.
repo=fcecin/fcecin.github.io
commit=1451a4aa6f1d37926b0fabbc21bb5d1ea35244df
file=README.md
lines=$(curl -fsS "https://raw.githubusercontent.com/$repo/$commit/$file" | wc -l)
echo "COUNT|$repo|$commit|$file|$lines"
