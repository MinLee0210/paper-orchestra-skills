"""Baseline candidate for the demo task: ten seeded random points."""

import json
import os
import random

NUM_POINTS = 10


def main() -> None:
    rng = random.Random(int(os.environ.get("TASK_SEED", "0")))
    points = [rng.random() for _ in range(NUM_POINTS)]
    with open("solution.json", "w", encoding="utf-8") as handle:
        json.dump({"points": points}, handle)


if __name__ == "__main__":
    main()
