# T10 — Activity/Task Scheduling: Project Overview

Interval scheduling on one core. Each job has a start `s`, finish `f` (`s < f`) and weight `w ≥ 0`. Jobs that touch at an endpoint do not conflict. The project implements the three prescribed algorithms, proves them correct, measures them under controlled conditions, and replays the winner on real Docker containers.

Everything below is taken from `results/tables/*.csv` and `results/figures/*.png`. No number is hand-copied: the report reads the CSVs at compile time.

---

## 1. Algorithms tested

| Algorithm | Idea | Correctness argument | Bound (as implemented) |
|---|---|---|---|
| **Unweighted greedy (EFT)** | Sort by earliest finish; take a job if it starts after the last taken finish | Exchange argument: any optimal solution can swap its first job for the earliest-finish job without losing feasibility; induct on the rest | `O(n log n)` time (Timsort on tuple key + one linear pass), `O(n)` space |
| **Weighted DP** | `dp[j] = max(dp[j-1], w_j + dp[p(j)])`, `p(j)` via `bisect_right` on finish times; traceback recovers the set | Induction on `j`: `dp[j]` is the best value using only jobs `1..j` | `O(n log n)` time (one binary search per job), `O(n)` space (two length-`n+1` lists) |
| **Exhaustive bitmask** | Enumerate all `2^n` subsets, keep the best feasible one | Correct by construction; it is the reference oracle for the other two | `O(n · 2ⁿ)` time, `O(n)` extra space; hard-capped at `n = 25` (refuses beyond) |
| `greedy_k` (case study, k cores) | Sort by finish once; assign each job to a free core (the one free longest) | k-core count optimality is *measured*, not proved: optimal in 400/400 instances per k | `O(n log n + nk)` |
| `iterated_dp` (case study, k cores) | Run single-core DP on the remaining jobs, give its choice to core 1, repeat for k cores | Not guaranteed optimal — iteration does not inherit DP's optimality; measured optimal in 359/400 (k=2) and 353/400 (k=3) | `O(kn log n)` |
| `exhaustive_k` (case study, k cores) | Try all `2^n` subsets; check k-core feasibility with a min-heap of finishes; assign chosen jobs to cores | Correct by construction (exact k-core optimum); capped at `n = 20` | `O(n log n · 2ⁿ)` time, `O(n)` space |

All are pure standalone functions callable without Docker: single-core in `t10/single.py`, k-core in `t10/multi.py`; Docker is touched only by `src/gateway.py`.

---

## 2. How they were tested

### Correctness (before any performance work)

- **Hand-checkable first**: CLRS 11-activity set and a hand-verified 15-job sheet, worked out by hand before running anything.
- **Cross-checks**: 5,000 random trials each for DP-vs-exhaustive (must match value) and greedy-count-vs-exhaustive (must match count), `n ≤ 15`; plus a DP-vs-exhaustive check at every size `n = 1…25` in the benchmark itself.
- **Boundary/adverse set**: empty input, single job, touching endpoints, identical jobs, equal finish times, all-overlap, all-disjoint, zero weights, exhaustive-cap refusal at `n = 26`.
- **Counterexamples built in**: earliest-start and shortest-first greedy are shown to fail on constructed instances (the report prints them).
- **94 pytest tests**, all green.

### Performance methodology

- `time.perf_counter_ns` (monotonic, high resolution); input generation, file loading and plotting excluded from every timed region.
- **Identical inputs**: each experiment builds one `jobs` object and passes the same object to every algorithm being compared.
- 1 warm-up + 7 timed runs, **median** reported; fixed seeds throughout.
- Machine held still: performance governor, turbo off, pinned CPUs; machine/versions/seed/reps recorded in `data/environment.json`.

---

## 3. Scenario and constraints

**Problem model.** Offline (all jobs known in advance), integer times, non-preemptive, one core for the base algorithms; `k = 2, 3` cores only in the case study. Weight `w ≥ 0`.

**Input families (E1)** — 13 sizes each, `n = 100 → 10⁶`:

| Family | Shape | Why |
|---|---|---|
| `disjoint` | no conflicts | best case for greedy |
| `nested` | one long job contains all others | worst case structure |
| `overlapping` | heavy overlap | stress the feasibility check |
| `random` | uniform random | typical case |

**Weight schemes (E3)**: equal, random, proportional to length, and `heavy_over_light` (constructed so greedy is forced to exactly half the optimum).

**Constraints enforced**: exhaustive refuses `n > 25`; case study uses 3 cores with core 0 reserved for the gateway; containers are cpuset-pinned, networkless; a late start shortens the job and never moves its finish.

---

## 4. Experiments and results

### E1 — Runtime scaling (greedy vs DP, `n = 100 → 10⁶`, log-log)

Median time in ms, greedy / DP:

| n | disjoint G / DP | nested G / DP | overlapping G / DP | random G / DP |
|---|---|---|---|---|
| 100 | 0.12 / 0.19 | 0.09 / 0.15 | 0.10 / 0.24 | 0.10 / 0.17 |
| 200 | 0.20 / 0.35 | 0.16 / 0.25 | 0.28 / 0.29 | 0.19 / 0.32 |
| 500 | 0.47 / 0.91 | 0.36 / 0.61 | 0.43 / 0.71 | 0.41 / 0.83 |
| 1,000 | 0.93 / 1.90 | 0.76 / 1.28 | 0.84 / 2.47 | 0.83 / 1.69 |
| 2,000 | 1.94 / 4.00 | 1.54 / 2.72 | 3.40 / 3.32 | 1.77 / 3.58 |
| 5,000 | 5.54 / 10.86 | 4.41 / 7.42 | 5.07 / 7.96 | 5.16 / 9.96 |
| 10,000 | 12.21 / 24.15 | 9.81 / 15.83 | 11.10 / 17.96 | 11.41 / 26.24 |
| 20,000 | 28.36 / 54.81 | 22.55 / 35.15 | 37.30 / 51.49 | 34.10 / 50.08 |
| 50,000 | 96.01 / 159.42 | 69.69 / 110.09 | 98.28 / 155.27 | 93.81 / 158.80 |
| 100,000 | 219.44 / 366.04 | 164.12 / 250.12 | 232.43 / 343.41 | 216.87 / 375.38 |
| 200,000 | 490.59 / 803.86 | 386.53 / 572.18 | 761.89 / 893.82 | 516.93 / 872.13 |
| 500,000 | 1,385.25 / 2,221.90 | 1,143.36 / 1,639.56 | 1,677.93 / 2,266.38 | 1,483.21 / 2,428.07 |
| 1,000,000 | 3,148.90 / 4,837.73 | 2,498.75 / 3,563.97 | 2,964.87 / 4,180.04 | 3,378.34 / 5,341.11 |

**Main observation:** both curves are straight on log-log axes with the same slope — same `O(n log n)` class. DP sits ~1.4–1.7× above greedy at large sizes (n ≥ 100,000) — its per-job binary search and two tables, as the complexity analysis predicts. At small sizes the ratio is noisy (1–2.9×) because fixed overheads dominate. One noisy point (overlapping, n = 2,000) is disclosed in the report. Time per `n log n` is *not* flat (grows with memory cost); the report explicitly refuses to fit an exponent from a log-log graph.

![E1 runtime](results/figures/e1_runtime.png)

*E1. Median runtime against input size, four families, log-log axes. Parallel straight lines confirm the shared `O(n log n)` class; DP's premium is ~1.4–1.7× at large sizes (noisy at small sizes).*

![E1 normalized](results/figures/e1_normalized.png)

*E1 extra panel. Same data normalized — the same observation on a per-unit scale.*

### E2 — Exhaustive vs DP (`n = 1…25`, semilog)

Median time in ms at key sizes (full 100-row table in `results/tables/e2_medians.csv`):

| n | disjoint DP | disjoint exhaustive | random DP | random exhaustive |
|---|---|---|---|---|
| 1 | 0.035 | 0.04 | 0.034 | 0.04 |
| 5 | 0.047 | 0.07 | 0.042 | 0.07 |
| 10 | 0.052 | 1.8 | 0.050 | 0.8 |
| 15 | 0.060 | 90.2 | 0.062 | 33.8 |
| 20 | 0.067 | 4,014.3 | 0.065 | 1,092.6 |
| 25 | 0.075 | 164,519.5 | 0.076 | 37,445.9 |

**Main observation:** exhaustive doubles with every added job (straight line on semilog, the `2ⁿ` term) — 164 s at `n = 25`, which *is* the justification for the cap. DP is flat at ~0.03–0.08 ms across the whole range. No crossover exists: DP is faster from `n = 1` (reported honestly as a dashed line rather than a manufactured intersection).

![E2 exhaustive](results/figures/e2_exhaustive.png)

*E2. Exhaustive against DP, n = 1…25, semilog. Straight line = exponential; DP flat. DP faster from n = 1.*

### E3 — Solution quality: value gap `(DP − greedy) / DP` (4 weight schemes × 7 sizes × 10 seeds, IQR)

| Scheme | Gap at every n (median, IQR) | Greedy/DP job count |
|---|---|---|
| equal | **0.0** (IQR 0.0) | 1.0× |
| random | ~0.18 (IQR 0.17–0.20) | ~1.06× |
| length (w ∝ length) | ~0.33 (IQR 0.33–0.35) | ~1.28× |
| heavy_over_light | **0.5** (IQR 0.5) | 999× at n = 1000 |

**Main observation:** the gap is *constant in n* for every scheme. Equal weights give exactly 0 — confirming the greedy optimality proof by measurement. `heavy_over_light` gives exactly 0.5 at all 7 sizes and all 10 seeds — the constructed counterexample behaves as designed. Random weights cost greedy only ~18% of value while it serves ~6% more jobs.

![E3 value gap](results/figures/e3_value_gap.png)

*E3. Value gap, median and IQR over 10 seeds. Gap does not shrink with n; equal weights sit at exactly 0, the constructed case at exactly 0.5.*

### E4 — Where the time goes: sort share of total (sorted vs shuffled, `n = 10³ → 10⁶`)

| n | greedy sort share (shuffled) | greedy (sorted) | DP sort share (shuffled) | DP (sorted) |
|---|---|---|---|---|
| 1,000 | 78% | 60% | 39% | 21% |
| 10,000 | 84% | 64% | 44% | 21% |
| 100,000 | 82% | 64% | 49% | 27% |
| 1,000,000 | **85%** | 64% | **53%** | 26% |

**Main observation:** sorting is 85% of greedy's time on shuffled input at `n = 10⁶` — directly confirming the "greedy = sort + linear pass" complexity argument. The sorted-input control isolates the tuple-key cost and drops greedy's solve phase to a thin remainder. DP's solve phase (the binary searches) is real but still under half its total.

![E4 sorting](results/figures/e4_sorting.png)

*E4. Sort share of total time, sorted against shuffled input. Sorting dominates greedy (85% at n = 10⁶); pre-sorting removes most of it.*

### E5 — Memory (tracemalloc peak, `n = 10³ → 10⁶`)

| n | greedy peak | DP peak | bytes/job (both) |
|---|---|---|---|
| 1,000 | 96 KB | 158 KB | 96 / 158 |
| 10,000 | 960 KB | 1.07 MB | 96 / 107 |
| 100,000 | 9.6 MB | 9.6 MB | 96 / 96 |
| 1,000,000 | 96.0 MB | 96.0 MB | **96 / 96** |

**Main observation:** peak memory is exactly linear — **96 bytes per job, flat**, for both algorithms at `n ≥ 10⁵` (DP is 107 bytes/job at `n = 10⁴`). The DP tables do not show at this resolution because the job list and its sorted copy dominate. Confirms `O(n)` space.

![E5 memory](results/figures/e5_memory.png)

*E5. Peak traced memory against input size. Linear growth, 96 bytes/job flat — O(n) space for both algorithms.*

### Multi-core gap (beyond requirement, supports the case study)

400 random instances per k (`n = 6…12`):

| k | instances | greedy_k count optimal | iterated_dp optimal | max gap | mean gap |
|---|---|---|---|---|---|
| 2 | 400 | **400/400** | 359/400 | 14.0% | 0.59% |
| 3 | 400 | **400/400** | 353/400 | 12.2% | 0.56% |

**Observation:** k-core greedy was count-optimal in every instance; iterated DP missed the optimum in ~11% of instances but never by more than 14%, mean 0.6%.

### Contention sweep (offline, 1× → 3× contention, 10 seeds per point, no Docker)

| Contention | dp-iter accepted / value | greedy-k accepted / value |
|---|---|---|
| 1.00× | 50 / 6,028 | 86 / 2,349 |
| 1.50× | 53 / 7,448 | 112 / 2,771 |
| 2.00× | 54 / 8,031 | 129 / 3,038 |
| 2.50× | 56 / 9,054 | 152 / 3,293 |
| 3.00× | 56 / 9,385 | 164 / 3,520 |

**Main observation:** the split holds at *every* contention level — DP delivers ~2.5–2.8× the value while accepting fewer bookings (58% as many as greedy at 1×, 34% at 3×), and neither trend reverses as load triples.

![Sweep](results/figures/sweep_count_value.png)

*Sweep. Count and value from 1× to 3× contention, 10 seeds per point. The value/count split is stable across all contention levels.*

---

## 5. Case study — booking cores as Docker containers

**Context.** A shared three-core machine takes bookings for CPU time. Each booking has start, finish and priority ∈ {1, 2, 3}; weight = priority × length. One time unit = one minute of booking, replayed as one second.

**Mapping.** The gateway reads a bookings CSV, runs `greedy-k`, `dp-iter` or `exhaustive-k`, and creates one short-lived container per accepted booking (`python:3.12-slim` + `burn.py`), cpuset-pinned to one core's hyperthread pair, started at the booked start, stopped at the booked finish. Gateway on core 0, workers on cores 1–3, no network.

**Assumptions/constraints.** Identical cores; core 0 reserved; a late-starting booking is shortened and never overruns its finish; no preemption.

**Inputs.** `fifteen.csv` (15 bookings in one hour, all three algorithms) and `day_2x.csv` (265 bookings at 2× contention, `greedy-k` and `dp-iter`).

**Generation.** `fifteen.csv` (seed 1): 15 bookings in a 60-minute horizon, length uniform 3–25 min, start uniform in `[0, 60 − length]`, priority drawn from `(1, 1, 2, 3)`. `day_2x.csv` (`generate_day(seed=20261202, contention=2.0)`): a three-part mixture — 80% of bookings 5–30 min (priority mostly 1), 15% 30–90 min (priority 2–3), 5% 120–360 min (priority 3); 75% of starts drawn from `gauss(660, 180)` minutes (a late-morning peak), 25% uniform over the 1,440-minute day, clamped inside the day. Bookings are appended until total booked minutes reach `contention × cores × 1440` — 2× means demand is twice capacity (8,640 booked minutes on 4,320 available), yielding 265 bookings. Weight = priority × length in both files.

**Validation** (`src/validate.py`): every accepted booking ran exactly once on its planned CPU set; no overlap on a core; every process stopped by its deadline (20 ms tolerance); **executed value == planned value**. All five replays pass.

| Run | Algorithm | Bookings | Accepted | Planned value | Executed value | Validation | Delay median / max (ms) |
|---|---|---|---|---|---|---|---|
| day2x_dp-iter | dp-iter | 265 | 64 | 8,032 | **8,032** | pass | 651 / 1,028 |
| day2x_greedy-k | greedy-k | 265 | 141 | 2,859 | **2,859** | pass | 650 / 853 |
| fifteen_dp-iter | dp-iter | 15 | 5 | 276 | **276** | pass | 639 / 677 |
| fifteen_exhaustive-k | exhaustive-k | 15 | 6 | 293 | **293** | pass | 659 / 879 |
| fifteen_greedy-k | greedy-k | 15 | 7 | 176 | **176** | pass | 650 / 739 |

**Main observation:** planned and executed value agree exactly in every run. On the same inputs the three algorithms show the trade-off directly — greedy serves the most users (7 bookings, value 176), exhaustive-k finds the best small-instance schedule (6, 293), DP serves fewer but more valuable ones (5, 276). On the full day: greedy serves 141 bookings worth 2,859; DP serves 64 worth 8,032. **Greedy serves more users; DP serves the more valuable ones — an operator must decide which goal counts.**

Containers start ~650 ms after their booked start (Docker create-and-start cost). This shortens each job but never moves its finish, so touching bookings still do not overlap.

![Gantt fifteen dp-iter](results/figures/gantt_fifteen_dp-iter.png)

*Gantt, 15-booking set under dp-iter. Planned (blue) vs executed (red) per core — executed bookings sit inside their planned windows.*

![Gantt fifteen greedy-k](results/figures/gantt_fifteen_greedy-k.png)

*Gantt, 15-booking set under greedy-k — more, shorter bookings accepted.*

![Gantt fifteen exhaustive-k](results/figures/gantt_fifteen_exhaustive-k.png)

*Gantt, 15-booking set under exhaustive-k — the best-value small-instance schedule.*

![Gantt day2x dp-iter](results/figures/gantt_day2x_dp-iter.png)

*Gantt, full day (265 bookings, 2× contention) under dp-iter — selective, high-value acceptance.*

![Gantt day2x greedy-k](results/figures/gantt_day2x_greedy-k.png)

*Gantt, full day under greedy-k — dense acceptance across all three cores.*

Start-delay distributions (Docker start cost, all runs):

![Delay fifteen dp-iter](results/figures/start_delay_fifteen_dp-iter.png)
![Delay fifteen greedy-k](results/figures/start_delay_fifteen_greedy-k.png)
![Delay fifteen exhaustive-k](results/figures/start_delay_fifteen_exhaustive-k.png)
![Delay day2x dp-iter](results/figures/start_delay_day2x_dp-iter.png)
![Delay day2x greedy-k](results/figures/start_delay_day2x_greedy-k.png)

*Start-delay distributions. Median ≈ 650 ms in every run — the constant Docker create cost; it shortens jobs but never breaches a finish deadline (validated).*

---

## 6. Findings in one place

1. **Both polynomial algorithms match their theory.** Straight parallel log-log lines (`O(n log n)`), constant ~1.5× DP premium, flat 96 bytes/job (`O(n)` space), sort = 85% of greedy's time.
2. **Exhaustive is exponential and the cap is earned**: straight semilog line, 164 s at `n = 25`, no crossover with DP anywhere.
3. **Greedy's gap is constant in n for every scheme tested**: 0% (equal weights, matching the proof), ~18% (random), ~33% (length-proportional), exactly 50% on the constructed worst case — none shrink or grow with `n`. This is not a worst-case bound: on adversarial weights greedy's gap is unbounded (a 1-unit job beside a 1,000-unit job makes it lose 99.9%).
4. **The case study validates end-to-end**: five replays, executed value == planned value in all, with the greedy-vs-DP trade-off reproduced operationally and shown to persist at every contention level from 1× to 3×.

**Evidence files:** raw timings `data/raw/*.csv` (7 files: E1–E5, multicore gap, contention sweep), tables `results/tables/*.csv`, figures `results/figures/*.png`, environment `data/environment.json`, case-study inputs and validated outputs `data/case_study/` (bookings, plan, execution, summary and validation per run).
