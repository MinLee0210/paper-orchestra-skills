#!/usr/bin/env python3
"""Summarize ablation and baseline runs against one control.

Input is a JSON array (or a CSV file) of runs with the fields variant, kind (control,
ablation, or baseline), seed, score, and correct. A run counts toward the statistics only
when correct is true and the score is finite; every other run is reported as failed.

Scores are higher-is-better unless --lower-is-better is given. The output is descriptive:
it does not test significance.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path

KINDS = ("control", "ablation", "baseline")


def parse_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "false"):
        return text == "true"
    raise ValueError(f"correct must be true or false, not {value!r}")


def parse_score(value: object) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError("score must be a number")
    score = float(value)
    return score if math.isfinite(score) else None


def load_runs(path: Path) -> list[dict]:
    if path.suffix.lower() == ".csv":
        with open(path, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    else:
        rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected a non-empty list of runs")
    runs, seen = [], set()
    for index, row in enumerate(rows):
        missing = [key for key in ("variant", "kind", "seed", "correct") if key not in row]
        if missing:
            raise ValueError(f"run {index} is missing {', '.join(missing)}")
        run = {
            "variant": str(row["variant"]),
            "kind": str(row["kind"]),
            "seed": str(row["seed"]),
            "score": parse_score(row.get("score")),
            "correct": parse_bool(row["correct"]),
        }
        if run["kind"] not in KINDS:
            raise ValueError(f"run {index}: kind must be one of {', '.join(KINDS)}")
        key = (run["variant"], run["seed"])
        if key in seen:
            raise ValueError(f"duplicate run for variant '{key[0]}' seed {key[1]}; keep every seed once")
        seen.add(key)
        runs.append(run)
    return runs


def summarize(runs: list[dict], lower_is_better: bool = False) -> dict:
    variants: dict[str, list[dict]] = {}
    for run in runs:
        variants.setdefault(run["variant"], []).append(run)
    for name, rows in variants.items():
        if len({row["kind"] for row in rows}) > 1:
            raise ValueError(f"variant '{name}' has more than one kind")
    controls = [name for name, rows in variants.items() if rows[0]["kind"] == "control"]
    if len(controls) != 1:
        raise ValueError(f"exactly one control variant is required, found {len(controls)}")
    control = controls[0]

    def valid(name: str) -> dict[str, float]:
        return {row["seed"]: row["score"] for row in variants[name]
                if row["correct"] and row["score"] is not None}

    control_scores = valid(control)
    control_seeds = {row["seed"] for row in variants[control]}
    warnings: list[str] = []
    results = []
    for name in sorted(variants, key=lambda item: (item != control, item)):
        scores = valid(name)
        planned = len(variants[name])
        row = {
            "variant": name,
            "kind": variants[name][0]["kind"],
            "completed": len(scores),
            "planned": planned,
            "mean": statistics.fmean(scores.values()) if scores else None,
            "std": statistics.stdev(scores.values()) if len(scores) > 1 else None,
            "delta": None,
            "paired_delta": None,
            "paired_seeds": 0,
            "delta_over_pooled_std": None,
            "direction": None,
        }
        if len(scores) < planned:
            warnings.append(f"{name}: {planned - len(scores)} of {planned} run(s) failed or have no score")
        if len(scores) < 2:
            warnings.append(f"{name}: fewer than two valid runs, so there is no spread estimate")
        if name != control:
            if {item["seed"] for item in variants[name]} != control_seeds:
                warnings.append(f"{name}: seeds differ from the control")
            shared = sorted(set(scores) & set(control_scores))
            if shared:
                row["paired_seeds"] = len(shared)
                row["paired_delta"] = statistics.fmean(scores[s] - control_scores[s] for s in shared)
            if scores and control_scores:
                row["delta"] = row["mean"] - statistics.fmean(control_scores.values())
                if row["delta"] == 0:
                    row["direction"] = "equal"
                else:
                    row["direction"] = "better" if (row["delta"] < 0) == lower_is_better else "worse"
                if len(scores) > 1 and len(control_scores) > 1:
                    pooled = math.sqrt(
                        ((len(scores) - 1) * statistics.variance(scores.values())
                         + (len(control_scores) - 1) * statistics.variance(control_scores.values()))
                        / (len(scores) + len(control_scores) - 2)
                    )
                    if pooled > 0:
                        row["delta_over_pooled_std"] = abs(row["delta"]) / pooled
        results.append(row)
    return {"control": control, "lower_is_better": lower_is_better, "variants": results,
            "warnings": warnings}


def number(value: float | None, digits: int, signed: bool = False) -> str:
    if value is None:
        return "-"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"


def markdown(summary: dict, metric: str, digits: int) -> str:
    better = "lower" if summary["lower_is_better"] else "higher"
    lines = [
        f"| Variant | Kind | Runs | {metric} (mean) | Std | Delta vs control | Paired delta (seeds) "
        "| \\|Delta\\| / pooled std |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["variants"]:
        paired = (f"{number(row['paired_delta'], digits, True)} ({row['paired_seeds']})"
                  if row["paired_seeds"] else "-")
        lines.append(
            f"| {row['variant']} | {row['kind']} | {row['completed']}/{row['planned']} "
            f"| {number(row['mean'], digits)} | {number(row['std'], digits)} "
            f"| {number(row['delta'], digits, True)} | {paired} "
            f"| {number(row['delta_over_pooled_std'], 2)} |"
        )
    lines.append("")
    lines.append(f"Control: {summary['control']}. {better.capitalize()} is better. "
                 "Standard deviation is the sample estimate. No significance test was run.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", help="JSON array or CSV of runs")
    parser.add_argument("--metric", default="combined_score", help="column heading for the score")
    parser.add_argument("--lower-is-better", action="store_true")
    parser.add_argument("--digits", type=int, default=4)
    parser.add_argument("--json", help="also write the summary to this file")
    args = parser.parse_args()
    try:
        summary = summarize(load_runs(Path(args.runs)), args.lower_is_better)
    except (OSError, ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(markdown(summary, args.metric, args.digits))
    for warning in summary["warnings"]:
        print(f"WARNING {warning}", file=sys.stderr)
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
