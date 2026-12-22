import argparse
import csv
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import docker
from docker.errors import ImageNotFound

from t10 import algorithms, env
from t10.model import is_feasible, load_jobs

ROOT = Path(__file__).parent.parent
IMAGE = "t10-task"
RUN_LABEL = "t10.run"
CREATE_AHEAD_S = 3.0
EXEC_FIELDS = [
    "run_id", "job_id", "core", "cpuset", "planned_s", "planned_f", "planned_start_ns", "deadline_ns",
    "start_requested_ns", "docker_started_at", "docker_finished_at", "proc_start_ns", "proc_stop_ns",
    "ops", "exit_code", "cpuset_actual", "error",
]


# Core 0's pair stays with the gateway; workers get the remaining hyperthread pairs.
def worker_cpusets(cores):
    pairs = env.collect()["sibling_pairs"]
    if cores > len(pairs) - 1:
        raise SystemExit(f"need {cores + 1} physical cores, machine has {len(pairs)}")
    return pairs[0], pairs[1:1 + cores]


def parse_cpus(spec):
    return {int(c) for c in spec.split(",")}


def ensure_image(client, image):
    try:
        client.images.get(image)
    except ImageNotFound:
        client.images.build(path=str(ROOT / "src/task"), tag=image)


def run_job(client, ctx, job, core, cpuset, results):
    unit_ns = ctx["unit_ns"]
    start_ns = ctx["t0_ns"] + int(job.start * unit_ns)
    deadline_ns = ctx["t0_ns"] + int(job.finish * unit_ns)
    row = {
        "run_id": ctx["run_id"], "job_id": job.id, "core": core, "cpuset": cpuset,
        "planned_s": job.start, "planned_f": job.finish, "planned_start_ns": start_ns,
        "deadline_ns": deadline_ns, "error": "",
    }
    stop = ctx["stop"]

    def sleep_until(ns):
        delay = (ns - time.time_ns()) / 1e9
        return delay > 0 and stop.wait(delay)

    try:
        if sleep_until(start_ns - int(CREATE_AHEAD_S * 1e9)):
            return
        container = client.containers.create(
            ctx["image"],
            environment={"DEADLINE_NS": str(deadline_ns)},
            cpuset_cpus=cpuset,
            labels={RUN_LABEL: ctx["run_id"], "t10.job": job.id, "t10.core": str(core)},
            network_mode="none",
            name=f"t10-{ctx['run_id']}-{job.id}",
        )
        with ctx["lock"]:
            ctx["created"].append(job.id)
        if sleep_until(start_ns):
            return
        row["start_requested_ns"] = time.time_ns()
        container.start()
        if sleep_until(deadline_ns + 500_000_000):
            return
        row["exit_code"] = container.wait(timeout=60)["StatusCode"]
        container.reload()
        state = container.attrs["State"]
        row["docker_started_at"] = state["StartedAt"]
        row["docker_finished_at"] = state["FinishedAt"]
        row["cpuset_actual"] = container.attrs["HostConfig"]["CpusetCpus"]
        payload = json.loads(container.logs().decode().strip().splitlines()[-1])
        row["proc_start_ns"] = payload["start_ns"]
        row["proc_stop_ns"] = payload["stop_ns"]
        row["ops"] = payload["ops"]
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    with ctx["lock"]:
        results.append(row)


def remove_containers(client, run_id=None):
    label = RUN_LABEL if run_id is None else f"{RUN_LABEL}={run_id}"
    removed = 0
    for c in client.containers.list(all=True, filters={"label": label}):
        c.remove(force=True)
        removed += 1
    return removed


def run(args):
    out_dir = Path(args.out) / args.run_id
    if out_dir.exists():
        raise SystemExit(f"{out_dir} already exists")
    jobs = load_jobs(args.bookings)
    reserved, cpusets = worker_cpusets(args.cores)
    os.sched_setaffinity(0, parse_cpus(reserved))
    client = docker.from_env()
    ensure_image(client, args.image)
    t_solve = time.perf_counter_ns()
    schedule = algorithms.run(args.algorithm, jobs, args.cores)
    solve_ns = time.perf_counter_ns() - t_solve
    if not is_feasible(jobs, schedule.chosen, schedule.core_of, args.cores):
        raise SystemExit("solver returned an infeasible schedule")
    by_id = {j.id: j for j in jobs}
    accepted = sorted((by_id[i] for i in schedule.chosen), key=lambda j: (schedule.core_of[j.id], j.start))
    out_dir.mkdir(parents=True)
    shutil.copy(args.bookings, out_dir / "bookings.csv")
    with open(out_dir / "plan.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "start", "finish", "weight", "core", "cpuset"])
        for j in accepted:
            w.writerow([j.id, j.start, j.finish, j.weight, schedule.core_of[j.id], cpusets[schedule.core_of[j.id]]])
    ctx = {
        "run_id": args.run_id, "image": args.image, "unit_ns": args.time_unit * 1e9,
        "t0_ns": time.time_ns() + int(args.lead * 1e9), "stop": threading.Event(),
        "lock": threading.Lock(), "created": [],
    }
    results = []
    threads = [
        threading.Thread(target=run_job, args=(client, ctx, j, schedule.core_of[j.id], cpusets[schedule.core_of[j.id]], results))
        for j in accepted
    ]
    print(f"{args.algorithm}: {schedule.count}/{len(jobs)} accepted, value {schedule.total_weight}, solve {solve_ns / 1e6:.2f} ms")
    print(f"replay starts in {args.lead:.0f} s and lasts about {max(j.finish for j in accepted) * args.time_unit:.0f} s")
    try:
        for t in threads:
            t.start()
        for t in threads:
            while t.is_alive():
                t.join(0.5)
    finally:
        ctx["stop"].set()
        for t in threads:
            t.join()
        remove_containers(client, args.run_id)
    results.sort(key=lambda r: r["planned_start_ns"])
    with open(out_dir / "execution.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=EXEC_FIELDS)
        w.writeheader()
        for r in results:
            w.writerow(r)
    summary = {
        "run_id": args.run_id, "algorithm": args.algorithm, "cores": args.cores, "cpusets": cpusets,
        "gateway_cpus": reserved, "bookings": len(jobs), "accepted": schedule.count,
        "rejected_ids": sorted(set(by_id) - set(schedule.chosen)), "planned_count": schedule.count,
        "planned_value": schedule.total_weight, "solve_ns": solve_ns, "t0_ns": ctx["t0_ns"],
        "lead_s": args.lead, "time_unit_s": args.time_unit, "image": args.image,
        "image_id": client.images.get(args.image).id, "containers_created": sorted(ctx["created"]),
        "environment": env.collect(),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    failed = [r["job_id"] for r in results if r["error"]]
    print(f"wrote {out_dir}" + (f", {len(failed)} jobs errored" if failed else ""))
    return 1 if failed else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="gateway")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--bookings", required=True)
    r.add_argument("--algorithm", required=True, choices=sorted(algorithms.MULTI))
    r.add_argument("--cores", type=int, default=3)
    r.add_argument("--run-id", required=True)
    r.add_argument("--lead", type=float, default=6.0)
    r.add_argument("--time-unit", type=float, default=1.0)
    r.add_argument("--out", default=str(ROOT / "data/case_study"))
    r.add_argument("--image", default=IMAGE)
    c = sub.add_parser("cleanup")
    c.add_argument("--run-id", default=None)
    args = p.parse_args(argv)
    if args.command == "cleanup":
        print(f"removed {remove_containers(docker.from_env(), args.run_id)} containers")
        return 0
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
