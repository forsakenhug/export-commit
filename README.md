# Export Commit

Keep the last good export when a command quits after writing only part of the next one. Export Commit runs a trusted exporter without a shell, puts its single output in a temporary file beside the destination, and replaces the destination only after the exporter exits successfully.

Requires Python 3.10+ and no packages.

```sh
python export_commit.py --require-bytes report.json -- python make_report.py
python export_commit.py --require-bytes plan.json -- python make_plan.py --output "{output}"
```

The first example captures stdout (stderr stays on the terminal). The second substitutes the literal, standalone `{output}` argument with the staged file path. A nonzero exporter exit keeps an existing destination or leaves it absent and returns the exporter’s exit code. `--require-bytes` also rejects a successful but empty result. Without it, an empty output is allowed.

## Scope

- One file; this does not make an export to several files transactional.
- Choose a trusted exporter and a destination directory you control. This is not an isolation sandbox, a file-format validator, or a concurrent-writer lock.
- The staging file has the same suffix and is created in the destination directory. The file data is flushed before replacement. Parent-directory durability after power loss is not guaranteed; an uncatchable interruption can leave a hidden `.export-commit-*` staging file.
- Existing POSIX mode bits are retained when replacing a file. Ownership, ACLs, extended metadata and Windows read-only permissions are not copied. The tool refuses existing symbolic-link or directory destinations.

Run the regression suite with `python -m unittest -v`. The file-output regression exercises real processes: direct writing leaves invalid JSON after the producer fails; wrapping the same producer keeps the old JSON intact.
