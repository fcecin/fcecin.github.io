#!/usr/bin/env python3
"""gen_noflush.py: write noflush-rows.html and noflush.html of this note from evidence/results-noflush.table.txt."""
import html
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results-noflush.table.txt'
rows = [line.split('|')[1:] for line in table.read_text(encoding='utf-8').splitlines() if line.startswith('NOFLUSH|')]
COPY = {'as it is': 'as they are', 'no write before the fork': 'with no write before the fork'}
AFTER = {'the parent goes on, and flushes': 'goes on, and flushes', 'the parent ends at once': 'ends at once'}
out, has = [], {}
for commit, copy, after, child, before, buffered, files in rows:
    names = ', '.join(f'<code>{html.escape(x.split("=")[0])}</code> {x.split("=")[1]} bytes' for x in files.split())
    out.append(f'    <tr><td>{COPY[copy]}</td><td>{AFTER[after]}</td><td class="n">{child}</td><td>{before}</td>'
               f'<td>{buffered}</td><td>{names}</td></tr>')
    has[copy, after] = buffered
(here / 'noflush-rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
word = lambda copy, after: 'had' if has[copy, after] == 'yes' else 'did not have'
NO, ON, END = 'no write before the fork', 'the parent goes on, and flushes', 'the parent ends at once'
assert has['as it is', ON] == has['as it is', END] == 'yes'
(here / 'noflush.html').write_text(
    '<span data-b="measured" data-d="d-noflush">'
    f'With no write before the fork, the load {word(NO, ON)} the buffered update when the parent went on and flushed '
    f'later. It {word(NO, END)} it when the parent ended at once. With the headers as they are, the load had it in the '
    'two cases.<sup class="basis"><a href="#d-noflush">run</a></sup></span>\n', encoding='utf-8')
