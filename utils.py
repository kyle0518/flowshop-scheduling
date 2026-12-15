import ctypes
from pathlib import Path

import numpy as np


class PFSProblem:
    """Machine-major processing times and a zero-based permutation objective."""

    def __init__(self, input_dir, lib_dir=None):
        with open(input_dir, encoding="utf-8-sig") as source:
            header = source.readline().split()
            if len(header) < 2:
                raise ValueError("Expected 'jobs machines [name]' on the first line")
            self.num_jobs, self.num_machines = map(int, header[:2])
            rows = [list(map(int, line.split())) for line in source if line.strip()]

        if (self.num_jobs < 1 or self.num_machines < 1
                or len(rows) != self.num_machines
                or any(len(row) != self.num_jobs for row in rows)):
            raise ValueError("Expected one row per machine and one time per job")
        if any(value < 0 for row in rows for value in row):
            raise ValueError("Processing times must be non-negative")
        if sum(map(sum, rows)) > np.iinfo(np.int64).max:
            raise ValueError("Total processing time exceeds the int64 limit")

        self.mj_table = np.asarray(rows, dtype=np.int64, order="C")
        self._times_by_job = tuple(zip(*rows))
        self._jobs = set(range(self.num_jobs))
        # Never execute the historical, platform-specific binary from the repo.
        # Only a locally built library or an explicitly supplied path is used.
        self.lib = None
        library = Path(__file__).resolve().parent / "lib" / "evaluate_local.so"
        if lib_dir is not None or library.is_file():
            self.lib = ctypes.CDLL(str(lib_dir if lib_dir is not None else library))
            self.lib.evaluate.restype = ctypes.c_int64
            self.lib.evaluate.argtypes = [
                np.ctypeslib.ndpointer(dtype=np.int64, ndim=1, flags="C_CONTIGUOUS"),
                np.ctypeslib.ndpointer(dtype=np.uintp, ndim=1, flags="C_CONTIGUOUS"),
                ctypes.c_int64,
                ctypes.c_int64,
            ]
            self._row_ptrs = np.array(
                [row.ctypes.data for row in self.mj_table], dtype=np.uintp
            )

    @property
    def sol_length(self):
        return self.num_jobs

    def evaluate(self, sol):
        """Return the completion time of the last job on the last machine."""
        order = np.asarray(sol.sol)
        if (order.shape != (self.num_jobs,) or order.dtype.kind not in "iu"
                or set(order.tolist()) != self._jobs):
            raise ValueError("Solution must be a permutation of all zero-based job IDs")
        if self.lib is not None:
            makespan = self.lib.evaluate(
                np.ascontiguousarray(order, dtype=np.int64), self._row_ptrs,
                self.num_machines, self.num_jobs,
            )
            if makespan < 0:
                raise MemoryError("Cannot allocate machine finish times")
            return makespan
        return self._evaluate_python(order)

    def _evaluate_python(self, order):
        finish = [0] * self.num_machines
        for job in order:
            previous = 0
            for machine, duration in enumerate(self._times_by_job[job]):
                previous = max(previous, finish[machine]) + duration
                finish[machine] = previous
        return finish[-1]


class Solution:
    def __init__(self, length=20, init_sol=None):
        if init_sol is not None:
            self.sol = init_sol.sol.copy()
        else:
            self.sol = np.random.permutation(length)

    def __repr__(self):
        return ", ".join(map(lambda x: str(x), self.sol.tolist()))

    def __getitem__(self, key):
        return self.sol[key]

    def __setitem__(self, key, value):
        self.sol[key] = value

    def swap_neighborhood(self, i, j):
        """
        Return a new solution obtained by swap two elements
        """
        new_sol = Solution(init_sol=self)

        new_sol[i] = self[j]
        new_sol[j] = self[i]

        return new_sol

    @property
    def sol(self):
        return self._sol

    @sol.setter
    def sol(self, sol):
        self._sol = sol

    @property
    def makespan(self):
        return self._makespan

    @makespan.setter
    def makespan(self, makespan):
        self._makespan = makespan
