from bisect import bisect_right

from .model import Schedule

EXHAUSTIVE_LIMIT = 25


def sort_jobs(jobs):
    return sorted(jobs, key=lambda j: (j.finish, j.start, j.id))


def greedy_solve_sorted(ordered):
    picked = []
    last_finish = None
    for job in ordered:
        if last_finish is None or job.start >= last_finish:
            picked.append(job)
            last_finish = job.finish
    return Schedule.of(picked)


def greedy(jobs):
    return greedy_solve_sorted(sort_jobs(jobs))


def dp_solve_sorted(ordered):
    n = len(ordered)
    finishes = [j.finish for j in ordered]
    # p[j]: how many earlier jobs finish by the time job j starts.
    p = [bisect_right(finishes, ordered[j].start, 0, j) for j in range(n)]
    opt = [0] * (n + 1)
    for j in range(n):
        take = ordered[j].weight + opt[p[j]]
        opt[j + 1] = take if take >= opt[j] else opt[j]
    picked = []
    j = n
    while j > 0:
        if ordered[j - 1].weight + opt[p[j - 1]] >= opt[j - 1]:
            picked.append(ordered[j - 1])
            j = p[j - 1]
        else:
            j -= 1
    picked.reverse()
    return Schedule.of(picked)


def dp(jobs):
    return dp_solve_sorted(sort_jobs(jobs))


def exhaustive(jobs):
    ordered = sort_jobs(jobs)
    n = len(ordered)
    if n > EXHAUSTIVE_LIMIT:
        raise ValueError(f"exhaustive search is capped at n = {EXHAUSTIVE_LIMIT}, got {n}")
    starts = [j.start for j in ordered]
    finishes = [j.finish for j in ordered]
    weights = [j.weight for j in ordered]
    best_weight = -1
    best_mask = 0
    for mask in range(1 << n):
        last_finish = None
        total = 0
        feasible = True
        bits = mask
        i = 0
        while bits:
            if bits & 1:
                if last_finish is not None and starts[i] < last_finish:
                    feasible = False
                    break
                last_finish = finishes[i]
                total += weights[i]
            bits >>= 1
            i += 1
        if feasible and total > best_weight:
            best_weight = total
            best_mask = mask
    return Schedule.of(ordered[i] for i in range(n) if best_mask >> i & 1)
