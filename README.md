# CS-251 Semester Project, Topic T10: Activity/Task Scheduling

Group members and owners of each area:

| Member | CMS ID | Owns |
|---|---|---|
| Abdul Wahab | 464018 | `model.py`, greedy, exhaustive, k-core greedy, k-core exhaustive, hand-checked and edge-case tests |
| Abubakar Amjad | 455037 | weighted DP, iterated DP, random cross-check tests, `run_algorithm.py` |
| Ahmad Hassan | 457627 | generators, `bench.py`, `plots.py`, `gateway.py`, `validate.py`, packaging |

Problem: choose non-conflicting jobs on one core (half-open intervals, so jobs that touch do not conflict) to maximise either the job count or the total weight. The case study books jobs on three cores and runs every accepted booking as its own Docker container.

## Setup

Python 3.12 or newer, Docker Engine (only for the case study), Linux.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Results in this archive were produced on Python 3.14.8 (see `data/environment.json`).

## Run the algorithms

```
.venv/bin/python src/run_algorithm.py --algorithm {greedy,dp,exhaustive,greedy-k,dp-iter,exhaustive-k} --input tests/inputs/clrs_11.csv [--cores 3] [--json]
```

Input CSV columns: `id,start,finish,weight` (an extra `priority` column is ignored). Output: algorithm, input size, count, total weight, chosen jobs (and cores), median time over 1 warm-up and 7 timed runs, peak memory.

`greedy`, `dp` and `exhaustive` are the three prescribed single-core algorithms (`exhaustive` refuses n > 25). `greedy-k`, `dp-iter` and `exhaustive-k` are the multi-core variants used in the case study (`exhaustive-k` refuses n > 20).

## Tests

```
.venv/bin/python -m pytest
```

Covers the CLRS 11-activity example, a 15-job hand-check set (`tests/inputs/fifteen_hand.md`), edge cases, 5000 random cross-checks of DP against exhaustive search and of greedy count against exhaustive search, counterexamples to other greedy rules, multi-core cross-checks, the validator, and (when Docker is available) a real container replay.

## Reproduce the experiments

Timed experiments refuse to write to `data/raw/` unless the machine is controlled. Set the controls first (AC power, then):

```
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
echo 1 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo
.venv/bin/python src/bench.py all
.venv/bin/python src/plots.py
```

`bench.py` pins itself to CPU 2, collects the garbage collector before each timed call and disables it during the call, and discards one warm-up run before seven timed runs. Inputs are generated outside the timed region from fixed seeds (`SEED = 20261202`).

| Experiment | Raw file in `data/raw/` | Content |
|---|---|---|
| E1 | `e1_runtime.csv` | greedy and DP time on four input families, n = 100 to 10^6 |
| E2 | `e2_exhaustive.csv` | exhaustive vs DP, n = 1 to 25, random and all-disjoint |
| E3 | `e3_value_gap.csv` | value lost by greedy against DP, four weight schemes, 10 seeds |
| E4 | `e4_sorting.csv` | sort and solve phases separately, sorted and shuffled input |
| E5 | `e5_memory.csv` | peak allocated bytes from `tracemalloc` |
| extra | `multicore_gap.csv` | iterated DP and greedy-k against k-core exhaustive search |
| extra | `contention_sweep.csv` | greedy-k vs iterated DP on generated days, contention 1x to 3x |

`bench.py <e1|e2|e3|e4|e5|mc|sweep> [--quick] [--uncontrolled]` runs one experiment. `--quick` and `--uncontrolled` write to `scratch/` only. `data/environment.json` records the machine, controls and settings of the run.

Tables and figures land in `results/tables` and `results/figures`.

## Case study

Bookings are minutes of a day. One minute is replayed as one second. Each accepted booking becomes a Docker container pinned to the hyperthread pair of its core, running a CPU burn that stops at the booked finish time. Core 0 is kept for the gateway.

```
docker build -t t10-task src/task
.venv/bin/python src/gateway.py run --bookings data/case_study/fifteen.csv --algorithm dp-iter --cores 3 --run-id my_run
.venv/bin/python src/validate.py --run my_run
.venv/bin/python src/plots.py
```

Algorithms for `--algorithm`: `greedy-k`, `dp-iter`, `exhaustive-k`. Bookings files: `data/case_study/fifteen.csv` (15 bookings) and `data/case_study/day_2x.csv` (a generated day at 2x contention, produced by `generate_day(SEED, 2.0)` with `SEED = 20261202` in `src/t10/generators.py`). `python src/gateway.py cleanup` removes any leftover containers. Each run writes `plan.csv`, `execution.csv`, `summary.json` and `validation.json` to `data/case_study/<run_id>/`.

The validator checks: the plan is feasible, every accepted booking ran exactly once on its planned CPU set, no rejected booking ran, per-core process intervals never overlap, every process stopped by its deadline (20 ms tolerance), and the executed value equals the planned value. It exits non-zero on any failure and reports the start-delay distribution.

## What the results show

- Greedy and DP both scale as `O(n log n)`. DP costs about 1.4–1.7× greedy at large sizes (noisy at small sizes, where fixed costs dominate).
- Exhaustive search doubles per added job (164 s at n = 25), which is why it is capped. DP is faster from n = 1; there is no crossover.
- Greedy's value gap depends on the weights, not on n: 0% with equal weights, about 18% random, about 33% when weight grows with length, exactly 50% on the constructed heavy-over-light case. It is not a worst-case bound: adversarial weights can cost greedy almost everything.
- Sorting is 85% of greedy's time at n = 10⁶, and peak memory is linear at 96 bytes per job.
- On three cores, iterated DP is a heuristic, not an exact method: it missed the optimum in about 11% of 400 small instances (worst 14%), while k-core greedy matched the count optimum in all 400.
- In the case study, greedy serves more bookings (141 vs 64 on the day) while DP earns more value (8,032 vs 2,859). The split holds at every contention level from 1× to 3×.

## Code map

```
src/t10/model.py        Job, Schedule, CSV io, is_feasible (shared by tests and validator)
src/t10/single.py       greedy, dp, exhaustive; sort_jobs and *_solve_sorted expose the two phases timed in E4
src/t10/multi.py        greedy_k, iterated_dp, exhaustive_k
src/t10/generators.py   seeded input families, weight schemes, heavy-over-light, day and 15-booking generators
src/t10/timing.py       perf_counter_ns measurement with GC control, tracemalloc peak
src/t10/algorithms.py   name to function registry used by the CLI and the gateway
src/t10/env.py          machine and control state recorder
src/run_algorithm.py    command line program
src/bench.py            experiments and the control guard
src/plots.py            tables and figures from raw files and case-study runs
src/gateway.py          solves a bookings file, starts one container per accepted booking at its start time
src/validate.py         checks a finished replay
src/task/               Dockerfile and CPU-burn process for the task container
src/package.py          builds CS251_Project_<group>_T10.zip (pass --group wahab_ahmad_abubakar)
```

Algorithm notes and complexity bounds:

| Algorithm | Time | Space | Why, in this implementation |
|---|---|---|---|
| `greedy` | `O(n log n)` | `O(n)` | Timsort on `(finish, start, id)`, then one linear scan |
| `dp` | `O(n log n)` | `O(n)` | one `bisect_right` per job for `p(j)`, one fill pass, one traceback |
| `exhaustive` | `O(n · 2ⁿ)` | `O(n)` | every mask checked in one pass; refuses `n > 25` |
| `greedy_k` | `O(n log n + n k)` | `O(n + k)` | one sort, then a scan over `k` core end times per job |
| `iterated_dp` | `O(k n log n)` | `O(n)` | DP once per core on the remaining jobs |
| `exhaustive_k` | `O(n log n · 2ⁿ)` | `O(n)` | heap feasibility check per mask; refuses `n > 20` |

- Sorting uses `sorted` with key `(finish, start, id)`. Greedy scans once. DP finds `p(j)` with `bisect_right` over the sorted finish list and traces back through the `OPT` list.
- Exhaustive search loops over every bitmask of the finish-sorted jobs and checks each subset in one pass.
- `greedy_k` assigns each job, in finish order, to the free core with the latest finish time. `iterated_dp` runs the DP once per core on the jobs left over. `exhaustive_k` enumerates every subset, accepts it when its overlap depth is at most k (checked with a heap of finish times) and then splits it into cores.
- The measurements support these bounds but do not prove them: E1 gives parallel straight lines on log-log axes, E4 shows sorting dominates, E5 gives 96 bytes per job, and E2 shows the `2ⁿ` doubling.

## Notes

- The proposal named an i5-1135G7. The results were produced on the machine recorded in `data/environment.json`.
- Large benchmark inputs are not shipped. They are regenerated from the recorded seed.
- The task container uses wall-clock nanoseconds (`time.time_ns`) so host and containers share one clock.

## Report and slides

`report/report.typ` and `report/slides.typ` are Typst sources. They read their numbers from `results/` and `data/environment.json`. The PDFs are shipped. To rebuild them, install Typst and run `typst compile --root . report/report.typ` and `typst compile --root . report/slides.typ` from the repository root.
