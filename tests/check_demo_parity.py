"""Compare browser-exported orders/operations to the original Python objective."""
import csv
import io
import json
import random
import subprocess
import sys
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from utils import PFSProblem  # noqa: E402


node = r"""
import {readFileSync} from 'node:fs';
import {problem, presets, scheduleCSV, solve} from './demo/solver.mjs';
const random = JSON.parse(readFileSync(0,'utf8'));
const cases = [...Object.values(presets).map(p=>p.times), ...random];
const results = cases.map(times => {
  const p = problem(times);
  const modes = [
    solve(p,{mode:'sa',seed:7,swaps:4000,temperature:24}),
    solve(p,{mode:'neh'})
  ];
  if(p.jobs <= 5) modes.push(solve(p, {mode:'exact'}));
  return {times, modes:modes.map(run => ({
    mode:run.mode, schedules:['natural','baseline','result'].map(view=>({
      ...run[view],csv:scheduleCSV(run[view])
    }))
  }))};
});
process.stdout.write(JSON.stringify(results));
"""


class Ordered:
    def __init__(self, order):
        self.sol = np.array(order, dtype=np.int64)


def validate_constraints(schedule, times):
    order = schedule["order"]
    m, n = len(times), len(times[0])
    assert sorted(order) == list(range(n))
    rows = schedule["operations"]
    assert len(rows) == m * n
    machine_end = [0] * m
    for p, job in enumerate(order):
        previous = 0
        for k in range(m):
            row = rows[p * m + k]
            assert (row["job"], row["machine"], row["position"]) == (job, k, p + 1)
            assert row["start"] == max(machine_end[k], previous)
            assert row["duration"] == times[k][job]
            assert row["finish"] == row["start"] + row["duration"]
            previous = machine_end[k] = row["finish"]
    assert max(machine_end) == schedule["makespan"]


def check():
    rng = random.Random(51)
    cases = [[[0]], [[0,2], [3,0]], [[0,0,0], [0,0,0]]]
    for n in range(2, 7):
        for m in range(1, 5):
            cases.append([[rng.randint(0, 60) for _ in range(n)] for _ in range(m)])
    checked = 0
    results = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", node], text=True,
                                                 input=json.dumps(cases), cwd=ROOT))
    with TemporaryDirectory() as directory:
        work = Path(directory)
        for i, case in enumerate(results):
            times = case["times"]
            width, height = len(times[0]), len(times)
            instance = work / "synthetic.txt"
            instance.write_text(f"{width} {height}\n" + "\n".join(" ".join(map(str,row)) for row in times))
            problem = PFSProblem(instance)
            for mode in case["modes"]:
                for s in mode["schedules"]:
                    validate_constraints(s, times)
                    order = Ordered(s["order"])
                    assert problem.evaluate(order) == s["makespan"]
                    target = work / "schedule.csv"
                    assert problem.write_schedule(order, target) == s["makespan"]
                    assert target.read_bytes() == s["csv"].encode("ascii")
                    assert len(list(csv.reader(io.StringIO(s["csv"])))) == len(s["operations"]) + 1
                    target.unlink()
                    checked += 1
                if mode["mode"] == "exact":
                    optimum = min(problem.evaluate(Ordered(order)) for order in permutations(range(width)))
                    assert mode["schedules"][-1]["makespan"] == optimum, (i,optimum)
    print(f"{checked} browser schedules on {len(results)} synthetic grids match the Python makespan, constraints and CSV bytes.")


if __name__ == "__main__":
    check()
