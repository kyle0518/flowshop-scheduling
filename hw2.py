import fire
import numpy as np
from typing import Union

from utils import PFSProblem, check_output, positive_int
from SimulatedAnnealing import SimulatedAnnealing
from MemeticAlgorithm import MemeticAlgorithm


def main(
    data_dir: str = "data/tai20_5_1.txt",
    init_sa_temperature: Union[float, int] = 5000,
    init_sa_epoch_len: int = 10,
    init_sa_alpha: float = 0.98,
    init_sa_ratio: float = 0.2,
    population_size: int = 20,
    init_k: int = 5,
    tournament_k: int = 2,
    offspring_m: int = 2,
    crossover_prob: float = 0.8,
    mutate_prob: float = 0.2,
    end_sa_temperature: Union[float, int] = 5000,
    end_sa_epoch_len: int = 10,
    end_sa_alpha: float = 0.98,
    end_sa_ratio: float = 0.2,
    num_iter: int = 10,
    times: int = 20,
    verbose: bool = False,
    seed: Union[int, None] = None,
    write_schedule: Union[str, None] = None,
):
    positive_int(times, "times")
    check_output(write_schedule)
    if seed is not None:
        np.random.seed(seed)
    p = PFSProblem(data_dir)
    init_sa = SimulatedAnnealing(
        init_sa_temperature, init_sa_epoch_len, init_sa_alpha, 1, record_history=False
    )
    end_sa = SimulatedAnnealing(
        end_sa_temperature, end_sa_epoch_len, end_sa_alpha, 1, record_history=False
    )
    ma = MemeticAlgorithm(
        p_size=population_size,
        init_k=init_k,
        init_ls=init_sa,
        init_ls_ratio=init_sa_ratio,
        tournament_k=tournament_k,
        offspring_m=offspring_m,
        crossover_prob=crossover_prob,
        mutate_prob=mutate_prob,
        end_ls=end_sa,
        end_ls_ratio=end_sa_ratio,
    )

    best = np.inf
    best_sol = None
    worst = -np.inf
    worst_sol = None
    makespan_record = []
    diversity_record = []

    for i in range(times):

        print(f"[Experiment {i + 1}]")
        results, ma_makespan_record, ma_diversity_record = ma.search(
            p, num_iter=num_iter, verbose=verbose
        )

        print(f"Best makespan evolution in this experiment: {ma_makespan_record}")
        print(f"Diversity evolution in this experiment: {ma_diversity_record}\n")

        diversity_record.append(results.diversity)
        makespan_record.append(results[0].makespan)
        if results[0].makespan < best:
            best = results[0].makespan
            best_sol = results[0]
        if results[0].makespan > worst:
            worst = results[0].makespan
            worst_sol = results[0]

    if write_schedule is not None:
        p.write_schedule(best_sol, write_schedule)
    mean = np.mean(makespan_record)
    std = np.std(makespan_record)

    print(f"\n\nBest solution {best_sol} has makespan {best}")
    print(f"Worst solution {worst_sol} has makespan {worst}")
    print(f"{best} / {mean}±{std} / {worst}\n")
    print(f"Makespan record: {makespan_record}")
    print(f"Diversity record: {diversity_record}")


if __name__ == "__main__":
    fire.Fire(main)
