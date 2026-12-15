# Permutation flowshop scheduling

**[Live Demo →](https://kyle0518.github.io/flowshop-scheduling/)** · Solve a sample, compare job orders, and download the schedule.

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

## Try the browser demo locally

Inspect a machine-by-machine Gantt chart, compare schedules on the same
time axis, and download the operations as CSV. The page starts with
**Print studio**, an original synthetic 10-job, 4-machine instance. The
default seed **7**, **4,000 swaps** and starting temperature **24** produce
a makespan of **168**. The original order takes **213**, and NEH takes **172**.

1. Use **Result**, **NEH**, and **Original** above the chart to switch schedules.
2. Click a job chip (or Tab to it and press Space) to follow it through every
   machine. Click a bar to inspect one operation, or open **Read operation table**.
   On a phone, swipe horizontally within the chart.
3. Choose **Repair bench** and **Exact enumeration**, then **Solve schedule**.
   Its optimum is **38** after checking 5! = 120 permutations. To try your
   own data, choose **Custom grid**: one row per machine, one integer time
   per job. Enter spaces or commas between times.
4. **Download CSV** exports the displayed schedule. Job and machine labels
   in the app start at 1; CSV job and machine IDs use the same zero-based
   numbering and columns as the Python export.

Build with Node.js 22+ and serve with Python 3 (or another static HTTP
server). No npm installation, API key, or Python solver is required to play.

```sh
node build-pages.mjs
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open [the local demo](http://127.0.0.1:8000/). The Web Worker requires
HTTP, so don't open the HTML file directly. Use a fresh output directory
when rebuilding: `node build-pages.mjs preview`. The builder packages just
five browser files, including the two synthetic examples coded in the
solver. No benchmark datasets, logs, native binaries or external services.

| Demo setting | Meaning and limits |
| --- | --- |
| Processing grid | 1–16 jobs × 1–8 machines; integer durations 0–999. |
| NEH | In decreasing order of total processing time, insert each job at the position with lowest partial makespan. Ties are deterministic. |
| Simulated annealing | Begin at NEH, propose two-position swaps, and keep the best visited order. Temperature cools geometrically to 1% of its initial value. |
| Seed, swaps, temperature | Unsigned 32-bit seed, 1–40,000 swaps, initial temperature 0.1–5,000. SA evaluations count the initial order plus proposed swaps, separately from the NEH baseline. |
| Exact enumeration | Available only up to 8 jobs (at most 40,320 complete orders). |
| Lower bound | Maximum total processing time of any machine or any individual job. A schedule that attains this bound is optimal; other heuristic results are not certified. |

The demo and CLI use the same earliest-start recurrence and CSV format,
verified for the same job orders. The browser uses a different random
generator, initialization and cooling schedule; the same seed does not
mean the same search as `hw1.py`. Web inputs stay in the open tab.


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

### Verify or publish the demo

```sh
node --test tests/demo.test.mjs
python tests/check_demo_parity.py
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/demo_browser.py  # build dist/ first
```

Node tests check bounds, exactness, reproducibility, and the static
allowlist. The parity suite compares makespan and every CSV byte for 210
browser-generated schedules on 25 original or generated small inputs with
the Python evaluator. Chromium tests the packaged app under a subpath at
desktop and mobile sizes. Use `CHROMIUM_PATH` with an existing Chromium.

For a release, set **Settings → Pages → Source** to **GitHub Actions**,
then manually run [Verify and publish Flow Shop demo](.github/workflows/pages.yml)
on `main`. The build uses read-only repository permissions and deploys only
`dist/` after the complete suite passes. Regular pushes do not deploy.


## Contributing

For a change to the objective or a search operator, include a small
reproducible case, the seed and an assertion about the resulting score or
permutation. Report timing comparisons with equal instance and search
budgets, not only the best run.
