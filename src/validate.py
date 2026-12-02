import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from t10.model import is_feasible, load_jobs

ROOT = Path(__file__).parent.parent


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))] if values else None


def spread(values):
    if not values:
        return None
    return {"min": min(values), "median": statistics.median(values), "p95": percentile(values, 0.95), "max": max(values)}


def validate_run(run_dir, tolerance_ms=20.0):
    run_dir = Path(run_dir)
    summary = json.loads((run_dir / "summary.json").read_text())
    bookings = load_jobs(run_dir / "bookings.csv")
    by_id = {j.id: j for j in bookings}
    plan = read_csv(run_dir / "plan.csv")
    execution = read_csv(run_dir / "execution.csv")
    k = summary["cores"]
    accepted = [r["id"] for r in plan]
    core_of = {r["id"]: int(r["core"]) for r in plan}
    cpuset_of = {r["id"]: r["cpuset"] for r in plan}
    checks = {}

    def check(name, ok, detail=""):
        checks[name] = {"passed": bool(ok), "detail": detail}

    check("plan_feasible", is_feasible(bookings, accepted, core_of, k), f"{len(accepted)} accepted on {k} cores")
    check("plan_covers_all_bookings",
          set(accepted) | set(summary["rejected_ids"]) == set(by_id) and not set(accepted) & set(summary["rejected_ids"]),
          f"{len(accepted)} accepted + {len(summary['rejected_ids'])} rejected of {len(by_id)}")
    check("containers_match_plan", sorted(summary["containers_created"]) == sorted(accepted),
          f"{len(summary['containers_created'])} containers created, {len(accepted)} accepted")
    executed_ids = [r["job_id"] for r in execution]
    check("one_execution_per_accepted", sorted(executed_ids) == sorted(accepted) and len(set(executed_ids)) == len(executed_ids),
          f"{len(executed_ids)} executions")
    ran = [r for r in execution if r["job_id"] in by_id]
    check("cpuset_matches_plan", all(r["cpuset_actual"] == cpuset_of.get(r["job_id"]) for r in ran),
          "container HostConfig.CpusetCpus equals planned cpuset")
    ok_rows = [r for r in ran if not r["error"] and r["exit_code"] == "0" and r["ops"] and int(r["ops"]) > 0
               and r["proc_start_ns"] and r["proc_stop_ns"]]
    check("all_exited_ok", len(ok_rows) == len(ran) == len(accepted),
          f"{len(ok_rows)} of {len(accepted)} exited 0 with work done")
    delays = [(int(r["proc_start_ns"]) - int(r["planned_start_ns"])) / 1e6 for r in ok_rows]
    overruns = [(int(r["proc_stop_ns"]) - int(r["deadline_ns"])) / 1e6 for r in ok_rows]
    check("started_after_planned_start", all(d >= 0 for d in delays), f"min delay {min(delays) if delays else None} ms")
    check("stopped_by_deadline", all(o <= tolerance_ms for o in overruns),
          f"max overrun {max(overruns) if overruns else None} ms, tolerance {tolerance_ms} ms")
    lanes = defaultdict(list)
    for r in ok_rows:
        lanes[int(r["core"])].append((int(r["proc_start_ns"]), int(r["proc_stop_ns"]), r["job_id"]))
    gaps, overlaps = [], []
    for core, spans in lanes.items():
        spans.sort()
        for a, b in zip(spans, spans[1:]):
            gaps.append((b[0] - a[1]) / 1e6)
            if b[0] < a[1]:
                overlaps.append((core, a[2], b[2]))
    check("no_overlap_per_core", not overlaps, f"overlaps {overlaps}" if overlaps else f"min gap {min(gaps) if gaps else None} ms")
    executed_value = sum(by_id[r["job_id"]].weight for r in ok_rows)
    check("value_matches_plan", executed_value == summary["planned_value"] and len(ok_rows) == summary["planned_count"],
          f"executed value {executed_value} vs planned {summary['planned_value']}, count {len(ok_rows)} vs {summary['planned_count']}")
    result = {
        "run_id": summary["run_id"], "algorithm": summary["algorithm"], "passed": all(c["passed"] for c in checks.values()),
        "checks": checks, "planned_value": summary["planned_value"], "planned_count": summary["planned_count"],
        "executed_value": executed_value, "executed_count": len(ok_rows),
        "start_delay_ms": spread(delays), "deadline_overrun_ms": spread(overruns), "same_core_gap_ms": spread(gaps),
        "tolerance_ms": tolerance_ms,
    }
    (run_dir / "validation.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main(argv=None):
    p = argparse.ArgumentParser(prog="validate")
    p.add_argument("--run", required=True)
    p.add_argument("--root", default=str(ROOT / "data/case_study"))
    p.add_argument("--tolerance-ms", type=float, default=20.0)
    args = p.parse_args(argv)
    result = validate_run(Path(args.root) / args.run, args.tolerance_ms)
    for name, c in result["checks"].items():
        print(f"{'PASS' if c['passed'] else 'FAIL'}  {name}: {c['detail']}")
    print(f"start delay ms: {result['start_delay_ms']}")
    print("ALL CHECKS PASSED" if result["passed"] else "VALIDATION FAILED")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
