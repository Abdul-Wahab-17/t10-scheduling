from .multi import exhaustive_k, greedy_k, iterated_dp
from .single import dp, exhaustive, greedy

SINGLE = {"greedy": greedy, "dp": dp, "exhaustive": exhaustive}
MULTI = {"greedy-k": greedy_k, "dp-iter": iterated_dp, "exhaustive-k": exhaustive_k}
NAMES = tuple(SINGLE) + tuple(MULTI)


def is_multi(name):
    return name in MULTI


def run(name, jobs, k=1):
    if name in SINGLE:
        return SINGLE[name](jobs)
    if name in MULTI:
        return MULTI[name](jobs, k)
    raise ValueError(f"unknown algorithm {name!r}")
