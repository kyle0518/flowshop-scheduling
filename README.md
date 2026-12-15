# Permutation flowshop scheduling

Find a job order that finishes as early as possible on a series of machines.
Compare simulated annealing (SA) and a memetic algorithm (MA), or sample SA
settings and rank them by their best, mean or worst run. Export a CSV
timeline to see when each machine is busy and when jobs wait. Nine benchmark
instances are included. These are heuristics: a low makespan is not a proof
of optimality.

This project started as assignments for **Meta-heuristics and Problem
Solving**, NTNU, spring 2024. The original coursework entry points
`hw1.py` and `hw2.py` are preserved.

[SA flags and sample log](docs/CLI.md#simulated-annealing) ·
[MA parameters and output](docs/CLI.md#memetic-algorithm) ·
[Random search ranges and metrics](docs/CLI.md#random-search) ·
[CSV formats](docs/CLI.md#csv-exports)

## Run a first experiment

Use Python 3.10+ (tested with 3.12). No compiler or GPU is needed. From a
checkout of this repository, run:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python hw1.py --data_dir=data/tai20_5_1.txt --times=2 --seed=7 --log_dir=logs
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`
in PowerShell. Run the commands from the project root so the default input
path resolves. The log directory is created automatically.

The last line reports **[best, average, worst]** across runs. For example,
the command above produced `[1318, 1328.5, 1339]` with 689 evaluations per
run in the test environment. The log includes both permutations, parameters
and seed. Use the same seed **and package versions** to reproduce a run.

## Understand the input and score

A file starts with `jobs machines [name]`, followed by one row per machine
and one non-negative processing time per job. Jobs use zero-based IDs. For
example:

```text
2 2 demo
2 3
4 1
```

For order `0, 1`, machine 1 finishes the jobs at 2 and 5. Machine 2 finishes
them at 6 and 7: job 1 must wait for job 0 to leave that machine. The
makespan is **7**, compared with **9** for order `1, 0`. Every machine uses
the same permutation. Each job starts as soon as the job and machine are
both free.

## Inspect a schedule

```sh
python hw1.py --times=2 --seed=7 --write_schedule=logs/sa.csv
```

This saves the **best run** as 100 operations (20 jobs × 5 machines), not
just a score. Its first two operations and last operation are:

```csv
position,job,machine,start,duration,finish
1,14,0,0,12,12
1,14,1,12,47,59
20,19,4,1290,28,1318
```

Job 14 starts on machine 0 at time 0 and moves to machine 1 at time 12.
Job 19 finishes on the last machine at **1318**, matching the printed best
makespan. The same flag works with MA. CSV exports create missing parent
directories and refuse to overwrite files; use a new name on the next run.

## Compare algorithms

All commands accept `--data_dir`, `--times` and `--seed`. Try these short
runs before increasing the search budget:

```sh
python hw2.py --times=1 --seed=7 --population_size=6 --num_iter=2 --init_sa_temperature=4 --end_sa_temperature=4
python search.py --times=1 --search_times=3 --seed=7 --write_trials=logs/trials.csv
```

| Command | What to vary | What to read |
| --- | --- | --- |
| `hw1.py` | `--temperature`, `--stopcriterion`, `--alpha`, `--epoch_len` | Best visited order, not just the final accepted order. FFE counts the initial evaluation and one per proposed swap. |
| `hw2.py` | `--population_size`, `--num_iter`, `--init_k`, `--tournament_k`, `--offspring_m` | Best makespan after each generation and the number of distinct makespans (not distinct permutations). |
| `search.py` | `--search_times`, `--metric=best\|avg\|worst` | Lowest selected metric and its SA settings. `--write_trials` keeps all configurations for comparison. The default 10,000 configurations can take a long time. |

SA multiplies the temperature by `alpha` after each epoch. Use positive
temperatures, `0 < alpha < 1` and at least one swap per epoch. MA combines
tournament selection, order crossover and insertion mutation with SA at
initialization and after selection. Its `--init_sa_*` and `--end_sa_*`
options set each phase's temperature, epoch length, cooling factor and
fraction of the population searched. For random search, use matching
`--min_*` and `--max_*` bounds for the four SA settings (upper bounds are
exclusive). See the [complete CLI reference](docs/CLI.md) for defaults, examples and how to read each output.

## Verify the evaluator

```sh
python -m unittest -v
# Optional on Linux: compile the local C evaluator and cross-check it.
make -C lib
python -m unittest -v
```

The tests cover the hand-calculated example, all nine inputs, invalid data,
an accepted uphill move, seeded CLI output, logging, schedule constraints,
parameter search and objective-call counts.
The default evaluator is Python. When `lib/evaluate_local.so` exists the
solver uses it instead; remove that local build to switch back. The legacy
`lib/evaluate.so` is not loaded by default.

To measure solver overhead without a compiler, run `python benchmark.py`
**before** building the C library. See the [workloads and example
measurements](docs/CLI.md#measuring-solver-overhead) for what the timing
includes and how to compare revisions.

## Contributing

For a change to the objective or a search operator, include a small
reproducible case, the seed and an assertion about the resulting score or
permutation. Report timing comparisons with equal instance and search
budgets, not only the best run.
