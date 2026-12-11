"""Verify saved optimization counts without importing experimental code."""
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def verify():
    observed = {}
    for experiment, filename, column in [
        ("EXP1", "results.csv", "evaluations"),
        ("EXP2", "runs.csv", "simulator_calls"),
    ]:
        rows = read_rows(ROOT / experiment / "results_summary" / filename)
        observed[experiment] = [len(rows), sum(int(row[column]) for row in rows)]
    phase = json.loads((ROOT / "EXP3/results_summary/phase_costs.json").read_text())
    observed["EXP3"] = [phase["optimization"]["tasks"], phase["optimization"]["calls"]]
    rows = []
    for path in sorted((ROOT / "EXP4/results_summary/supplementary").glob("*/run_metadata.csv")):
        rows.extend(read_rows(path))
    observed["EXP4"] = [len(rows), sum(int(row["evaluations"]) for row in rows)]
    expected = {"EXP1": [90, 216000], "EXP2": [600, 360000],
                "EXP3": [900, 7372800], "EXP4": [32460, 389520000]}
    if observed != expected:
        raise ValueError(f"Saved-evidence discrepancy: {observed!r}")
    total = [sum(pair[i] for pair in observed.values()) for i in range(2)]
    if total != [34050, 397468800]:
        raise ValueError(f"Combined count discrepancy: {total!r}")
    print(json.dumps({"experiments": observed, "total": total,
                      "columns": ["runs", "optimization_stage_evaluations"],
                      "scope": "Saved evidence only; no simulation or optimization"}, indent=2))


if __name__ == "__main__":
    verify()
