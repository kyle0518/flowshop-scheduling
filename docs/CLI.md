# Command-line reference

[Installation and input format](../README.md) · [Simulated annealing](#simulated-annealing) · [Memetic algorithm](#memetic-algorithm) · [Random search](#random-search)

Run these examples from the repository root after installing the Python
dependencies. The examples show excerpts from actual runs with Python
3.12, NumPy 2.3.5 and seed 7. Progress bars go to stderr. Timings and
results may differ across environments.

## Shared flags

| Flag | Default | Meaning |
| --- | --- | --- |
| `--data_dir` | `data/tai20_5_1.txt` | Path to a **file**, not a directory. The included inputs use 20, 50 or 100 jobs and 5, 10 or 20 machines. |
| `--times` | `20` | Positive number of independent runs. For random search this applies **per configuration**. |
| `--seed` | `None` | Integer seed from 0 through 4,294,967,295. Sets NumPy's random stream once at the start, not once per repeat. |

For the complete list of long names and available short aliases, run
`python hw1.py --help`, `python hw2.py --help` or `python search.py --help`.
The examples use long names because short aliases differ by command.

## Simulated annealing

```sh
python hw1.py --data_dir=data/tai20_5_1.txt --times=2 --seed=7 --log_dir=logs
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--temperature` | `1000` | Positive initial temperature. Higher values make uphill swaps more likely. |
| `--stopcriterion` | `1` | Positive threshold. Stop at or below this temperature. If already reached, return the initial permutation. |
| `--epoch_len` | `1` | Positive number of candidate swaps per temperature. |
| `--alpha` | `0.99` | Cooling multiplier strictly between 0 and 1. Values closer to 1 use more evaluations. |
| `--log_dir` | `None` | Optional output directory. Each invocation writes a new timestamped text file with settings, per-run results and the summary. |
| `--verbose` | `False` | Print each epoch, accepted/current score and best score, plus final run details. |
| `--run_search` | `False` | Suppress progress and the human-readable summary for programmatic search. The returned tuple is unchanged. |

Expected excerpt:

```text
Average makespan 1328.5
Average ffe 689.0
[1318, 1328.5, 1339]
```

The final line is `[best, mean, worst]` across the two runs. The best and
worst lines above the excerpt also show their permutations. FFE includes
the initial evaluation and every proposed swap, including rejected ones.
This example cools for 688 epochs, so each run uses 689 evaluations.

## Memetic algorithm

```sh
python hw2.py --times=1 --seed=7 --population_size=6 --num_iter=2 \
  --init_sa_temperature=4 --end_sa_temperature=4
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--population_size` | `20` | Number of survivors per generation, at least 2. |
| `--init_k` | `5` | Sample this many random candidates per population slot, then keep the best population. Positive integer. |
| `--tournament_k` | `2` | Number of parents sampled without replacement for one tournament. Between 1 and the population size. |
| `--offspring_m` | `2` | Positive multiplier. Each generation produces two children per mating, with `floor(population_size / 2) × offspring_m` matings. |
| `--crossover_prob` | `0.8` | Probability of order crossover per mating. |
| `--mutate_prob` | `0.2` | Probability of an insertion mutation per child. |
| `--init_sa_temperature` | `5000` | Initial temperature for local search during initialization. |
| `--init_sa_epoch_len` | `10` | Swaps per temperature during initialization. |
| `--init_sa_alpha` | `0.98` | Cooling multiplier during initialization. |
| `--init_sa_ratio` | `0.2` | Fraction of randomly selected survivors given initial SA and, for three or more jobs, a three-way mutation. |
| `--end_sa_temperature` | `5000` | Initial temperature for local search at the end of each generation. |
| `--end_sa_epoch_len` | `10` | Swaps per temperature for end-of-generation SA. |
| `--end_sa_alpha` | `0.98` | Cooling multiplier for end-of-generation SA. |
| `--end_sa_ratio` | `0.2` | Fraction of the worst survivors given end-of-generation SA. |
| `--num_iter` | `10` | Positive number of generations per run. |
| `--verbose` | `False` | Print intermediate populations, offspring and mutations. |

Both SA phases use stopping temperature 1 and the SA constraints above.
Probabilities and ratios lie in [0, 1]. The number of local searches is
rounded down; for example six individuals at ratio 0.2 means one search.

Expected excerpts:

```text
Best makespan evolution in this experiment: [1339, 1297]
Diversity evolution in this experiment: [4, 3]
```

```text
1297 / 1297.0±0.0 / 1297
```

The first two lists show each generation after local search. Diversity
counts distinct makespans, not permutations. The final line means
`best / mean ± population standard deviation / worst` across run winners.
With a single run the standard deviation is zero. The final record lists
keep one score and diversity value per run.

## Random search

```sh
python search.py --times=1 --search_times=3 --seed=7
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `--min_epoch_len` / `--max_epoch_len` | `1` / `11` | Integer swaps per epoch, 1 through 10. |
| `--min_alpha` / `--max_alpha` | `0.8` / `0.99` | Continuous cooling multiplier range. |
| `--min_stopcriterion` / `--max_stopcriterion` | `1` / `2` | Integer cutoff range. With these defaults only 1 is sampled. |
| `--min_temperature` / `--max_temperature` | `100` / `10000` | Integer starting temperature range. |
| `--search_times` | `10000` | Number of configurations to sample. Start small: the defaults run SA 200,000 times. |
| `--metric` | `avg` | Minimize a configuration's mean (`avg`), minimum (`best`) or maximum (`worst`) makespan across repeats. |

Use a lower bound below its upper bound; upper bounds are exclusive.
Choose ranges satisfying the SA constraints. The printed score and the
following four values describe the best sampled configuration, not a
guaranteed optimum:

```text
Best avg makespan: 1297.0
The best setting is
    epoch_len=5,
    alpha=0.9861051866793986,
    stopcriterion=1,
    temperature=7335
```

To evaluate those settings again, pass the four named values to
`hw1.py` with leading `--` and no commas. Random search uses the same
stream for parameter sampling and moves, so starting a fresh SA run
with the same integer seed will not recreate the search's internal state.
