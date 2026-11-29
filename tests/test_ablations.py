from __future__ import annotations

import json

import pytest

from conftest import load_script, run_script

SCRIPT = "skills/research-ablation-study/scripts/summarize_ablations.py"
ablations = load_script(SCRIPT)


def run(variant, kind, seed, score, correct=True):
    return {"variant": variant, "kind": kind, "seed": seed, "score": score, "correct": correct}


RUNS = [
    run("full", "control", 0, 1.0),
    run("full", "control", 1, 1.2),
    run("no_x", "ablation", 0, 0.5),
    run("no_x", "ablation", 1, 0.9, correct=False),
]


def summarize(tmp_path, rows, **kwargs):
    path = tmp_path / "runs.json"
    path.write_text(json.dumps(rows))
    return ablations.summarize(ablations.load_runs(path), **kwargs)


def test_failed_runs_are_counted_and_reported(tmp_path):
    summary = summarize(tmp_path, RUNS)
    control, variant = summary["variants"]
    assert control["variant"] == "full"
    assert (variant["completed"], variant["planned"]) == (1, 2)
    assert variant["delta"] == pytest.approx(-0.6)
    assert variant["paired_delta"] == pytest.approx(-0.5)
    assert variant["direction"] == "worse"
    assert variant["delta_over_pooled_std"] is None
    assert any("failed" in warning for warning in summary["warnings"])


def test_pooled_standard_deviation_ratio(tmp_path):
    rows = [run("full", "control", 0, 1.0), run("full", "control", 1, 3.0),
            run("b", "baseline", 0, 5.0), run("b", "baseline", 1, 7.0)]
    variant = summarize(tmp_path, rows)["variants"][1]
    assert variant["delta_over_pooled_std"] == pytest.approx(4 / 2 ** 0.5)
    assert variant["direction"] == "better"


def test_lower_is_better_flips_direction(tmp_path):
    assert summarize(tmp_path, RUNS, lower_is_better=True)["variants"][1]["direction"] == "better"


def test_unmatched_seeds_are_flagged(tmp_path):
    rows = [run("full", "control", 0, 1.0), run("b", "baseline", 9, 0.5)]
    summary = summarize(tmp_path, rows)
    assert any("seeds differ" in warning for warning in summary["warnings"])
    assert summary["variants"][1]["paired_seeds"] == 0


@pytest.mark.parametrize("rows, message", [
    (RUNS + [run("full", "control", 0, 2.0)], "duplicate run"),
    (RUNS + [run("other", "control", 0, 2.0)], "exactly one control"),
    (RUNS[2:], "exactly one control"),
    ([run("full", "winner", 0, 1.0)], "kind must be"),
])
def test_invalid_inputs_are_rejected(tmp_path, rows, message):
    with pytest.raises(ValueError, match=message):
        summarize(tmp_path, rows)


def test_command_line_reads_csv_and_writes_json(tmp_path):
    path = tmp_path / "runs.csv"
    path.write_text("variant,kind,seed,score,correct\n"
                    "full,control,0,1.0,true\n"
                    "no_x,ablation,0,,false\n")
    output = tmp_path / "out/summary.json"
    completed = run_script(SCRIPT, str(path), "--json", str(output))
    assert completed.returncode == 0, completed.stderr
    assert "| no_x | ablation | 0/1 |" in completed.stdout
    assert json.loads(output.read_text())["control"] == "full"
