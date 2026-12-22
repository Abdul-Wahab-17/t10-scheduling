#set page(width: 33.867cm, height: 19.05cm, margin: (x: 1.6cm, y: 1.3cm), numbering: "1")
#set text(size: 20pt)
#set par(leading: 0.6em)
#show heading.where(level: 1): set text(size: 30pt)
#show heading.where(level: 1): set block(below: 0.7em)

#let tab(name) = csv("../results/tables/" + name + ".csv", row-type: dictionary)
#let pick(rows, ..f) = rows.find(r => f.named().pairs().all(p => r.at(p.at(0)) == p.at(1)))
#let num(x, d: 1) = str(calc.round(float(x), digits: d))
#let pct(x) = str(calc.round(float(x) * 100, digits: 0)) + "%"
#let e2 = tab("e2_medians")
#let e3 = tab("e3_summary")
#let cs = tab("case_study_summary")
#let mc = tab("multicore_gap_summary")
#let img(path, w) = image("../results/figures/" + path, width: w)

#align(center + horizon)[
  #text(size: 36pt, weight: "bold")[Activity/Task Scheduling] \
  #v(0.4em)
  CS-251 Design and Analysis of Algorithms, topic T10 \
  #v(0.6em)
  Group wahab_ahmad_abubakar: Abdul Wahab, Abubakar Amjad, Ahmad Hassan
]
#pagebreak()

= Problem
- Jobs with start $s$, finish $f$ and weight $w$. Intervals are half-open, so jobs that touch do not conflict.
- Choose non-overlapping jobs on one core. Maximise the count or the total weight.
- Three required algorithms, all in Python and all runnable without Docker.

#table(
  columns: 4,
  align: left,
  table.header[Algorithm], [Goal], [Time], [Space],
  [Greedy, earliest finish], [count], [$O(n log n)$], [$O(n)$],
  [DP with binary search], [weight], [$O(n log n)$], [$O(n)$],
  [Exhaustive bitmask], [exact], [$O(n dot 2^n)$], [$O(n)$],
)
#pagebreak()

= Correctness
- Greedy is optimal for count by an exchange argument. It is not optimal for weight.
- DP is optimal by induction on $j$. It takes the better of leaving job $j$ out and taking it.
- Exhaustive search is the oracle. DP matches it on 5000 random instances with $n <= 15$.
- 94 tests, including the CLRS example and a 15-job set checked by hand.
#pagebreak()

= Results
#grid(
  columns: (1fr, 1fr),
  column-gutter: 1cm,
  img("e1_runtime.png", 100%),
  img("e2_exhaustive.png", 100%),
)
- Greedy and DP: $n = 10^6$ in #num(pick(tab("e1_medians"), family: "random", n: "1000000", algorithm: "dp").median_ms, d: 0) ms for DP on random input.
- Exhaustive at $n = 25$: #num(float(pick(e2, family: "disjoint", n: "25", algorithm: "exhaustive").median_ms) / 1000, d: 0) s, against #num(pick(e2, family: "disjoint", n: "25", algorithm: "dp").median_ms, d: 2) ms for DP. No crossover was found.
#pagebreak()

= Greedy is not enough for weights
#grid(
  columns: (1.1fr, 1fr),
  column-gutter: 1cm,
  img("e3_value_gap.png", 100%),
  [
    Value gap between DP and greedy at $n = 10^5$.
    - Equal weights: #pct(pick(e3, scheme: "equal", n: "100000").median_gap)
    - Random weights: #pct(pick(e3, scheme: "random", n: "100000").median_gap)
    - Weight by length: #pct(pick(e3, scheme: "length", n: "100000").median_gap)
    - Heavy over light: #pct(pick(e3, scheme: "heavy_over_light", n: "100000").median_gap)
  ],
)
#pagebreak()

= Case study
- Three cores. Each accepted booking runs as its own Docker container, pinned to a core and stopped at its booked finish.
- 1 unit = 1 minute of booking = 1 second of replay.
#grid(
  columns: (1.15fr, 1fr),
  column-gutter: 1cm,
  img("gantt_fifteen_dp-iter.png", 100%),
  [
    #text(size: 17pt)[
      Day at 2$times$ contention:
      - `greedy-k`: #pick(cs, run: "day2x_greedy-k").accepted accepted, value #pick(cs, run: "day2x_greedy-k").executed_value
      - `dp-iter`: #pick(cs, run: "day2x_dp-iter").accepted accepted, value #pick(cs, run: "day2x_dp-iter").executed_value
      - All five replays pass the validator. Start delay is about #num(pick(cs, run: "day2x_dp-iter").start_delay_median_ms, d: 0) ms.
    ]
  ],
)
#pagebreak()

= Conclusions
- DP is the right tool for weights. It costs about the same as greedy at these sizes. Exhaustive search is only a checker.
- Greedy keeps more users. DP keeps more value. The operator chooses the goal.
- Iterated DP is a heuristic. It was optimal in #mc.at(0).iter_dp_optimal of #mc.at(0).instances instances on two cores, and the smallest failure has four jobs.
- Limits. One laptop, one language, results from the i5-10210U.
