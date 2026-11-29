#!/usr/bin/env python3
"""Check a scored task: required files, then real evaluator runs.

Without --run only static checks happen. With --run the evaluator executes the chosen
program (program_0 by default) and its outputs are validated. --repeat replays the same
program and fails when the result changes. Exit code 0 means every requested check passed.

Running a task executes its code with your permissions. Only check tasks you trust.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
IGNORED_DIRS = {"__pycache__", ".git", ".venv"}


def read_spec(path: Path) -> dict[str, str]:
    """Read the string keys of program_spec.toml, as "section.key", without a TOML library."""
    values: dict[str, str] = {}
    section = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        header = re.match(r"^\[([A-Za-z0-9_.-]+)\]", line)
        if header:
            section = header.group(1) + "."
            continue
        pair = re.match(r"""^([A-Za-z0-9_-]+)\s*=\s*(["'])(.*?)\2""", line)
        if pair:
            values[section + pair.group(1)] = pair.group(3)
    return values


def entrypoint_of(program_dir: Path) -> Path:
    """Return the entrypoint declared by a program directory, or raise ValueError."""
    spec_path = program_dir / "program_spec.toml"
    if not spec_path.is_file():
        raise ValueError(f"missing {spec_path}")
    spec = read_spec(spec_path)
    if spec.get("code_root") != "src":
        raise ValueError(f'{spec_path}: code_root must be "src"')
    relative = spec.get("entrypoint.path")
    if not relative:
        raise ValueError(f"{spec_path}: [entrypoint] path is missing")
    code_root = (program_dir / "src").resolve()
    entrypoint = (code_root / relative).resolve()
    if code_root not in entrypoint.parents:
        raise ValueError(f"{spec_path}: entrypoint must stay inside src/")
    if not entrypoint.is_file():
        raise ValueError(f"{spec_path}: entrypoint {relative} does not exist")
    return entrypoint


def sections(text: str) -> dict[str, str]:
    """Map each lower-cased heading to its body, including deeper subsections."""
    lines = text.splitlines()
    found: dict[str, str] = {}
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if not match:
            continue
        level, body = len(match.group(1)), []
        for following in lines[index + 1:]:
            other = HEADING.match(following)
            if other and len(other.group(1)) <= level:
                break
            body.append(following)
        found.setdefault(match.group(2).lower(), "\n".join(body).strip())
    return found


def static_checks(task: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    task_md = task / "task.md"
    if not task_md.is_file():
        errors.append("missing task.md")
    else:
        text = task_md.read_text(encoding="utf-8")
        found = sections(text)
        for name in ("goal", "rubrics"):
            if not found.get(name):
                errors.append(f"task.md needs a non-empty '{name.title()}' heading")
        if "TODO" in text:
            warnings.append("task.md still contains TODO markers")

    evaluator = task / "evaluate.py"
    if not evaluator.is_file():
        errors.append("missing evaluate.py")
    else:
        source = evaluator.read_text(encoding="utf-8")
        try:
            compile(source, str(evaluator), "exec")
        except SyntaxError as exc:
            errors.append(f"evaluate.py does not compile: line {exc.lineno}: {exc.msg}")
        if "TODO" in source:
            warnings.append("evaluate.py still contains TODO markers")

    try:
        entrypoint_of(task / "program_0")
    except ValueError as exc:
        errors.append(str(exc))
    return errors, warnings


def snapshot(task: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for directory, names, files in os.walk(task):
        names[:] = [name for name in names if name not in IGNORED_DIRS]
        for name in files:
            path = Path(directory) / name
            if path.is_file() and path.suffix != ".pyc":
                digests[str(path.relative_to(task))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digests


def read_outputs(results: Path) -> tuple[float, bool, str]:
    """Return (combined_score, correct, error) or raise ValueError for a contract violation."""
    payloads = {}
    for name in ("metrics.json", "correct.json"):
        try:
            payloads[name] = json.loads((results / name).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError(f"{name}: {exc}") from None
        if not isinstance(payloads[name], dict):
            raise ValueError(f"{name} must be a JSON object")
    score = payloads["metrics.json"].get("combined_score")
    if type(score) not in (int, float) or not math.isfinite(score):
        raise ValueError("metrics.json combined_score must be a finite number")
    correct = payloads["correct.json"].get("correct")
    if type(correct) is not bool:
        raise ValueError("correct.json 'correct' must be true or false")
    return float(score), correct, str(payloads["correct.json"].get("error", ""))


def run_once(task: Path, entrypoint: Path, python: str, timeout: float,
             replications: int) -> tuple[float, bool, str]:
    with tempfile.TemporaryDirectory(prefix="check-task-") as results:
        command = [python, str(task / "evaluate.py"), "--program_path", str(entrypoint),
                   "--results_dir", results]
        if replications > 1:
            command += ["--num_replications", str(replications)]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("NUM_REPLICATIONS", None)
        with tempfile.TemporaryFile() as log:
            child = subprocess.Popen(command, cwd=task, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = child.wait(timeout=timeout)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
                # SIGINT first, so the evaluator can stop the candidate it started.
                child.send_signal(signal.SIGINT if os.name == "posix" else signal.SIGTERM)
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                if isinstance(exc, KeyboardInterrupt):
                    raise
                raise ValueError(f"evaluator exceeded {timeout:.0f} s") from None
            if code != 0:
                log.seek(0)
                tail = log.read()[-1500:].decode("utf-8", errors="replace")
                raise ValueError(f"evaluator exited with code {code}:\n{tail}")
        return read_outputs(Path(results))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task_dir")
    parser.add_argument("--run", action="store_true", help="execute the evaluator")
    parser.add_argument("--program", help="program directory to evaluate (default: program_0)")
    parser.add_argument("--expect", choices=("correct", "incorrect", "any"), default="any")
    parser.add_argument("--repeat", type=int, default=1, help="evaluate this many times and compare")
    parser.add_argument("--tolerance", type=float, default=0.0, help="allowed score spread on replay")
    parser.add_argument("--num-replications", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.repeat < 1 or args.num_replications < 1:
        parser.error("--repeat and --num-replications must be >= 1")

    task = Path(args.task_dir).expanduser().resolve()
    if not task.is_dir():
        print(f"error: {task} is not a directory", file=sys.stderr)
        return 2

    errors, warnings = static_checks(task)
    runs: list[dict] = []
    wants_run = args.run or args.program or args.expect != "any" or args.repeat > 1
    if wants_run and not errors:
        program = Path(args.program).expanduser().resolve() if args.program else task / "program_0"
        before = snapshot(task)
        try:
            entrypoint = entrypoint_of(program)
            for _ in range(args.repeat):
                score, correct, error = run_once(task, entrypoint, args.python, args.timeout,
                                                 args.num_replications)
                runs.append({"combined_score": score, "correct": correct, "error": error})
        except ValueError as exc:
            errors.append(str(exc))
        if snapshot(task) != before:
            errors.append("the evaluation modified the task directory")
        if runs and args.expect != "any":
            wanted = args.expect == "correct"
            if any(run["correct"] is not wanted for run in runs):
                errors.append(f"expected {args.expect}, got {runs[0]}")
        if len(runs) > 1:
            scores = [run["combined_score"] for run in runs]
            if max(scores) - min(scores) > args.tolerance or len({run["correct"] for run in runs}) > 1:
                errors.append(f"result changed on replay: {scores}")

    result = {"task": str(task), "ok": not errors, "errors": errors, "warnings": warnings, "runs": runs}
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for run in runs:
            print(f"RUN     combined_score={run['combined_score']:.6g} correct={run['correct']} {run['error']}")
        for item in errors:
            print(f"ERROR   {item}")
        for item in warnings:
            print(f"WARNING {item}")
        print("OK" if result["ok"] else "FAILED")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
