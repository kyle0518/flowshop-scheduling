from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Union

import fire
import numpy as np
from tqdm.auto import tqdm

from utils import PFSProblem, Solution, check_output, positive_int
from SimulatedAnnealing import SimulatedAnnealing


class TrialSummary(NamedTuple):
    best: Solution
    avg: float
    worst: Solution
    mean_ffe: float
    logs: list[str]

    @property
    def scores(self):
        return self.best.makespan, self.avg, self.worst.makespan


def run_trials(problem, sa, times, *, progress=False, verbose=False, keep_logs=False):
    """Repeat SA on one loaded instance without resetting the caller's RNG."""
    positive_int(times, "times")
    best = worst = None
    total = total_ffe = 0
    logs = []

    for i in (tqdm(range(times)) if progress else range(times)):
        solution, epochs, ffe, _ = sa.search(problem, verbose=verbose)
        total += solution.makespan
        total_ffe += ffe
        if best is None or solution.makespan < best.makespan:
            best = solution
        if worst is None or solution.makespan > worst.makespan:
            worst = solution
        if verbose or keep_logs:
            line = (f"[Experiment {i + 1}] {solution}; epochs={epochs}; "
                    f"ffe={ffe}; makespan={solution.makespan}")
            if keep_logs:
                logs.append(line)
            if verbose:
                print(line)

    return TrialSummary(best, total / times, worst, total_ffe / times, logs)


def main(
    data_dir: str = "data/tai20_5_1.txt",
    epoch_len: int = 1,
    alpha: float = 0.99,
    stopcriterion: Union[float, int] = 1,
    temperature: Union[float, int] = 1000,
    times: int = 20,
    log_dir: Union[str, None] = None,
    verbose: bool = False,
    run_search: bool = False,
    seed: Union[int, None] = None,
    write_schedule: Union[str, None] = None,
):
    check_output(write_schedule)
    if seed is not None:
        np.random.seed(seed)
    problem = PFSProblem(data_dir)
    sa = SimulatedAnnealing(
        temperature, epoch_len, alpha, stopcriterion, record_history=False
    )
    result = run_trials(problem, sa, times, progress=not run_search, verbose=verbose,
                        keep_logs=log_dir is not None)
    if write_schedule is not None:
        problem.write_schedule(result.best, write_schedule)
    best, avg, worst = result.scores
    summary = [
        f"Best solution {result.best} has makespan {best}",
        f"Worst solution {result.worst} has makespan {worst}",
        f"Average makespan {avg}",
        f"Average ffe {result.mean_ffe}",
    ]
    if not run_search:
        print("\n".join(summary))
    if log_dir is not None:
        directory = Path(log_dir)
        directory.mkdir(parents=True, exist_ok=True)
        output = directory / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}.txt"
        with output.open("x", encoding="utf-8") as log:
            print(f"data={data_dir}; seed={seed}; temperature={temperature}; "
                  f"stopcriterion={stopcriterion}; alpha={alpha}; epoch_len={epoch_len}",
                  *result.logs, *summary, sep="\n", file=log)

    return result.scores


if __name__ == "__main__":
    fire.Fire(main)
