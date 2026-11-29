#!/usr/bin/env python3
"""Budgeted experiment ledger for a scored task.

    init    snapshot and seal a task, set the evaluation budget
    clone   copy a program to the next index without its results
    eval    evaluate a program exactly once
    status  show attempts, the best program, and the remaining budget
    export  print every attempt as a Markdown table

The ledger (attempts.jsonl) is append-only. A call is counted when it starts, so crashed and
interrupted evaluations consume budget too. Candidate code runs with your permissions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

PROGRAM_NAME = re.compile(r"^program_(0|[1-9]\d*)$")
SEALED = ("task.md", "evaluate.py")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", ".git")


class LoopError(Exception):
    """A request the ledger refuses."""


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_digest(root: Path) -> str:
    total = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            total.update(str(path.relative_to(root)).encode() + b"\0" + digest(path).encode())
    return total.hexdigest()


def load_config(run: Path) -> dict:
    path = run / "loop_config.json"
    if not path.is_file():
        raise LoopError(f"{run} is not a run directory; use 'init' first")
    return json.loads(path.read_text(encoding="utf-8"))


def read_ledger(run: Path) -> list[dict]:
    path = run / "attempts.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_ledger(run: Path, event: dict) -> None:
    with open(run / "attempts.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")


@contextmanager
def locked(run: Path):
    lock = run / "ledger.lock"
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise LoopError(f"another process holds {lock}; remove it only if no evaluation is starting") from None
    try:
        yield
    finally:
        lock.unlink()


def attempts(run: Path) -> dict[str, dict]:
    """Merge the start and finish events of each evaluated program, in start order."""
    merged: dict[str, dict] = {}
    for event in read_ledger(run):
        row = merged.setdefault(event["program"], {"status": "interrupted"})
        row.update({key: value for key, value in event.items() if key != "event"})
    return merged


def best_program(rows: dict[str, dict]) -> str | None:
    scored = [(row["combined_score"], -int(name.split("_")[1]), name)
              for name, row in rows.items() if row["status"] == "scored" and row["correct"]]
    return max(scored)[2] if scored else None


def program_dir(run: Path, name: str) -> Path:
    if not PROGRAM_NAME.match(name):
        raise LoopError(f"invalid program name '{name}'; expected program_<n>")
    path = run / "programs" / name
    if not path.is_dir():
        raise LoopError(f"{path} does not exist")
    return path


def entrypoint_of(program: Path) -> Path:
    spec = (program / "program_spec.toml").read_text(encoding="utf-8")
    section = re.search(r"^\[entrypoint\]\s*$(.*?)(?=^\[|\Z)", spec, re.M | re.S)
    path = section and re.search(r"""^\s*path\s*=\s*(["'])(.*?)\1""", section.group(1), re.M)
    if not path:
        raise LoopError(f"{program}/program_spec.toml has no [entrypoint] path")
    code_root = (program / "src").resolve()
    entrypoint = (code_root / path.group(2)).resolve()
    if code_root not in entrypoint.parents or not entrypoint.is_file():
        raise LoopError(f"entrypoint {path.group(2)} must be a file inside src/")
    return entrypoint


def command_init(args) -> None:
    task = Path(args.task).expanduser().resolve()
    run = Path(args.run).expanduser().resolve()
    for name in (*SEALED, "program_0/program_spec.toml"):
        if not (task / name).is_file():
            raise LoopError(f"task is missing {name}")
    if run.exists() and any(run.iterdir()):
        raise LoopError(f"{run} is not empty; a run directory is never reused")
    if task == run or task in run.parents:
        raise LoopError("the run directory must be outside the task directory")
    if args.max_evals < 1:
        raise LoopError("--max-evals must be >= 1")
    run.mkdir(parents=True, exist_ok=True)
    shutil.copytree(task, run / "task", ignore=IGNORE)
    shutil.copytree(run / "task" / "program_0", run / "programs" / "program_0", ignore=IGNORE)
    config = {
        "created_at": now(),
        "max_evals": args.max_evals,
        "sealed": {name: digest(run / "task" / name) for name in SEALED},
    }
    (run / "loop_config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"initialized {run} with a budget of {args.max_evals} evaluation(s)")


def command_clone(args) -> None:
    run = Path(args.run).expanduser().resolve()
    load_config(run)
    rows = attempts(run)
    source_name = args.source or best_program(rows) or "program_0"
    source = program_dir(run, source_name)
    if source_name != "program_0" and source_name not in rows:
        raise LoopError(f"{source_name} has not been evaluated; evaluate it before building on it")
    if source_name in rows and rows[source_name].get("source_sha256") != tree_digest(source / "src"):
        raise LoopError(f"{source_name} was modified after it was evaluated; restore it before cloning")
    indexes = [int(match.group(1)) for path in (run / "programs").iterdir()
               if (match := PROGRAM_NAME.match(path.name))]
    destination = run / "programs" / f"program_{max(indexes) + 1}"
    # Only the program itself is copied: evaluator results live under results/.
    shutil.copytree(source / "src", destination / "src", ignore=IGNORE)
    shutil.copyfile(source / "program_spec.toml", destination / "program_spec.toml")
    print(f"cloned {source_name} -> {destination}")


def run_evaluator(run: Path, entrypoint: Path, results: Path, timeout: float, python: str,
                  replications: int) -> dict:
    command = [python, str(run / "task" / "evaluate.py"), "--program_path", str(entrypoint),
               "--results_dir", str(results)]
    if replications > 1:
        command += ["--num_replications", str(replications)]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("NUM_REPLICATIONS", None)
    with open(results / "evaluator.log", "wb") as log:
        child = subprocess.Popen(command, cwd=run / "task", env=env, stdout=log,
                                 stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = child.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            # SIGINT first, so the evaluator can stop the candidate it started.
            child.send_signal(signal.SIGINT if os.name == "posix" else signal.SIGTERM)
            try:
                child.wait(timeout=30)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
            return {"status": "timeout"}
    if code != 0:
        return {"status": "evaluator_error", "exit_code": code}
    try:
        score = json.loads((results / "metrics.json").read_text(encoding="utf-8"))["combined_score"]
        correct = json.loads((results / "correct.json").read_text(encoding="utf-8"))["correct"]
    except (OSError, ValueError, KeyError, TypeError):
        return {"status": "invalid_output"}
    if type(score) not in (int, float) or not math.isfinite(score) or type(correct) is not bool:
        return {"status": "invalid_output"}
    return {"status": "scored", "combined_score": score, "correct": correct}


def command_eval(args) -> None:
    run = Path(args.run).expanduser().resolve()
    config = load_config(run)
    program = program_dir(run, args.program)
    entrypoint = entrypoint_of(program)
    changed = [name for name, expected in config["sealed"].items()
               if not (run / "task" / name).is_file() or digest(run / "task" / name) != expected]
    if changed:
        raise LoopError(f"sealed task file(s) changed: {', '.join(changed)}; start a new run instead")
    with locked(run):
        rows = attempts(run)
        if args.program in rows:
            raise LoopError(f"{args.program} was already evaluated; clone it to try again")
        if len(rows) >= config["max_evals"]:
            raise LoopError(f"budget exhausted: {len(rows)} of {config['max_evals']} evaluations used")
        results = run / "results" / args.program
        results.mkdir(parents=True, exist_ok=False)
        append_ledger(run, {"event": "start", "program": args.program, "started_at": now(),
                            "note": args.note or "", "source_sha256": tree_digest(program / "src")})
    started = time.monotonic()
    outcome = run_evaluator(run, entrypoint, results, args.timeout, args.python, args.num_replications)
    append_ledger(run, {"event": "finish", "program": args.program,
                        "seconds": round(time.monotonic() - started, 2), **outcome})
    used = len(attempts(run))
    print(json.dumps({"program": args.program, **outcome}))
    print(f"budget: {used} of {config['max_evals']} used")
    if outcome["status"] != "scored":
        raise LoopError(f"no score recorded ({outcome['status']}); see {results / 'evaluator.log'}")


def summary(run: Path) -> dict:
    config = load_config(run)
    rows = attempts(run)
    modified = [name for name, row in rows.items()
                if (run / "programs" / name / "src").is_dir()
                and row.get("source_sha256") != tree_digest(run / "programs" / name / "src")]
    baseline = rows.get("program_0", {})
    return {
        "max_evals": config["max_evals"],
        "used": len(rows),
        "remaining": config["max_evals"] - len(rows),
        "best": best_program(rows),
        "baseline_score": baseline.get("combined_score") if baseline.get("correct") else None,
        "valid": sum(row["status"] == "scored" and row["correct"] for row in rows.values()),
        "rejected": sum(row["status"] == "scored" and not row["correct"] for row in rows.values()),
        "unscored": sum(row["status"] != "scored" for row in rows.values()),
        "modified_after_evaluation": modified,
        "attempts": [{"program": name, **row} for name, row in rows.items()],
    }


def table(report: dict) -> str:
    lines = ["| Program | Status | Correct | Search score | Delta vs baseline | Note |",
             "|---|---|---|---:|---:|---|"]
    base = report["baseline_score"]
    for row in report["attempts"]:
        scored = row["status"] == "scored"
        valid = scored and row["correct"]
        score = f"{row['combined_score']:.6g}" if valid else "-"
        delta = f"{row['combined_score'] - base:+.6g}" if valid and base is not None else "-"
        correct = ("yes" if row["correct"] else "no") if scored else "-"
        note = row.get("note", "").replace("|", "/").replace("\n", " ")
        lines.append(f"| {row['program']} | {row['status']} | {correct} | {score} | {delta} | {note} |")
    return "\n".join(lines)


def command_status(args) -> None:
    report = summary(Path(args.run).expanduser().resolve())
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(table(report))
    print(f"\nbest correct program: {report['best'] or 'none'}")
    print(f"budget: {report['used']} of {report['max_evals']} used, {report['remaining']} left")
    for name in report["modified_after_evaluation"]:
        print(f"WARNING {name} was modified after it was evaluated; its score no longer describes it")


def command_export(args) -> None:
    report = summary(Path(args.run).expanduser().resolve())
    print("## Search trajectory (search scores are proxies, not final results)\n")
    print(table(report))
    print(f"\nEvaluations: {report['used']} of {report['max_evals']}; valid: {report['valid']}; "
          f"rejected (correct=false): {report['rejected']}; no score: {report['unscored']}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--task", required=True)
    init.add_argument("--max-evals", type=int, required=True)
    init.set_defaults(handler=command_init)
    clone = sub.add_parser("clone")
    clone.add_argument("--from", dest="source", help="program to copy (default: best correct)")
    clone.set_defaults(handler=command_clone)
    evaluate = sub.add_parser("eval")
    evaluate.add_argument("--program", required=True)
    evaluate.add_argument("--note", help="one line describing the change")
    evaluate.add_argument("--timeout", type=float, default=3600.0)
    evaluate.add_argument("--num-replications", type=int, default=1)
    evaluate.add_argument("--python", default=sys.executable)
    evaluate.set_defaults(handler=command_eval)
    status = sub.add_parser("status")
    status.add_argument("--json", action="store_true")
    status.set_defaults(handler=command_status)
    export = sub.add_parser("export")
    export.set_defaults(handler=command_export)
    for command in (init, clone, evaluate, status, export):
        command.add_argument("--run", required=True, help="run directory")
    args = parser.parse_args()
    try:
        args.handler(args)
    except LoopError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
