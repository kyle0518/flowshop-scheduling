"""Run with python -m unittest -v, before and after make -C lib."""
import csv
from itertools import permutations
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from MemeticAlgorithm import MemeticAlgorithm
import search
from SimulatedAnnealing import SimulatedAnnealing
from utils import PFSProblem, Solution


ROOT = Path(__file__).resolve().parent


def cli(script, *args):
    return subprocess.run(
        [sys.executable, script, *args], cwd=ROOT, check=True, text=True,
        capture_output=True, timeout=30,
    ).stdout


class FlowshopTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.data = Path(self.directory.name) / "sample.txt"
        self.data.write_text("2 2 demo\n2 3\n4 1\n", encoding="utf-8")
        self.problem = PFSProblem(self.data)
        self.solution = Solution(2)
        self.solution.sol = np.array([0, 1])

    def test_hand_calculated_schedules(self):
        for order, expected in zip(permutations(range(2)), (7, 9)):
            self.solution.sol = np.array(order, dtype=np.int32)
            self.assertEqual(self.problem.evaluate(self.solution), expected)
            self.assertEqual(self.problem._evaluate_python(order), expected)

    def test_schedule_rows_and_no_overwrite(self):
        destination = self.data.parent / "nested" / "schedule.csv"
        self.assertEqual(self.problem.write_schedule(self.solution, destination), 7)
        original = destination.read_text(encoding="utf-8")
        self.assertEqual(original.splitlines(), [
            "position,job,machine,start,duration,finish", "1,0,0,0,2,2",
            "1,0,1,2,4,6", "2,1,0,2,3,5", "2,1,1,6,1,7",
        ])
        with self.assertRaises(FileExistsError):
            self.problem.write_schedule(self.solution, destination)
        self.assertEqual(destination.read_text(encoding="utf-8"), original)

        self.solution.sol = np.array([0, 0])
        invalid = self.data.parent / "invalid.csv"
        with self.assertRaises(ValueError):
            self.problem.write_schedule(self.solution, invalid)
        self.assertFalse(invalid.exists())

    def test_both_cli_timelines_match_best_permutation_and_earliest_starts(self):
        path = ROOT / "data" / "tai20_5_1.txt"
        machine_times = [list(map(int, line.split())) for line in
                         path.read_text().splitlines()[1:] if line.strip()]
        for script, args in [
            ("hw1.py", ["--temperature=4", "--alpha=0.5", "--seed=7"]),
            ("hw2.py", ["--population_size=6", "--num_iter=2", "-s=7",
                         "--init_sa_temperature=4", "--end_sa_temperature=4"]),
        ]:
            with self.subTest(script=script):
                destination = self.data.parent / "plans" / (script + ".csv")
                output = cli(script, "--times=2", f"--write_schedule={destination}", *args)
                match = re.search(r"Best solution (.+) has makespan (\d+)", output)
                order = list(map(int, match[1].split(", ")))
                self.assertEqual(sorted(order), list(range(20)))
                with destination.open(newline="", encoding="utf-8") as stream:
                    operations = list(csv.DictReader(stream))
                self.assertEqual(len(operations), 100)
                machine_ready = [0] * 5
                for position, job in enumerate(order, 1):
                    job_ready = 0
                    for machine, times in enumerate(machine_times):
                        row = operations[(position - 1) * 5 + machine]
                        start = max(machine_ready[machine], job_ready)
                        job_ready = machine_ready[machine] = start + times[job]
                        self.assertEqual({k: int(v) for k, v in row.items()}, {
                            "position": position, "job": job, "machine": machine,
                            "start": start, "duration": times[job], "finish": job_ready,
                        })
                self.assertEqual(machine_ready[-1], int(match[2]))

    def test_all_benchmark_tables(self):
        rng = np.random.default_rng(123)
        for path in (ROOT / "data").glob("*.txt"):
            problem = PFSProblem(path)
            for _ in range(10):
                solution = Solution(problem.sol_length)
                solution.sol = rng.permutation(problem.sol_length)
                self.assertEqual(problem.evaluate(solution),
                                 problem._evaluate_python(solution.sol), path)

    def test_bad_data_and_permutations(self):
        for bad in ([0], [-1, 0], [0, 2], [0, 0], [0.0, 1.0]):
            self.solution.sol = np.array(bad)
            with self.assertRaises(ValueError):
                self.problem.evaluate(self.solution)
        for data in ("2 1\n3\n", "1 1\n-1\n", "1 0\n", "1 2\n2\n"):
            self.data.write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                PFSProblem(self.data)

    def test_annealing_remembers_best_after_an_uphill_move(self):
        sa = SimulatedAnnealing(2, 1, 0.5, 1)
        with patch("numpy.random.rand", return_value=0):
            best, epochs, ffe, record = sa.search(self.problem, init_sol=self.solution)
        self.assertEqual(record["per_ffe"], [7, 9])
        self.assertEqual((best.makespan, epochs, ffe), (7, 1, 2))
        self.assertEqual(self.problem.evaluate(best), 7)

    def test_history_is_optional_without_affecting_ffe_or_winner(self):
        def solve(record):
            np.random.seed(71)
            return SimulatedAnnealing(9, 3, .5, 1, record_history=record).search(self.problem)

        best, epochs, ffe, history = solve(True)
        winner, steps, count, disabled = solve(False)
        np.testing.assert_array_equal(best.sol, winner.sol)
        self.assertEqual((best.makespan, epochs, ffe), (winner.makespan, steps, count))
        self.assertEqual(len(history["per_ffe"]), count)
        self.assertEqual(count, 1 + 3 * epochs)
        self.assertFalse(any(disabled.values()))

    def test_unchanged_survivors_are_not_rescored(self):
        ma = MemeticAlgorithm(p_size=6, init_k=2, offspring_m=2,
                              init_ls_ratio=0, end_ls_ratio=0)
        with patch.object(self.problem, "evaluate", wraps=self.problem.evaluate) as evaluate, \
                patch("MemeticAlgorithm.tqdm", lambda population: population):
            pop, scores, _ = ma.search(self.problem, num_iter=3)
        self.assertEqual(evaluate.call_count, 6 * 2 + 3 * 12)
        self.assertEqual(scores[-1], pop[0].makespan)
        self.assertEqual([p.makespan for p in pop], sorted(self.problem.evaluate(p) for p in pop))

    def test_reject_nonterminating_schedules(self):
        for args in [(2, 1, 1, 1), (2, 1, .5, 0), (2, 0, .5, 1)]:
            with self.assertRaises(ValueError):
                SimulatedAnnealing(*args)

        self.solution.sol = np.array([1, 0])
        with self.assertRaisesRegex(ValueError, "Cooling stalled"):
            SimulatedAnnealing(1e-323, 1, .99, 5e-324).search(
                self.problem, init_sol=self.solution
            )

    def test_cli_seed_and_nested_log_directory(self):
        logs = Path(self.directory.name) / "nested" / "logs"
        args = ("hw1.py", "--seed=7", "--temperature=4", "--alpha=0.5",
                "--times=2", f"--log_dir={logs}")
        first = cli(*args)
        self.assertEqual(first, cli(*args))
        files = list(logs.glob("*.txt"))
        self.assertEqual(len(files), 2)
        contents = files[0].read_text(encoding="utf-8")
        self.assertEqual(contents.count("[Experiment"), 2)
        self.assertIn("Average ffe 3.0", contents)
        for line in first.splitlines()[:4]:
            self.assertIn(line, contents)

    def test_memetic_cli_no_cooling_and_one_job(self):
        self.data.write_text("1 2 demo\n3\n4\n", encoding="utf-8")
        output = cli("hw2.py", f"--data_dir={self.data}", "--seed=7", "--times=1",
                     "--population_size=4", "--init_k=1", "--num_iter=2",
                     "--init_sa_ratio=1", "--end_sa_ratio=1",
                     "--init_sa_temperature=1", "--end_sa_temperature=1")
        self.assertIn("Best solution 0 has makespan 7", output)
        self.assertIn("experiment: [7, 7]", output)

    def test_search_validates_ranges_and_loads_once(self):
        for flags in [{"min_epoch_len": 0}, {"max_stopcriterion": 1}, {"times": 1.5},
                      {"max_temperature": 100}, {"max_alpha": 1.01}]:
            with self.assertRaises(ValueError):
                search.search(search_times=1, data_dir=self.data, **flags)
        with patch("search.PFSProblem", wraps=PFSProblem) as load, \
                patch("search.tqdm", lambda items: items), patch("builtins.print"):
            search.search(search_times=4, data_dir=self.data, times=1, seed=7,
                          min_alpha=.5, max_alpha=.5)
        load.assert_called_once_with(self.data)

    def test_trial_csv_matches_selected_settings_and_rejects_overwrite(self):
        path = self.data.parent / "results" / "trials.csv"
        args = ("search.py", "-t=2", "--seed=7", "--search_times=4", "--metric=avg",
                "--min_temperature=3", "--max_temperature=7", f"--write_trials={path}")
        output = cli(*args)
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["trial"] for r in rows], ["1", "2", "3", "4"])
        for row in rows:
            self.assertEqual(float(row["avg"]), (int(row["best"]) + int(row["worst"])) / 2)
        winner = min(rows, key=lambda row: float(row["avg"]))
        self.assertIn("Best avg makespan: " + winner["avg"], output)
        for key in ("epoch_len", "alpha", "stopcriterion", "temperature"):
            self.assertIn(f"{key}={winner[key]}", output)
        before = path.read_bytes()
        with self.assertRaises(subprocess.CalledProcessError):
            cli(*args)
        self.assertEqual(path.read_bytes(), before)

    def test_parameter_search_cli(self):
        args = ("search.py", "--times=1", "--search_times=2", "--seed=3",
                "--min_temperature=3", "--max_temperature=5", "--metric=worst")
        output = cli(*args)
        self.assertIn("Best worst makespan:", output)
        self.assertIn("epoch_len=", output)
        self.assertEqual(output, cli(*args))


if __name__ == "__main__":
    unittest.main()
