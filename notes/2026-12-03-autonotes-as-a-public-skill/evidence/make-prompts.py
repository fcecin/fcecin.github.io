#!/usr/bin/env python3
"""make-prompts.py: write the six prompts of the transfer test, in the directory of this script.

A prompt "with" has the page of the method before the task. A prompt "without" has only the task.
"""
import pathlib
here = pathlib.Path(__file__).resolve().parent
read = lambda name: (here / name).read_text(encoding='utf-8')
page = ('A site of technical notes follows the method of this page. You get the page as its HTML source, '
        'and you cannot open its links.\n\nTHE PAGE:\n\n' + read('page-as-given.html') + '\n\nEND OF THE PAGE.\n\n')
draft = '\nTHE DRAFT:\n\n' + read('draft.html')
prompts = {
    'review-without': read('task-review.txt') + draft,
    'review-with': page + read('task-review.txt') + draft,
    'triage-without': read('task-triage.txt'),
    'triage-with': page + read('task-triage.txt'),
    'setup-without': read('task-setup-without.txt'),
    'setup-with': page + read('task-setup-with.txt'),
}
for name, text in prompts.items():
    (here / f'{name}.prompt').write_text(text, encoding='utf-8')
