import fire
import numpy as np
from tqdm.auto import tqdm

from hw1 import run_trials
from SimulatedAnnealing import SimulatedAnnealing
from utils import PFSProblem, csv_output, positive_int


def search(
    data_dir: str = "data/tai20_5_1.txt",
    min_epoch_len=1,
    max_epoch_len=11,
    min_alpha=0.8,
    max_alpha=0.99,
    min_stopcriterion=1,
    max_stopcriterion=2,
    min_temperature=100,
    max_temperature=10000,
    times=20,
    search_times=10000,
    metric="avg",
    seed=None,
    write_trials=None,
):
    if metric not in ("best", "avg", "worst"):
        raise ValueError("metric must be best, avg or worst")
    positive_int(search_times, "search_times")
    positive_int(times, "times")
    for name, low, high in (
        ("epoch_len", min_epoch_len, max_epoch_len),
        ("stopcriterion", min_stopcriterion, max_stopcriterion),
        ("temperature", min_temperature, max_temperature),
    ):
        positive_int(low, f"min_{name}")
        positive_int(high, f"max_{name}")
        if high <= low:
            raise ValueError(f"max_{name} must exceed min_{name}")
    if not (0 < min_alpha <= max_alpha <= 1 and min_alpha < 1):
        raise ValueError("Require 0 < min_alpha <= max_alpha <= 1 and min_alpha < 1")
    if seed is not None:
        np.random.seed(seed)

    problem = PFSProblem(data_dir)
    best_performance = np.inf
    header = ("trial", "epoch_len", "alpha", "stopcriterion", "temperature",
              "best", "avg", "worst")
    with csv_output(write_trials, header) as emit:
        for i in tqdm(range(search_times)):
            param = {
                "epoch_len": np.random.randint(min_epoch_len, max_epoch_len),
                "alpha": min_alpha + np.random.rand() * (max_alpha - min_alpha),
                "stopcriterion": np.random.randint(min_stopcriterion, max_stopcriterion),
                "temperature": np.random.randint(min_temperature, max_temperature),
            }
            if min_alpha < max_alpha and param["alpha"] == max_alpha:
                # Interpolation can round up, especially when the upper bound is 1.
                param["alpha"] = float(np.nextafter(max_alpha, min_alpha))
            sa = SimulatedAnnealing(**param, record_history=False)
            best, avg, worst = run_trials(problem, sa, times).scores
            if emit is not None:
                emit((i + 1, *param.values(), best, avg, worst))
            score = {"best": best, "avg": avg, "worst": worst}[metric]
            if score < best_performance:
                best_performance = score
                best_param = param

    print(f"Best {metric} makespan: {best_performance}")
    print(
        f"""The best setting is
    epoch_len={best_param['epoch_len']},
    alpha={best_param['alpha']},
    stopcriterion={best_param['stopcriterion']},
    temperature={best_param['temperature']}"""
    )


if __name__ == "__main__":
    fire.Fire(search)
