import heapq

from .model import Schedule
from .single import dp, sort_jobs

EXHAUSTIVE_K_LIMIT = 20
NEG_INF = float("-inf")


# Free core idle longest; ties go to the lowest index.
def _pick_core(last, start):
    free = [c for c in range(len(last)) if last[c] <= start]
    if not free:
        return None
    return max(free, key=lambda c: (last[c], -c))


def greedy_k(jobs, k):
    last = [NEG_INF] * k
    core_of = {}
    picked = []
    for job in sort_jobs(jobs):
        core = _pick_core(last, job.start)
        if core is not None:
            last[core] = job.finish
            core_of[job.id] = core
            picked.append(job)
    return Schedule.of(picked, core_of)


def iterated_dp(jobs, k):
    remaining = list(jobs)
    core_of = {}
    picked = []
    for core in range(k):
        chosen = set(dp(remaining).chosen)
        for job in remaining:
            if job.id in chosen:
                core_of[job.id] = core
                picked.append(job)
        remaining = [j for j in remaining if j.id not in chosen]
    return Schedule.of(picked, core_of)


def _partition(chosen_by_start, k):
    last = [NEG_INF] * k
    core_of = {}
    for job in chosen_by_start:
        core = _pick_core(last, job.start)
        last[core] = job.finish
        core_of[job.id] = core
    return core_of


def exhaustive_k(jobs, k):
    ordered = sorted(jobs, key=lambda j: (j.start, j.finish, j.id))
    n = len(ordered)
    if n > EXHAUSTIVE_K_LIMIT:
        raise ValueError(f"exhaustive_k is capped at n = {EXHAUSTIVE_K_LIMIT}, got {n}")
    best_weight = -1
    best_mask = 0
    for mask in range(1 << n):
        ends = []
        total = 0
        feasible = True
        bits = mask
        i = 0
        while bits:
            if bits & 1:
                job = ordered[i]
                while ends and ends[0] <= job.start:
                    heapq.heappop(ends)
                if len(ends) >= k:
                    feasible = False
                    break
                heapq.heappush(ends, job.finish)
                total += job.weight
            bits >>= 1
            i += 1
        if feasible and total > best_weight:
            best_weight = total
            best_mask = mask
    chosen = [ordered[i] for i in range(n) if best_mask >> i & 1]
    return Schedule.of(chosen, _partition(chosen, k))
