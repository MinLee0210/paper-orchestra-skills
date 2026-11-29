from __future__ import annotations

import json
import shutil

import pytest

from conftest import run_script

NEW = "skills/research-task-setup/scripts/new_task.py"
CHECK = "skills/research-task-setup/scripts/check_task.py"


def scaffold(tmp_path):
    task = tmp_path / "task"
    completed = run_script(NEW, str(task))
    assert completed.returncode == 0, completed.stderr
    return task


def check(task, *args):
    completed = run_script(CHECK, str(task), "--json", *args)
    return completed.returncode, json.loads(completed.stdout)


def other_program(tmp_path, task, source):
    program = tmp_path / "other_program"
    shutil.copytree(task / "program_0", program)
    (program / "src/program.py").write_text(source)
    return program


def test_scaffold_passes_a_replayed_evaluation(tmp_path):
    task = scaffold(tmp_path)
    code, result = check(task, "--run", "--expect", "correct", "--repeat", "2")
    assert code == 0, result
    assert len(result["runs"]) == 2
    assert any("TODO" in warning for warning in result["warnings"])


def test_scaffold_refuses_to_overwrite(tmp_path):
    task = scaffold(tmp_path)
    again = run_script(NEW, str(task))
    assert again.returncode == 1
    assert "refusing" in again.stderr


@pytest.mark.parametrize("source", [
    'import json\njson.dump({"points": [2] * 10}, open("solution.json", "w"))\n',
    "raise SystemExit(3)\n",
    'print("combined_score=999")\n',
])
def test_candidate_failures_are_incorrect_with_a_worst_score(tmp_path, source):
    task = scaffold(tmp_path)
    program = other_program(tmp_path, task, source)
    code, result = check(task, "--program", str(program), "--expect", "incorrect")
    assert code == 0, result
    assert result["runs"][0]["combined_score"] < 0


def test_candidate_does_not_receive_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_API_KEY", "secret")
    task = scaffold(tmp_path)
    program = other_program(tmp_path, task, (
        "import json, os\n"
        'assert "FAKE_API_KEY" not in os.environ\n'
        'json.dump({"points": [i / 9 for i in range(10)]}, open("solution.json", "w"))\n'
    ))
    code, result = check(task, "--program", str(program), "--expect", "correct")
    assert code == 0, result


def test_unseeded_candidate_fails_replay(tmp_path):
    task = scaffold(tmp_path)
    program = other_program(tmp_path, task, (
        "import json, random\n"
        'json.dump({"points": [random.random() for _ in range(10)]}, open("solution.json", "w"))\n'
    ))
    code, result = check(task, "--program", str(program), "--repeat", "3")
    assert code == 1
    assert any("replay" in error for error in result["errors"])


def test_missing_rubrics_fail_static_checks(tmp_path):
    task = scaffold(tmp_path)
    text = (task / "task.md").read_text()
    (task / "task.md").write_text(text.split("# Rubrics")[0])
    code, result = check(task)
    assert code == 1
    assert any("Rubrics" in error for error in result["errors"])


def test_entrypoint_cannot_leave_src(tmp_path):
    task = scaffold(tmp_path)
    spec = task / "program_0/program_spec.toml"
    spec.write_text(spec.read_text().replace('"program.py"', '"../../evaluate.py"'))
    code, result = check(task)
    assert code == 1
    assert any("inside src" in error for error in result["errors"])


def test_evaluator_that_writes_into_the_task_fails(tmp_path):
    task = scaffold(tmp_path)
    evaluator = task / "evaluate.py"
    marker = "    args.results_dir.mkdir(parents=True, exist_ok=True)\n"
    text = evaluator.read_text()
    assert marker in text
    evaluator.write_text(text.replace(
        marker, marker + '    Path(__file__).with_name("leftover.txt").write_text("x")\n'))
    code, result = check(task, "--run")
    assert code == 1
    assert any("modified the task" in error for error in result["errors"])
