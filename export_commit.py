"""Publish the output of a trusted single-file exporter only on success."""
import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


def publish(target, command, *, require_bytes=False):
    target = Path(target)
    if not command:
        raise ValueError("an exporter command is required after --")
    tokens = [index for index, value in enumerate(command) if value == "{output}"]
    if len(tokens) > 1:
        raise ValueError("pass {output} at most once, as a separate argument")
    old_mode = None
    try:
        old_info = target.lstat()
        if not stat.S_ISREG(old_info.st_mode):
            raise ValueError("destination must be a regular file, not a link or directory")
        old_mode = stat.S_IMODE(old_info.st_mode)
    except FileNotFoundError:
        pass
    fd, raw_stage = tempfile.mkstemp(prefix=".export-commit-", suffix=target.suffix, dir=target.parent)
    stage = Path(raw_stage)
    try:
        with os.fdopen(fd, "wb") as output:
            argv = list(command)
            if tokens:
                argv[tokens[0]] = str(stage.absolute())
                outcome = subprocess.run(argv, check=False)
            else:
                outcome = subprocess.run(argv, stdout=output, check=False)
        if outcome.returncode:
            return outcome.returncode if outcome.returncode > 0 else 128 - outcome.returncode
        info = stage.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("exporter did not leave a regular staged file")
        if require_bytes and info.st_size == 0:
            raise ValueError("export was empty; destination kept")
        with stage.open("r+b") as data:
            if old_mode is not None and os.name == "posix":
                os.fchmod(data.fileno(), old_mode)
            os.fsync(data.fileno())
        os.replace(stage, target)
        return 0
    finally:
        stage.unlink(missing_ok=True)


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(
        usage="%(prog)s [--require-bytes] DESTINATION -- PROGRAM [ARG ...]",
        description=__doc__,
        epilog="Use a literal {output} argument for file exporters, otherwise capture stdout.",
    )
    p.add_argument("--require-bytes", action="store_true")
    p.add_argument("destination")
    if "--" not in values:
        p.parse_args(values)
        p.error("separate the exporter command with --")
    sep = values.index("--")
    args = p.parse_args(values[:sep])
    if not values[sep + 1:]:
        p.error("an exporter command is required after --")
    try:
        return publish(args.destination, values[sep + 1:], require_bytes=args.require_bytes)
    except KeyboardInterrupt:
        print("export-commit: interrupted", file=sys.stderr)
        return 130
    except (OSError, ValueError) as exc:
        print(f"export-commit: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
