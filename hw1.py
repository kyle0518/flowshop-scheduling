from datetime import datetime
from pathlib import Path
from typing import Union

import fire
import numpy as np
from tqdm.auto import tqdm

from utils import PFSProblem
from SimulatedAnnealing import SimulatedAnnealing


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
):
    if times < 1:
        raise ValueError("times must be positive")
    if seed is not None:
        np.random.seed(seed)
    problem = PFSProblem(data_dir)
    sa = SimulatedAnnealing(temperature, epoch_len, alpha, stopcriterion)
    solutions, ffes, logs = [], [], []

    for i in (range(times) if run_search else tqdm(range(times))):
        solution, epochs, ffe, _ = sa.search(problem, verbose=verbose)
        solutions.append(solution)
        ffes.append(ffe)
        if verbose or log_dir is not None:
            line = (f"[Experiment {i + 1}] {solution}; epochs={epochs}; "
                    f"ffe={ffe}; makespan={solution.makespan}")
            logs.append(line)
            if verbose:
                print(line)

    best = min(solutions, key=lambda s: s.makespan)
    worst = max(solutions, key=lambda s: s.makespan)
    avg = sum(s.makespan for s in solutions) / times
    summary = [
        f"Best solution {best} has makespan {best.makespan}",
        f"Worst solution {worst} has makespan {worst.makespan}",
        f"Average makespan {avg}",
        f"Average ffe {sum(ffes) / times}",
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
                  *logs, *summary, sep="\n", file=log)

    return best.makespan, avg, worst.makespan


if __name__ == "__main__":
    fire.Fire(main)
