"""The tuning harness: a tool beside the product
(docs/specs/t2-a-tuning-harness.md).

One command runs DSPy's optimizer GEPA over an agent's own request with a
candidate text in the place of its instructions. The agent's own grader
scores each reply, and what it found wrong is what the optimizer reads.
What comes out is a candidate text in a file, for a person to read. A
second command asks the starting text and the candidate on a set no
search scored a text on. Nothing in the product changes: no fixed text, no
runner, no request and no table.

This is a plain package and no Django app: it has no model, no migration
and no URL, and the product imports nothing of it. One module of it,
`tuning.gepa_run`, imports DSPy and GEPA, which are installed in the image
of the `tools` service alone; every other module here imports neither.
"""
