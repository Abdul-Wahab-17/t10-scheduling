import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent.parent
COLORS = {"greedy": "#1f77b4", "dp": "#d62728", "exhaustive": "#2ca02c", "greedy-k": "#1f77b4", "dp-iter": "#d62728"}


def read(path):
    if not Path(path).exists():
        print(f"skip: {path} not found")
        return None
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def write_table(path, header, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def timed_medians(rows, key_fields):
    groups = defaultdict(list)
    for r in rows:
        if int(r["rep"]) >= 1:
            groups[tuple(r[f] if f != "n" else int(r[f]) for f in key_fields)].append(int(r["ns"]))
    return {k: statistics.median(v) for k, v in groups.items()}


def save(fig, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


def plot_e1(raw, res):
    rows = read(raw / "e1_runtime.csv")
    if rows is None:
        return
    med = timed_medians(rows, ("family", "n", "algorithm"))
    families = sorted({k[0] for k in med}, key=["random", "disjoint", "overlapping", "nested"].index)
    table = []
    for (family, n, algo), ns in sorted(med.items()):
        table.append([family, n, algo, ns / 1e6, ns / (n * math.log2(n))])
    write_table(res / "tables/e1_medians.csv", ["family", "n", "algorithm", "median_ms", "ns_per_n_log2_n"], table)
    for fname, ycol, ylabel, scale in (
        ("e1_runtime.png", 3, "Median time (ms)", "log"),
        ("e1_normalized.png", 4, "Median time / (n log2 n) (ns)", "linear"),
    ):
        fig, axes = plt.subplots(2, 2, figsize=(10, 7), sharex=True)
        for ax, family in zip(axes.flat, families):
            for algo in ("greedy", "dp"):
                pts = sorted((r[1], r[ycol]) for r in table if r[0] == family and r[2] == algo)
                ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
            ax.set_xscale("log")
            ax.set_yscale(scale)
            ax.set_title(f"{family} input")
            ax.set_xlabel("Input size n (jobs)")
            ax.set_ylabel(ylabel)
            ax.grid(True, which="both", alpha=0.3)
            ax.legend()
        save(fig, res / "figures" / fname)


def crossover(series_dp, series_ex):
    ns = sorted(series_dp)
    result = None
    for n in reversed(ns):
        if series_dp[n] < series_ex[n]:
            result = n
        else:
            break
    return result


def plot_e2(raw, res):
    rows = read(raw / "e2_exhaustive.csv")
    if rows is None:
        return
    med = timed_medians(rows, ("family", "n", "algorithm"))
    table, cross = [], []
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, family in zip(axes, ("random", "disjoint")):
        series = {a: {k[1]: v for k, v in med.items() if k[0] == family and k[2] == a} for a in ("dp", "exhaustive")}
        for algo, s in series.items():
            ns = sorted(s)
            ax.plot(ns, [s[n] / 1e6 for n in ns], marker="o", ms=3, color=COLORS[algo], label=algo)
            table += [[family, n, algo, s[n] / 1e6] for n in ns]
        c = crossover(series["dp"], series["exhaustive"])
        cross.append([family, c])
        if c is not None:
            ax.axvline(c, ls="--", color="gray", label=f"DP faster from n = {c}")
        ax.set_yscale("log")
        ax.set_title(f"{family} input")
        ax.set_xlabel("Input size n (jobs)")
        ax.set_ylabel("Median time (ms)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
    write_table(res / "tables/e2_medians.csv", ["family", "n", "algorithm", "median_ms"], sorted(table))
    write_table(res / "tables/e2_crossover.csv", ["family", "dp_faster_from_n"], cross)
    save(fig, res / "figures/e2_exhaustive.png")


def quantile(values, q):
    values = sorted(values)
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def plot_e3(raw, res):
    rows = read(raw / "e3_value_gap.csv")
    if rows is None:
        return
    groups = defaultdict(list)
    for r in rows:
        groups[(r["scheme"], int(r["n"]))].append(r)
    table = []
    for (scheme, n), rs in sorted(groups.items()):
        gaps = [float(r["gap"]) for r in rs]
        count_ratio = statistics.median(int(r["greedy_count"]) / int(r["dp_count"]) for r in rs)
        table.append([scheme, n, len(rs), statistics.median(gaps), quantile(gaps, 0.25), quantile(gaps, 0.75), count_ratio])
    write_table(res / "tables/e3_summary.csv",
                ["scheme", "n", "seeds", "median_gap", "q1_gap", "q3_gap", "median_greedy_over_dp_count"], table)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for scheme in dict.fromkeys(r[0] for r in table):
        pts = [r for r in table if r[0] == scheme]
        ns = [p[1] for p in pts]
        ax.plot(ns, [p[3] for p in pts], marker="o", ms=3, label=scheme)
        ax.fill_between(ns, [p[4] for p in pts], [p[5] for p in pts], alpha=0.2)
    ax.set_xscale("log")
    ax.set_xlabel("Input size n (jobs)")
    ax.set_ylabel("Value gap (DP - greedy) / DP")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(title="weight scheme")
    save(fig, res / "figures/e3_value_gap.png")


def plot_e4(raw, res):
    rows = read(raw / "e4_sorting.csv")
    if rows is None:
        return
    med = timed_medians(rows, ("family", "n", "algorithm", "phase"))
    table = []
    for (family, n, algo, phase), ns in sorted(med.items()):
        if phase != "sort":
            continue
        solve = med[(family, n, algo, "solve")]
        table.append([family.split("-")[1], algo, n, ns / 1e6, solve / 1e6, ns / (ns + solve)])
    write_table(res / "tables/e4_sort_share.csv", ["ordering", "algorithm", "n", "sort_ms", "solve_ms", "sort_share"], table)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for algo in ("greedy", "dp"):
        for ordering, ls in (("shuffled", "-"), ("sorted", "--")):
            pts = [r for r in table if r[0] == ordering and r[1] == algo]
            axes[0].plot([p[2] for p in pts], [p[5] for p in pts], ls=ls, marker="o", ms=3, color=COLORS[algo], label=f"{algo}, {ordering}")
            axes[1].plot([p[2] for p in pts], [p[3] for p in pts], ls=ls, marker="o", ms=3, color=COLORS[algo], label=f"{algo}, {ordering}")
    axes[0].set_ylabel("Sort share of total time")
    axes[1].set_ylabel("Median sort time (ms)")
    axes[1].set_yscale("log")
    for ax in axes:
        ax.set_xscale("log")
        ax.set_xlabel("Input size n (jobs)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
    save(fig, res / "figures/e4_sorting.png")


def plot_e5(raw, res):
    rows = read(raw / "e5_memory.csv")
    if rows is None:
        return
    groups = defaultdict(list)
    for r in rows:
        groups[(r["algorithm"], int(r["n"]))].append(int(r["peak_bytes"]))
    table = [[a, n, statistics.median(v), statistics.median(v) / n] for (a, n), v in sorted(groups.items())]
    write_table(res / "tables/e5_memory.csv", ["algorithm", "n", "peak_bytes", "bytes_per_job"], table)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for algo in ("greedy", "dp"):
        pts = [r for r in table if r[0] == algo]
        axes[0].plot([p[1] for p in pts], [p[2] / 2**20 for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
        axes[1].plot([p[1] for p in pts], [p[3] for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
    axes[0].set_yscale("log")
    axes[0].set_ylabel("Peak allocated memory (MiB)")
    axes[1].set_ylabel("Peak allocated memory per job (bytes)")
    for ax in axes:
        ax.set_xscale("log")
        ax.set_xlabel("Input size n (jobs)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend()
    save(fig, res / "figures/e5_memory.png")


def plot_mc(raw, res):
    rows = read(raw / "multicore_gap.csv")
    if rows is None:
        return
    table = []
    for k in sorted({int(r["k"]) for r in rows}):
        rs = [r for r in rows if int(r["k"]) == k]
        gaps = [float(r["gap"]) for r in rs]
        table.append([
            k, len(rs),
            sum(1 for r in rs if r["greedy_k_count"] == r["unit_opt_count"]),
            sum(1 for g in gaps if g == 0.0),
            max(gaps), statistics.mean(gaps),
            min((int(r["n"]) for r in rs if float(r["gap"]) > 0), default=""),
        ])
    write_table(res / "tables/multicore_gap_summary.csv",
                ["k", "instances", "greedy_k_count_optimal", "iter_dp_optimal", "max_gap", "mean_gap", "smallest_n_with_gap"], table)
    print("wrote multicore_gap_summary.csv")


def plot_sweep(raw, res):
    rows = read(raw / "contention_sweep.csv")
    if rows is None:
        return
    groups = defaultdict(list)
    for r in rows:
        groups[(float(r["contention"]), r["algorithm"])].append(r)
    table = []
    for (c, algo), rs in sorted(groups.items()):
        for col in ("accepted", "value", "utilisation"):
            pass
        vals = {col: [float(r[col]) for r in rs] for col in ("accepted", "value", "utilisation")}
        table.append([c, algo, len(rs), int(statistics.median(float(r["bookings"]) for r in rs)),
                      statistics.median(vals["accepted"]), statistics.median(vals["value"]),
                      quantile(vals["value"], 0.25), quantile(vals["value"], 0.75), statistics.median(vals["utilisation"])])
    write_table(res / "tables/contention_summary.csv",
                ["contention", "algorithm", "seeds", "median_bookings", "median_accepted", "median_value",
                 "q1_value", "q3_value", "median_utilisation"], table)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for algo in ("greedy-k", "dp-iter"):
        pts = [r for r in table if r[1] == algo]
        cs = [p[0] for p in pts]
        axes[0].plot(cs, [p[4] for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
        axes[1].plot(cs, [p[5] for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
        axes[1].fill_between(cs, [p[6] for p in pts], [p[7] for p in pts], color=COLORS[algo], alpha=0.2)
        axes[2].plot(cs, [p[8] for p in pts], marker="o", ms=3, color=COLORS[algo], label=algo)
    axes[0].set_ylabel("Accepted bookings (count)")
    axes[1].set_ylabel("Accepted value (priority x minutes)")
    axes[2].set_ylabel("Core utilisation (fraction of 3 x 1440 min)")
    for ax in axes:
        ax.set_xlabel("Contention (booked minutes / capacity)")
        ax.grid(True, alpha=0.3)
        ax.legend()
    save(fig, res / "figures/sweep_count_value.png")


def plot_case(case_dir, res):
    plan = read(case_dir / "plan.csv")
    execution = read(case_dir / "execution.csv")
    if not plan or not execution:
        return None
    summary = json.loads((case_dir / "summary.json").read_text())
    validation = json.loads((case_dir / "validation.json").read_text()) if (case_dir / "validation.json").exists() else {}
    unit_ns = summary["time_unit_s"] * 1e9
    t0 = summary["t0_ns"]
    cores = sorted({int(r["core"]) for r in execution})
    fig, ax = plt.subplots(figsize=(11, 0.9 * len(cores) + 1.8))
    for i, core in enumerate(cores):
        for r in plan:
            if int(r["core"]) == core:
                ax.barh(i + 0.18, int(r["finish"]) - int(r["start"]), left=int(r["start"]), height=0.3,
                        color="#9ecae1", edgecolor="white", label="planned" if i == 0 and r is plan[0] else None)
        for r in execution:
            if int(r["core"]) == core:
                a, b = (int(r["proc_start_ns"]) - t0) / unit_ns, (int(r["proc_stop_ns"]) - t0) / unit_ns
                ax.barh(i - 0.18, b - a, left=a, height=0.3, color="#d62728", edgecolor="white")
    ax.add_patch(plt.Rectangle((0, 0), 0, 0, color="#d62728", label="executed (container process)"))
    ax.set_yticks(range(len(cores)))
    ax.set_yticklabels([f"core {c + 1}" for c in cores])
    ax.set_xlabel("Time since replay start (booking minutes = seconds)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
    ax.grid(True, axis="x", alpha=0.3)
    save(fig, res / f"figures/gantt_{case_dir.name}.png")
    delays = [(int(r["proc_start_ns"]) - int(r["planned_start_ns"])) / 1e6 for r in execution]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(delays, bins=30, color="#d62728")
    ax.set_xlabel("Start delay: process start minus planned start (ms)")
    ax.set_ylabel("Containers (count)")
    ax.grid(True, alpha=0.3)
    save(fig, res / f"figures/start_delay_{case_dir.name}.png")
    return [case_dir.name, summary["algorithm"], summary["bookings"], summary["accepted"], summary["planned_value"],
            validation.get("executed_value", ""), "pass" if validation.get("passed") else "fail" if validation else "not validated",
            statistics.median(delays), quantile(delays, 0.95), max(delays)]


def plot_cases(cases, res):
    rows = []
    for d in sorted(p for p in cases.iterdir() if p.is_dir()) if cases.exists() else []:
        row = plot_case(d, res)
        if row:
            rows.append(row)
    if rows:
        write_table(res / "tables/case_study_summary.csv",
                    ["run", "algorithm", "bookings", "accepted", "planned_value", "executed_value", "validation",
                     "start_delay_median_ms", "start_delay_p95_ms", "start_delay_max_ms"], rows)


def main(argv=None):
    p = argparse.ArgumentParser(prog="plots")
    p.add_argument("--raw", default=str(ROOT / "data/raw"))
    p.add_argument("--cases", default=str(ROOT / "data/case_study"))
    p.add_argument("--results", default=str(ROOT / "results"))
    args = p.parse_args(argv)
    raw, res = Path(args.raw), Path(args.results)
    for fn in (plot_e1, plot_e2, plot_e3, plot_e4, plot_e5, plot_mc, plot_sweep):
        fn(raw, res)
    plot_cases(Path(args.cases), res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
