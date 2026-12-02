import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from t10 import env, timing
from t10.generators import (
    SEED,
    FAMILIES,
    WEIGHT_SCHEMES,
    generate,
    generate_day,
    generate_small,
    heavy_over_light,
    sorted_by_finish,
    with_weights,
)
from t10.model import Job, is_feasible
from t10.multi import EXHAUSTIVE_K_LIMIT, exhaustive_k, greedy_k, iterated_dp
from t10.single import EXHAUSTIVE_LIMIT, dp, dp_solve_sorted, exhaustive, greedy, greedy_solve_sorted, sort_jobs

ROOT = Path(__file__).parent.parent
PIN_CPU = 2
REPS = 7
WARMUP = 1
TIMED = ("e1", "e2", "e4")
EXPERIMENTS = ("e1", "e2", "e3", "e4", "e5", "mc", "sweep")
TIME_FIELDS = ["experiment", "family", "n", "seed", "algorithm", "phase", "rep", "ns"]


def decade_sizes(lo, hi):
    return [m * 10**k for k in range(lo, hi) for m in (1, 2, 5)] + [10**hi]


class Settings:
    def __init__(self, quick):
        self.quick = quick
        self.reps = 3 if quick else REPS
        self.e1_sizes = decade_sizes(2, 4) if quick else decade_sizes(2, 6)
        self.e2_sizes = list(range(1, 17)) if quick else list(range(1, EXHAUSTIVE_LIMIT + 1))
        self.e3_sizes = decade_sizes(3, 4)[:-1] if quick else decade_sizes(3, 5)
        self.e3_seeds = 3 if quick else 10
        self.e4_sizes = decade_sizes(3, 4) if quick else decade_sizes(3, 6)
        self.e5_sizes = decade_sizes(3, 4) if quick else decade_sizes(3, 6)
        self.e5_reps = 3
        self.mc_instances = 60 if quick else 400
        self.sweep_seeds = 3 if quick else 10

    def as_dict(self):
        return {
            "seed": SEED,
            "warmup_runs": WARMUP,
            "timed_runs": self.reps,
            "aggregate": "median",
            "timer": "time.perf_counter_ns",
            "gc": "collected before and disabled during each timed call",
            "pinned_cpu": PIN_CPU,
            "exhaustive_cap_n": EXHAUSTIVE_LIMIT,
            "exhaustive_k_cap_n": EXHAUSTIVE_K_LIMIT,
            "e1_sizes": self.e1_sizes,
            "e2_sizes": self.e2_sizes,
            "e3_sizes": self.e3_sizes,
            "e3_seeds": self.e3_seeds,
            "e4_sizes": self.e4_sizes,
            "e5_sizes": self.e5_sizes,
            "quick": self.quick,
        }


class Writer:
    def __init__(self, path, fields):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(path, "w", newline="")
        self.writer = csv.DictWriter(self.fh, fieldnames=fields)
        self.writer.writeheader()

    def row(self, **kw):
        self.writer.writerow(kw)

    def close(self):
        self.fh.flush()
        os.fsync(self.fh.fileno())
        self.fh.close()


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def timed_rows(w, experiment, family, n, seed, algorithm, fn, arg, reps, phase="total"):
    warm, samples = timing.measure(fn, arg, reps=reps, warmup=WARMUP)
    for ns in warm:
        w.row(experiment=experiment, family=family, n=n, seed=seed, algorithm=algorithm, phase=phase, rep=0, ns=ns)
    for rep, ns in enumerate(samples, start=1):
        w.row(experiment=experiment, family=family, n=n, seed=seed, algorithm=algorithm, phase=phase, rep=rep, ns=ns)


def run_e1(cfg, out):
    w = Writer(out / "e1_runtime.csv", TIME_FIELDS)
    for family in FAMILIES:
        for n in cfg.e1_sizes:
            jobs = with_weights(generate(family, n), "random")
            for name, fn in (("greedy", greedy), ("dp", dp)):
                timed_rows(w, "e1", family, n, SEED, name, fn, jobs, cfg.reps)
            log(f"e1 {family} n={n}")
    w.close()


def run_e2(cfg, out):
    w = Writer(out / "e2_exhaustive.csv", TIME_FIELDS)
    for family in ("random", "disjoint"):
        for n in cfg.e2_sizes:
            jobs = with_weights(generate(family, n), "random")
            if dp(jobs).total_weight != exhaustive(jobs).total_weight:
                raise SystemExit(f"e2 cross-check failed: {family} n={n}")
            for name, fn in (("dp", dp), ("exhaustive", exhaustive)):
                timed_rows(w, "e2", family, n, SEED, name, fn, jobs, cfg.reps)
            log(f"e2 {family} n={n}")
    w.close()


def run_e3(cfg, out):
    fields = ["experiment", "scheme", "n", "seed", "greedy_count", "greedy_weight", "dp_count", "dp_weight", "gap"]
    w = Writer(out / "e3_value_gap.csv", fields)
    for scheme in WEIGHT_SCHEMES + ("heavy_over_light",):
        for n in cfg.e3_sizes:
            for s in range(cfg.e3_seeds):
                seed = SEED + s
                if scheme == "heavy_over_light":
                    jobs = heavy_over_light(n, seed)
                else:
                    jobs = with_weights(generate("random", n, seed), scheme, seed)
                g, d = greedy(jobs), dp(jobs)
                gap = (d.total_weight - g.total_weight) / d.total_weight if d.total_weight else 0.0
                w.row(experiment="e3", scheme=scheme, n=n, seed=seed, greedy_count=g.count,
                      greedy_weight=g.total_weight, dp_count=d.count, dp_weight=d.total_weight, gap=gap)
            log(f"e3 {scheme} n={n}")
    w.close()


def run_e4(cfg, out):
    w = Writer(out / "e4_sorting.csv", TIME_FIELDS)
    solvers = {"greedy": greedy_solve_sorted, "dp": dp_solve_sorted}
    for n in cfg.e4_sizes:
        base = with_weights(generate("random", n), "random")
        inputs = {"shuffled": base, "sorted": sorted_by_finish(base)}
        for ordering, jobs in inputs.items():
            for name, solve in solvers.items():
                family = f"random-{ordering}"
                timed_rows(w, "e4", family, n, SEED, name, sort_jobs, jobs, cfg.reps, phase="sort")
                ordered = sort_jobs(jobs)
                timed_rows(w, "e4", family, n, SEED, name, solve, ordered, cfg.reps, phase="solve")
        log(f"e4 n={n}")
    w.close()


def run_e5(cfg, out):
    fields = ["experiment", "family", "n", "seed", "algorithm", "rep", "peak_bytes"]
    w = Writer(out / "e5_memory.csv", fields)
    for n in cfg.e5_sizes:
        jobs = with_weights(generate("random", n), "random")
        for name, fn in (("greedy", greedy), ("dp", dp)):
            for rep in range(1, cfg.e5_reps + 1):
                w.row(experiment="e5", family="random", n=n, seed=SEED, algorithm=name, rep=rep,
                      peak_bytes=timing.peak_bytes(fn, jobs))
        log(f"e5 n={n}")
    w.close()


def run_mc(cfg, out):
    fields = ["k", "seed", "n", "greedy_k_count", "unit_opt_count", "greedy_k_weight",
              "iter_dp_weight", "opt_weight", "gap"]
    w = Writer(out / "multicore_gap.csv", fields)
    for k in (2, 3):
        for i in range(cfg.mc_instances):
            seed = SEED + i
            n = 6 + i % 7
            jobs = generate_small(n, seed)
            unit = [Job(j.id, j.start, j.finish, 1) for j in jobs]
            g, it, ex = greedy_k(jobs, k), iterated_dp(jobs, k), exhaustive_k(jobs, k)
            if not (is_feasible(jobs, it.chosen, it.core_of, k) and is_feasible(jobs, ex.chosen, ex.core_of, k)):
                raise SystemExit("mc: infeasible schedule")
            gap = (ex.total_weight - it.total_weight) / ex.total_weight if ex.total_weight else 0.0
            w.row(k=k, seed=seed, n=n, greedy_k_count=greedy_k(unit, k).count, unit_opt_count=exhaustive_k(unit, k).count,
                  greedy_k_weight=g.total_weight, iter_dp_weight=it.total_weight, opt_weight=ex.total_weight, gap=gap)
        log(f"mc k={k}")
    w.close()


def run_sweep(cfg, out):
    fields = ["contention", "seed", "bookings", "booked_minutes", "algorithm", "accepted", "value", "utilisation"]
    w = Writer(out / "contention_sweep.csv", fields)
    capacity = 3 * 1440
    for step in range(9):
        contention = 1.0 + 0.25 * step
        for s in range(cfg.sweep_seeds):
            day = generate_day(SEED + s, contention)
            jobs = [j for j, _ in day]
            booked = sum(j.finish - j.start for j in jobs)
            for name, fn in (("greedy-k", greedy_k), ("dp-iter", iterated_dp)):
                sched = fn(jobs, 3)
                if not is_feasible(jobs, sched.chosen, sched.core_of, 3):
                    raise SystemExit("sweep: infeasible schedule")
                minutes = sum(j.finish - j.start for j in jobs if j.id in set(sched.chosen))
                w.row(contention=contention, seed=SEED + s, bookings=len(jobs), booked_minutes=booked,
                      algorithm=name, accepted=sched.count, value=sched.total_weight, utilisation=minutes / capacity)
        log(f"sweep contention={contention}")
    w.close()


RUNNERS = {"e1": run_e1, "e2": run_e2, "e3": run_e3, "e4": run_e4, "e5": run_e5, "mc": run_mc, "sweep": run_sweep}


def main(argv=None):
    p = argparse.ArgumentParser(prog="bench")
    p.add_argument("experiment", choices=EXPERIMENTS + ("all",))
    p.add_argument("--uncontrolled", action="store_true")
    p.add_argument("--quick", action="store_true")
    p.add_argument("--out", default=None)
    args = p.parse_args(argv)
    chosen = EXPERIMENTS if args.experiment == "all" else (args.experiment,)
    needs_controls = any(e in TIMED for e in chosen)
    problems = env.controlled()
    if needs_controls and problems and not args.uncontrolled:
        print("refusing to write timed results to data/raw, machine is not controlled:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print("rerun with --uncontrolled to write scratch results instead", file=sys.stderr)
        return 2
    scratch = args.uncontrolled or args.quick
    out = Path(args.out) if args.out else (ROOT / "scratch/raw" if scratch else ROOT / "data/raw")
    os.sched_setaffinity(0, {PIN_CPU})
    cfg = Settings(args.quick)
    out.mkdir(parents=True, exist_ok=True)
    info = env.collect()
    info["benchmark"] = cfg.as_dict()
    info["controls_satisfied"] = not problems
    info["control_problems"] = problems
    (out.parent / "environment.json" if not scratch else out / "environment.json").write_text(json.dumps(info, indent=2) + "\n")
    for name in chosen:
        t0 = time.time()
        RUNNERS[name](cfg, out)
        log(f"{name} done in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
