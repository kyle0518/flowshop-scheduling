"""Compare solver overheads on fixed seeds without native code or CLI startup."""
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
from hashlib import sha256
from io import StringIO
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

import hw1
import hw2
import search
from utils import PFSProblem


def measure(label, run):
    timings = []
    outputs = []
    for _ in range(8):
        with redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()):
            started = perf_counter()
            run()
            timings.append(1000 * (perf_counter() - started))
        outputs.append(stdout.getvalue())
    if len(set(outputs)) != 1:
        raise RuntimeError(f"{label}: inconsistent output across repeats")

    # Count work separately so instrumentation doesn't affect the timings.
    with (patch.object(PFSProblem, "__init__", autospec=True,
                       side_effect=PFSProblem.__init__) as loads,
          patch.object(PFSProblem, "evaluate", autospec=True,
                       side_effect=PFSProblem.evaluate) as evaluations,
          redirect_stdout(StringIO()), redirect_stderr(StringIO())):
        run()
    digest = sha256(outputs[0].encode()).hexdigest()[:16]
    print(f"{label}: {median(timings[1:]):.3f} ms, {loads.call_count} load(s), "
          f"{evaluations.call_count} evaluations, stdout={digest}")


if __name__ == "__main__":
    if Path("lib/evaluate_local.so").exists():
        raise SystemExit("Use a checkout without lib/evaluate_local.so for this comparison.")
    large = "data/tai100_20_1.txt"
    measure("MA", partial(
        hw2.main, data_dir=large, population_size=20, init_k=3, num_iter=16,
        init_sa_ratio=0, end_sa_ratio=0, times=1, seed=7,
    ))
    measure("Search", partial(
        search.search, data_dir=large, min_epoch_len=1, max_epoch_len=2,
        min_alpha=.15, max_alpha=.35, min_temperature=2, max_temperature=3,
        times=1, search_times=100, seed=7,
    ))
    measure("SA", partial(hw1.main, data_dir="data/tai20_5_1.txt", times=2, seed=7))
