"""Run with python -m unittest -v, before and after make -C lib."""
from itertools import permutations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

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

    def test_reject_nonterminating_schedules(self):
        for args in [(2, 1, 1, 1), (2, 1, .5, 0), (2, 0, .5, 1)]:
            with self.assertRaises(ValueError):
                SimulatedAnnealing(*args)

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

    def test_parameter_search_cli(self):
        args = ("search.py", "--times=1", "--search_times=2", "--seed=3",
                "--min_temperature=3", "--max_temperature=5", "--metric=worst")
        output = cli(*args)
        self.assertIn("Best worst makespan:", output)
        self.assertIn("epoch_len=", output)
        self.assertEqual(output, cli(*args))


if __name__ == "__main__":
    unittest.main()
