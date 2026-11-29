"""Evaluator for this task.

    python evaluate.py --program_path <program_k>/src/<entrypoint> --results_dir <dir> [--num_replications N]

Writes metrics.json (flat object, finite combined_score, higher is better) and correct.json
({"correct": bool, "error": optional}) into --results_dir. A candidate failure exits 0 with
correct=false; a non-zero exit means the evaluator itself failed.

The demo task asks for ten numbers in [0, 1] with the largest possible smallest gap. Replace
every TODO block and keep the command line, the output files, and the failure semantics.

The candidate runs with your user permissions. Use a container or a VM for untrusted code.

Adapted from the setup-task evaluator template of SakanaAI/AI-Scientist-v3 (Apache-2.0,
Copyright 2026 Sakana AI); shortened and changed, with a different demo task.
"""

import argparse
import json
import math
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

# TODO: task settings.
PROGRAM_TIMEOUT_SECONDS = 60  # about twice the baseline wall time
WORST_SCORE = -1e9  # finite and worse than any real score
NUM_POINTS = 10

MAX_ARTIFACT_BYTES = 1_000_000
LOG_TAIL_BYTES = 1_000_000
SECRET_ENV_TOKENS = ("AUTH", "CREDENTIAL", "KEY", "PASSWORD", "PROXY", "SECRET", "TOKEN")
DROPPED_ENV = {"PYTHONPATH", "PYTHONHOME", "TASK_SOURCE_DIR", "DATA_DIR"}

active_child = None


class CandidateFailure(Exception):
    """The candidate crashed, timed out, or broke a rule. The evaluation still completed."""


def kill_group(child) -> None:
    try:
        if hasattr(os, "killpg"):
            os.killpg(child.pid, signal.SIGKILL)
        else:
            child.kill()
    except (ProcessLookupError, PermissionError):
        pass


def stop_on_signal(signum, _frame) -> None:
    if active_child is not None:
        kill_group(active_child)
    raise SystemExit(128 + signum)


def code_root_of(entrypoint: Path) -> Path:
    """The candidate's src directory, next to the closest program_spec.toml."""
    for parent in entrypoint.parents:
        if (parent / "program_spec.toml").is_file():
            return parent / "src"
    raise FileNotFoundError(f"no program_spec.toml above {entrypoint}")


def candidate_environment(scratch: Path, seed: int) -> dict:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in DROPPED_ENV and not any(token in key.upper() for token in SECRET_ENV_TOKENS)
    }
    home = scratch / "home"
    home.mkdir(exist_ok=True)
    env.update(HOME=str(home), PYTHONDONTWRITEBYTECODE="1", TASK_SEED=str(seed))
    return env


def run_candidate(work: Path, entrypoint: Path, env: dict, log_path: Path) -> None:
    """Run the candidate in its own process group and always clean the group up."""
    global active_child
    with open(log_path, "wb") as log:
        child = subprocess.Popen(
            [sys.executable, str(entrypoint)],  # TODO: the command that runs a candidate
            cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        active_child = child
        try:
            returncode = child.wait(timeout=PROGRAM_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            raise CandidateFailure(f"timed out after {PROGRAM_TIMEOUT_SECONDS} s") from None
        finally:
            kill_group(child)
            child.wait()
            active_child = None
    if returncode != 0:
        raise CandidateFailure(f"program exited with code {returncode}; see stdout.log")


def read_artifact(path: Path):
    if path.is_symlink() or not path.is_file():
        raise CandidateFailure(f"missing {path.name}")
    if path.stat().st_size > MAX_ARTIFACT_BYTES:
        raise CandidateFailure(f"{path.name} is too large")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise CandidateFailure(f"unreadable {path.name}: {exc.__class__.__name__}") from None


def score(work: Path) -> dict:
    """TODO: validate the candidate's artifacts and compute metrics with evaluator-owned code."""
    payload = read_artifact(work / "solution.json")
    points = payload.get("points") if isinstance(payload, dict) else None
    if not isinstance(points, list) or len(points) != NUM_POINTS:
        raise CandidateFailure(f"points must be a list of {NUM_POINTS} numbers")
    for index, value in enumerate(points):
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise CandidateFailure(f"points[{index}] is not a number in [0, 1]")
    ordered = sorted(points)
    min_gap = min(b - a for a, b in zip(ordered, ordered[1:]))
    if not math.isfinite(min_gap):
        raise CandidateFailure("score is not finite")
    return {"combined_score": min_gap, "min_gap": min_gap}


def keep_log_tail(log_path: Path, results_dir: Path) -> None:
    if log_path.is_file():
        with open(log_path, "rb") as source:
            source.seek(max(0, log_path.stat().st_size - LOG_TAIL_BYTES))
            (results_dir / "stdout.log").write_bytes(source.read())


def run_replication(code_root: Path, entrypoint: Path, scratch: Path, results_dir: Path, seed: int) -> dict:
    work = scratch / f"work_{seed}"
    shutil.copytree(code_root, work, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".venv"))
    log_path = scratch / f"program_{seed}.log"
    try:
        run_candidate(work, entrypoint, candidate_environment(scratch, seed), log_path)
    finally:
        keep_log_tail(log_path, results_dir)
    return score(work)


def aggregate(runs: list) -> dict:
    metrics = {key: statistics.fmean(run[key] for run in runs) for key in runs[0]}
    metrics["combined_score_std"] = statistics.pstdev(run["combined_score"] for run in runs)
    metrics["num_replications"] = len(runs)
    return metrics


def write_results(results_dir: Path, metrics: dict, error) -> None:
    correct = {"correct": error is None}
    if error:
        correct["error"] = error[:500]
    (results_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True), encoding="utf-8")
    (results_dir / "correct.json").write_text(json.dumps(correct, indent=2, sort_keys=True), encoding="utf-8")


def evaluate(program_path: Path, results_dir: Path, replications: int) -> None:
    program_path = program_path.resolve()
    code_root = code_root_of(program_path)
    entrypoint = program_path.relative_to(code_root)
    scratch = Path(tempfile.mkdtemp(prefix="task-eval-"))
    try:
        runs = [run_replication(code_root, entrypoint, scratch, results_dir, seed) for seed in range(replications)]
        metrics = aggregate(runs)
        write_results(results_dir, metrics, None)
        print(f"[evaluate] combined_score={metrics['combined_score']:.6g} over {replications} run(s)")
    except CandidateFailure as failure:
        write_results(results_dir, {"combined_score": WORST_SCORE}, str(failure))
        print(f"[evaluate] candidate failed: {failure}", file=sys.stderr)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--program_path", type=Path, required=True)
    parser.add_argument("--results_dir", type=Path, required=True)
    parser.add_argument("--num_replications", type=int, default=int(os.environ.get("NUM_REPLICATIONS", "1")))
    args = parser.parse_args()
    if args.num_replications < 1:
        parser.error("--num_replications must be >= 1")
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, stop_on_signal)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    evaluate(args.program_path, args.results_dir.resolve(), args.num_replications)
    return 0


if __name__ == "__main__":
    sys.exit(main())
