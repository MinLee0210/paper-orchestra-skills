from __future__ import annotations

import json

from conftest import run_script

NEW = "skills/research-task-setup/scripts/new_task.py"
LOOP = "skills/research-experiment-loop/scripts/loop.py"
EVEN_GRID = 'import json\njson.dump({"points": [i / 9 for i in range(10)]}, open("solution.json", "w"))\n'


def start(tmp_path, max_evals=3, evaluator=None):
    task, run = tmp_path / "task", tmp_path / "run"
    assert run_script(NEW, str(task)).returncode == 0
    if evaluator:
        (task / "evaluate.py").write_text(evaluator)
    completed = run_script(LOOP, "init", "--task", str(task), "--run", str(run),
                           "--max-evals", str(max_evals))
    assert completed.returncode == 0, completed.stderr
    return task, run


def loop(run, command, *args):
    return run_script(LOOP, command, "--run", str(run), *args)


def status(run):
    completed = loop(run, "status", "--json")
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def edit(run, name, source):
    (run / "programs" / name / "src/program.py").write_text(source)


def test_improvement_is_selected_as_best(tmp_path):
    _, run = start(tmp_path)
    assert loop(run, "eval", "--program", "program_0").returncode == 0
    assert loop(run, "clone").returncode == 0
    edit(run, "program_1", EVEN_GRID)
    assert loop(run, "eval", "--program", "program_1", "--note", "even grid").returncode == 0
    report = status(run)
    assert report["best"] == "program_1"
    assert (report["used"], report["valid"], report["remaining"]) == (2, 2, 1)
    exported = loop(run, "export").stdout
    assert "even grid" in exported and "proxies" in exported


def test_a_program_is_evaluated_only_once(tmp_path):
    _, run = start(tmp_path)
    assert loop(run, "eval", "--program", "program_0").returncode == 0
    again = loop(run, "eval", "--program", "program_0")
    assert again.returncode == 1 and "already evaluated" in again.stderr
    assert status(run)["used"] == 1


def test_budget_is_enforced(tmp_path):
    _, run = start(tmp_path, max_evals=1)
    assert loop(run, "eval", "--program", "program_0").returncode == 0
    assert loop(run, "clone").returncode == 0
    refused = loop(run, "eval", "--program", "program_1")
    assert refused.returncode == 1 and "budget exhausted" in refused.stderr


def test_rejected_candidate_is_never_best(tmp_path):
    _, run = start(tmp_path)
    assert loop(run, "clone").returncode == 0
    edit(run, "program_1", "raise SystemExit(1)\n")
    assert loop(run, "eval", "--program", "program_1").returncode == 0
    report = status(run)
    assert report["best"] is None
    assert report["rejected"] == 1


def test_evaluator_failure_consumes_budget_without_a_score(tmp_path):
    _, run = start(tmp_path, evaluator="raise SystemExit(7)\n")
    failed = loop(run, "eval", "--program", "program_0")
    assert failed.returncode == 1 and "evaluator_error" in failed.stderr
    report = status(run)
    assert (report["used"], report["unscored"]) == (1, 1)


def test_timeout_consumes_budget(tmp_path):
    _, run = start(tmp_path, evaluator="import time\ntime.sleep(60)\n")
    failed = loop(run, "eval", "--program", "program_0", "--timeout", "1")
    assert failed.returncode == 1 and "timeout" in failed.stderr
    assert status(run)["used"] == 1


def test_sealed_evaluator_cannot_change(tmp_path):
    task, run = start(tmp_path)
    # Editing the original task does not affect the snapshot.
    (task / "evaluate.py").write_text("raise SystemExit(1)\n")
    assert loop(run, "eval", "--program", "program_0").returncode == 0
    with open(run / "task/evaluate.py", "a") as handle:
        handle.write("# changed\n")
    assert loop(run, "clone").returncode == 0
    refused = loop(run, "eval", "--program", "program_1")
    assert refused.returncode == 1 and "sealed" in refused.stderr
    assert status(run)["used"] == 1


def test_clone_requires_an_unchanged_evaluated_source(tmp_path):
    _, run = start(tmp_path)
    assert loop(run, "clone").returncode == 0
    unevaluated = loop(run, "clone", "--from", "program_1")
    assert unevaluated.returncode == 1 and "has not been evaluated" in unevaluated.stderr
    assert loop(run, "eval", "--program", "program_1").returncode == 0
    edit(run, "program_1", EVEN_GRID)
    assert status(run)["modified_after_evaluation"] == ["program_1"]
    modified = loop(run, "clone", "--from", "program_1")
    assert modified.returncode == 1 and "modified" in modified.stderr


def test_program_names_cannot_escape_the_run(tmp_path):
    _, run = start(tmp_path)
    refused = loop(run, "eval", "--program", "../task/program_0")
    assert refused.returncode == 1 and "invalid program name" in refused.stderr


def test_run_directory_is_not_reused(tmp_path):
    task, run = start(tmp_path)
    again = run_script(LOOP, "init", "--task", str(task), "--run", str(run), "--max-evals", "2")
    assert again.returncode == 1 and "not empty" in again.stderr
