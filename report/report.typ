#set page(paper: "a4", margin: (x: 2.2cm, y: 2.2cm), numbering: "1")
#set text(size: 10.5pt)
#set par(justify: true, leading: 0.55em)
#set heading(numbering: "1.")
#show heading: set block(above: 0.9em, below: 0.5em)
#show figure.caption: set text(size: 8.5pt)

#let tab(name) = csv("../results/tables/" + name + ".csv", row-type: dictionary)
#let pick(rows, ..f) = rows.find(r => f.named().pairs().all(p => r.at(p.at(0)) == p.at(1)))
#let num(x, d: 1) = str(calc.round(float(x), digits: d))
#let pct(x) = str(calc.round(float(x) * 100, digits: 0)) + "%"
#let env = json("../data/environment.json")
#let e2 = tab("e2_medians")
#let e3 = tab("e3_summary")
#let e4 = tab("e4_sort_share")
#let e5 = tab("e5_memory")
#let e1 = tab("e1_medians")
#let mc = tab("multicore_gap_summary")
#let cs = tab("case_study_summary")
#let sweep = tab("contention_summary")
#let fig(path, cap, w: 100%) = figure(image("../results/figures/" + path, width: w), caption: cap)

#align(center)[
  #text(size: 15pt, weight: "bold")[CS-251 Design and Analysis of Algorithms, Fall 2026] \
  #text(size: 12pt)[Topic T10: Activity/Task Scheduling, with a Docker case study] \
  Group wahab_ahmad_abubakar: Abdul Wahab (464018), Abubakar Amjad (455037), Ahmad Hassan (457627)
]

= Problem model

*Input.* A set of jobs. Job $j$ has an integer start $s_j$, an integer finish $f_j > s_j$ and a weight $w_j >= 0$. The interval of a job is half-open, $[s_j, f_j)$, so two jobs that touch at an endpoint do not conflict.

*Output.* A set of pairwise non-overlapping jobs on one core. The unweighted problem maximises the number of chosen jobs. The weighted problem maximises the total weight.

*Correctness criteria.* A schedule is correct if it is feasible (no two chosen intervals overlap) and optimal for the objective. The shared checker `is_feasible` in `src/t10/model.py` tests the first condition in the tests and in the case-study validator. Optimality is tested against exhaustive search.

*Extension.* The case study has three cores and the gateway chooses the core of each job. Greedy, iterated DP and exhaustive search are generalised to $k$ cores (section 2). The controlled experiments are single-core.

= Algorithms

All three prescribed algorithms are standalone functions in `src/t10/single.py` and run without Docker. Jobs are sorted by $(f, s, "id")$. Intervals are indexed $1..n$ after sorting.

*Greedy, earliest finish time.* Keep a job when $s_j >= "last"$, where $"last"$ is the finish of the last kept job.

*Weighted DP.* $p(j)$ is the number of jobs among the first $j-1$ that finish at or before $s_j$. It is found with `bisect_right` over the sorted finish list. Then $"OPT"(0)=0$ and $"OPT"(j) = max(w_j + "OPT"(p(j)), "OPT"(j-1))$. A traceback takes job $j$ on ties and recovers the set.

*Exhaustive.* Loop over all $2^n$ masks. A mask is feasible when each chosen job starts at or after the previous chosen finish. The function refuses $n > 25$.


#figure(
  grid(
    columns: (1fr, 1fr, 1fr),
    column-gutter: 8pt,
    align(left, text(size: 8.5pt)[
      *Greedy(jobs)* \
      sort by (f, s, id) \
      last = -inf; chosen = [] \
      for j in jobs: \
      #h(1em) if s[j] >= last: \
      #h(2em) chosen.add(j) \
      #h(2em) last = f[j] \
      return chosen
    ]),
    align(left, text(size: 8.5pt)[
      *DP(jobs)* \
      sort by (f, s, id) \
      for j in 1..n: \
      #h(1em) p[j] = bisect_right(F, s[j], 0, j-1) \
      OPT[0] = 0 \
      for j in 1..n: \
      #h(1em) OPT[j] = max(w[j] + OPT[p[j]], OPT[j-1]) \
      j = n \
      while j > 0: \
      #h(1em) if w[j] + OPT[p[j]] >= OPT[j-1]: \
      #h(2em) take j; j = p[j] \
      #h(1em) else: j = j - 1
    ]),
    align(left, text(size: 8.5pt)[
      *Exhaustive(jobs)* \
      if n > 25: refuse \
      sort by (f, s, id) \
      best = empty set \
      for mask in 0 .. 2^n - 1: \
      #h(1em) last = -inf; ok = true \
      #h(1em) for j in set bits of mask: \
      #h(2em) if s[j] < last: ok = false; break \
      #h(2em) last = f[j] \
      #h(1em) if ok and value(mask) > value(best): \
      #h(2em) best = mask \
      return best
    ]),
  ),
  caption: [Pseudocode of the three prescribed algorithms. F is the sorted list of finish times.],
)

*Multi-core variants (`src/t10/multi.py`, case study only).*
- `greedy_k`: process jobs by finish time and put each on the free core whose last finish is latest. Reject the job if no core is free.
- `iterated_dp`: run DP on core 1, remove its jobs, run DP again for core 2, and so on. This is a heuristic for weight.
- `exhaustive_k`: loop over all $2^n$ subsets and keep those whose overlap depth is at most $k$. A heap then assigns cores by interval partitioning. It refuses $n > 20$.

= Correctness

*Greedy (EFT).* Let $g_1$ be the job with the earliest finish. Any optimal solution can swap its first job for $g_1$, because $g_1$ finishes no later. The rest of that solution is still feasible. By induction on the remaining jobs that start at or after $f(g_1)$, greedy is optimal for count.

*DP.* Induction on $j$. An optimal solution of the first $j$ jobs either leaves out job $j$, which gives $"OPT"(j-1)$, or contains job $j$. In that case the other chosen jobs must finish by $s_j$ and are an optimal solution of the first $p(j)$ jobs. The recurrence takes the better of the two.

*Exhaustive.* It enumerates every subset and keeps the best feasible one, so it is correct by construction. It is the reference oracle for the other two.

*`greedy_k`.* Best-fit on finish order is the standard $k$-machine generalisation of EFT. We do not prove it here. We tested it, and its count equals the `exhaustive_k` count in all #mc.map(r => int(r.instances)).sum() of our random instances.

*`iterated_dp`.* It is not optimal. The smallest counterexample has $n=4$ and $k=2$ (test `test_iterated_dp_is_not_optimal_on_two_cores`). Jobs $(s,f,w)$ are $(1,12,7)$, $(11,15,6)$, $(13,22,10)$ and $(20,29,10)$. The best set takes the first and third job on one core and the other two on the other core, for weight 33. Iterated DP takes a best single-core set first and ends at weight 27.

*Where the unweighted rule stops applying.* The tests also show that earliest-start and shortest-first fail on count, and that EFT fails on weight (experiment E3).

*Testing.* The suite has 94 tests. It covers the CLRS 11-activity example, a 15-job set whose table was checked by hand (`tests/inputs/fifteen_hand.md`), edge cases, 5000 random cross-checks of DP against exhaustive search and of greedy count against exhaustive search, multi-core cross-checks, the validator, and an end-to-end Docker replay.

= Complexity tied to the implementation

- *Sorting* uses Python's `list.sort` (Timsort), $O(n log n)$ comparisons on the tuple key. Output and the sorted list take $O(n)$ space.
- *Greedy* is one linear pass after the sort: $O(n log n)$ time, $O(n)$ space.
- *DP* does one `bisect_right` per job, $O(log n)$ each, and fills two lists of length $n+1$: $O(n log n)$ time, $O(n)$ space.
- *Exhaustive* tests $2^n$ masks, each in $O(n)$: $O(n dot 2^n)$ time and $O(n)$ extra space.
- *`greedy_k`* is $O(n log n + n k)$. *`iterated_dp`* is $O(k n log n)$.

These are upper bounds on the algorithms. The measured curves below do not prove them.

= Experimental setup

- *Machine.* #env.cpu_model, #env.logical_cpus logical CPUs, Linux #env.kernel. The proposal named an Intel i5-1135G7. We used this i5-10210U laptop instead.
- *Software.* CPython #env.python, matplotlib #env.packages.matplotlib, Docker #env.docker.
- *Controls.* AC power, `performance` governor, turbo off (`data/environment.json` records `controls_satisfied` = #env.controls_satisfied). The benchmark process is pinned to CPU #env.benchmark.pinned_cpu.
- *Timing.* `time.perf_counter_ns` around the algorithm call only. Generation, loading and plotting are outside the timer. The garbage collector is run before and disabled during each call. Each point is 1 warm-up and #env.benchmark.timed_runs timed runs, and we report the median. Memory is `tracemalloc` peak in a separate run. The seed is #env.benchmark.seed.
- *Stopping limits.* Exhaustive search stops at $n = 25$.
- *Limitation.* A web browser used part of CPU 6 (the hyperthread sibling of CPU 2) for a short period during the exhaustive experiment E2. We did not re-run E2. Run-to-run spread is in the raw files in `data/raw/`.

= Results

== E1 Runtime of greedy and DP

#fig("e1_runtime.png", [E1. Median runtime against input size for four input families, log-log axes. Parallel straight lines confirm the shared $O(n log n)$ class; DP costs about 1.4–1.7× greedy at large sizes.], w: 92%)

For random input at $n = 10^6$ greedy takes #num(pick(e1, family: "random", n: "1000000", algorithm: "greedy").median_ms, d: 0) ms and DP takes #num(pick(e1, family: "random", n: "1000000", algorithm: "dp").median_ms, d: 0) ms. DP is slower than greedy at every measured point except one (overlapping input, $n = 2000$, a noisy point), as the extra binary searches and two tables suggest. Time per $n log_2 n$ is not flat. It was #num(pick(e1, family: "random", n: "10000", algorithm: "dp").ns_per_n_log2_n, d: 0) ns at $n = 10^4$ and #num(pick(e1, family: "random", n: "1000000", algorithm: "dp").ns_per_n_log2_n, d: 0) ns at $n = 10^6$ for DP. We read this as growing memory cost, not as evidence against $O(n log n)$, and we do not claim a fitted exponent. The extra panel in `e1_normalized.png` shows the same data.

== E2 Exhaustive limit and crossover

#fig("e2_exhaustive.png", [E2. Exhaustive search against DP for $n = 1..25$, semilog axes. Exhaustive doubles with every added job (164 s at $n = 25$); DP stays flat and is faster from $n = 1$.], w: 92%)

At $n = 25$ on all-disjoint input (the adverse case, since every subset is feasible) exhaustive search takes #num(float(pick(e2, family: "disjoint", n: "25", algorithm: "exhaustive").median_ms) / 1000, d: 0) s per call. On random input it takes #num(float(pick(e2, family: "random", n: "25", algorithm: "exhaustive").median_ms) / 1000, d: 0) s. DP takes #num(pick(e2, family: "disjoint", n: "25", algorithm: "dp").median_ms, d: 2) ms. We found no crossover. DP is not slower than exhaustive search at any measured $n$. At $n = 1$ and $2$ the two are within timer noise. The exhaustive time rises by a factor near 2 per added job, as the $2^n$ term predicts, and this is the reason for the cap at $n = 25$.

== E3 Value gap between greedy and DP

#fig("e3_value_gap.png", [E3. Value gap $("DP" - "greedy")/"DP"$, median and interquartile range over 10 seeds. The gap is constant in $n$: exactly 0 for equal weights, about 18% random, 33% length, and exactly 0.5 on the constructed case.], w: 70%)

The gap at $n = 10^5$ is #pct(pick(e3, scheme: "equal", n: "100000").median_gap) for equal weights, #pct(pick(e3, scheme: "random", n: "100000").median_gap) for random weights, #pct(pick(e3, scheme: "length", n: "100000").median_gap) for weight proportional to length and #pct(pick(e3, scheme: "heavy_over_light", n: "100000").median_gap) for the heavy-over-light case. The last one is built to fail: $n-1$ unit jobs of weight 1 lie under one long job of weight $2(n-1)$, so greedy collects half the optimum at every $n$. With equal weights greedy is optimal, as proved above. The gap does not shrink with $n$ for the other schemes.

== E4 Share of time spent sorting

#fig("e4_sorting.png", [E4. Sort share of total time, sorted against shuffled input. Sorting is 85% of greedy's time on shuffled input at $n = 10^6$; pre-sorting removes most of it.], w: 80%)

At $n = 10^6$ the sort is #pct(pick(e4, ordering: "shuffled", algorithm: "greedy", n: "1000000").sort_share) of greedy time and #pct(pick(e4, ordering: "shuffled", algorithm: "dp", n: "1000000").sort_share) of DP time on shuffled input. On input that is already sorted by finish time it is still #pct(pick(e4, ordering: "sorted", algorithm: "greedy", n: "1000000").sort_share) and #pct(pick(e4, ordering: "sorted", algorithm: "dp", n: "1000000").sort_share). Our code sorts with a tuple key, and the key cost remains even when Timsort finds the data in order (inferred, not separately measured).

== E5 Memory

#fig("e5_memory.png", [E5. Peak traced memory against input size. Linear growth at 96 bytes per job for both algorithms, which is $O(n)$ space.], w: 80%)

At $n = 10^6$ both algorithms peak at about #num(pick(e5, algorithm: "dp", n: "1000000").bytes_per_job, d: 0) bytes per job. The peak is dominated by the job list and the sorted copy. Greedy and DP match, so the extra DP tables do not show at this resolution.

== Multi-core gap

`greedy_k` count was optimal in every one of #mc.map(r => int(r.instances)).sum() random instances ($n = 6$ to $12$, $k = 2, 3$). `iterated_dp` weight was optimal in #mc.at(0).iter_dp_optimal of #mc.at(0).instances instances for $k = 2$ and #mc.at(1).iter_dp_optimal of #mc.at(1).instances for $k = 3$. Its largest gap was #pct(mc.at(0).max_gap) and #pct(mc.at(1).max_gap), and its mean gap about #pct(mc.at(0).mean_gap).

= Case study: booking cores as Docker containers

*Context.* A shared three-core machine takes bookings for CPU time. Each booking has a start, a finish and a priority in {1, 2, 3}. We set the weight to priority $times$ length. One unit is one minute of booking time, replayed as one second.

*Mapping.* The gateway (`src/gateway.py`) reads a bookings CSV and runs one of `greedy-k`, `dp-iter` or `exhaustive-k`. For every accepted booking it creates one short-lived container from the `t10-task` image (`python:3.12-slim` plus `src/task/burn.py`). The container is pinned to one core's hyperthread pair, is started at the booked start, burns CPU on one process per allowed thread, and stops at the booked finish. The gateway itself runs on core 0, and workers use cores 1 to 3. Containers have no network.

*Assumptions.* Cores are identical. Core 0 is reserved for the gateway. A booking that starts late (start delay) is shortened and never overruns its finish. There is no preemption.

*Inputs.* A 15-booking set inside one hour (`fifteen.csv`, all three algorithms) and a generated day at 2$times$ contention (`day_2x.csv`, 265 bookings, seed #env.benchmark.seed, `greedy-k` and `dp-iter`).

*Validation.* `src/validate.py` checks that every accepted booking ran once on its planned CPU set, that jobs on one core never overlap, that every process stopped by its deadline (tolerance 20 ms), and that executed value equals planned value. All five replays pass.

#figure(
  table(
    columns: 7,
    align: (left, left, right, right, right, right, right),
    table.header[Run][Algorithm][Bookings][Accepted][Value][Median delay (ms)][Max delay (ms)],
    ..cs.map(r => (r.run, r.algorithm, r.bookings, r.accepted, r.executed_value, num(r.start_delay_median_ms, d: 0), num(r.start_delay_max_ms, d: 0))).flatten(),
  ),
  caption: [Case-study replays, validated. Planned and executed value agree in every run.],
)

#fig("gantt_fifteen_dp-iter.png", [Planned (blue) against executed (red) bookings per core for the 15-booking set under `dp-iter`. Executed bookings sit inside their planned windows.], w: 82%)

*Interpretation.* The algorithms optimise different goals. On the 15-booking set `greedy-k` accepts #pick(cs, run: "fifteen_greedy-k").accepted bookings for a value of #pick(cs, run: "fifteen_greedy-k").executed_value, `exhaustive-k` accepts #pick(cs, run: "fifteen_exhaustive-k").accepted for #pick(cs, run: "fifteen_exhaustive-k").executed_value, and `dp-iter` accepts #pick(cs, run: "fifteen_dp-iter").accepted for #pick(cs, run: "fifteen_dp-iter").executed_value. On the full day, `greedy-k` accepts #pick(cs, run: "day2x_greedy-k").accepted bookings worth #pick(cs, run: "day2x_greedy-k").executed_value, while `dp-iter` accepts #pick(cs, run: "day2x_dp-iter").accepted worth #pick(cs, run: "day2x_dp-iter").executed_value. Greedy serves more users. DP serves the more valuable ones, and many short low-priority bookings are turned away. An operator must decide which of the two goals counts.

Each container starts about #num(pick(cs, run: "day2x_dp-iter").start_delay_median_ms, d: 0) ms after its booked start. This is the Docker create-and-start cost. It makes each job run slightly shorter than its booking. It never moves the finish, so touching bookings do not overlap.

#fig("sweep_count_value.png", [Offline sweep from 1$times$ to 3$times$ contention, 10 seeds per point, no Docker. DP earns about 2.5–2.8× greedy's value at every level while accepting fewer bookings.], w: 92%)

The offline sweep shows the same split at every contention level. At $3 times$ contention `dp-iter` reaches a median value of #num(pick(sweep, contention: "3.0", algorithm: "dp-iter").median_value, d: 0) against #num(pick(sweep, contention: "3.0", algorithm: "greedy-k").median_value, d: 0) for `greedy-k`, while accepting #num(pick(sweep, contention: "3.0", algorithm: "dp-iter").median_accepted, d: 0) bookings against #num(pick(sweep, contention: "3.0", algorithm: "greedy-k").median_accepted, d: 0).

= Contributions

- *Abdul Wahab:* problem model and IO, greedy, exhaustive, `greedy_k`, `exhaustive_k`, hand-checked and edge-case tests.
- *Abubakar Amjad:* weighted DP, `iterated_dp`, random cross-check tests, the `run_algorithm` CLI.
- *Ahmad Hassan:* generators, benchmark harness, plots, Docker gateway and validator, packaging.

= References

+ T. H. Cormen, C. E. Leiserson, R. L. Rivest, C. Stein. _Introduction to Algorithms_, 4th ed., MIT Press, 2022. Activity-selection and greedy chapters.
+ J. Kleinberg, É. Tardos. _Algorithm Design_, Pearson, 2005. Chapters on interval scheduling and weighted interval scheduling.
+ Python documentation. `time.perf_counter_ns`, `bisect` and the sorting HOWTO (Timsort), docs.python.org/3.
