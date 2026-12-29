# promptdiff-cli

A small, stdlib-only command line tool for comparing two prompt revision files. It normalizes whitespace and case before diffing so formatting edits do not hide real changes, then calls out constraint lines that disappear from the newer revision.

```
python promptdiff.py v1.md v2.md
```

Use `--json` for structured output, or `--fail-on-removed` when a review script should stop on a dropped constraint. The JSON report includes changes, removed_constraints, and added_constraints. Run the tests with:

```
python -m unittest discover -s tests
```
