import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from t10 import algorithms, timing
from t10.model import is_feasible, load_jobs


def parse_args(argv):
    p = argparse.ArgumentParser(prog="run_algorithm")
    p.add_argument("--algorithm", required=True, choices=algorithms.NAMES)
    p.add_argument("--input", required=True)
    p.add_argument("--cores", type=int, default=3)
    p.add_argument("--reps", type=int, default=7)
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--json", action="store_true")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    jobs = load_jobs(args.input)
    k = args.cores if algorithms.is_multi(args.algorithm) else 1

    def solve(js):
        return algorithms.run(args.algorithm, js, k)

    result = solve(jobs)
    if not is_feasible(jobs, result.chosen, result.core_of, k):
        print("internal error: schedule is infeasible", file=sys.stderr)
        return 1
    _, samples = timing.measure(solve, jobs, reps=args.reps, warmup=args.warmup)
    report = {
        "algorithm": args.algorithm,
        "input": args.input,
        "n": len(jobs),
        "cores": k,
        "count": result.count,
        "total_weight": result.total_weight,
        "chosen": list(result.chosen),
        "core_of": result.core_of,
        "median_time_ms": timing.median_ns(samples) / 1e6,
        "warmup_runs": args.warmup,
        "timed_runs": args.reps,
        "peak_memory_kib": timing.peak_bytes(solve, jobs) / 1024,
    }
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"algorithm        {report['algorithm']}")
    print(f"input            {report['input']}")
    print(f"n                {report['n']}")
    print(f"cores            {report['cores']}")
    print(f"count            {report['count']}")
    print(f"total_weight     {report['total_weight']}")
    print(f"chosen           {' '.join(report['chosen'])}")
    if report["core_of"]:
        print("core_of          " + " ".join(f"{i}:{c}" for i, c in sorted(report["core_of"].items())))
    print(f"median_time_ms   {report['median_time_ms']:.6f}  ({args.warmup} warm-up + {args.reps} timed)")
    print(f"peak_memory_kib  {report['peak_memory_kib']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
