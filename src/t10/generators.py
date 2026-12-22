import csv
import random
from pathlib import Path

from .model import Job

SEED = 20261202
FAMILIES = ("random", "disjoint", "overlapping", "nested")
WEIGHT_SCHEMES = ("equal", "length", "random")
MAX_LENGTH = 20
HEAVY_RATIO = 2
DAY_MINUTES = 1440


def _rng(*parts):
    return random.Random(":".join(str(p) for p in parts))


def generate(family, n, seed=SEED):
    rng = _rng(family, n, seed)
    if family == "random":
        span = max(4 * n, 8)
        spans = []
        for _ in range(n):
            s = rng.randrange(span)
            spans.append((s, s + rng.randint(1, MAX_LENGTH)))
    elif family == "disjoint":
        spans = []
        cursor = 0
        for _ in range(n):
            s = cursor + rng.randint(0, 2)
            f = s + rng.randint(1, 3)
            spans.append((s, f))
            cursor = f
    elif family == "overlapping":
        spans = [(rng.randint(0, n), n + 1 + rng.randint(0, n)) for _ in range(n)]
    elif family == "nested":
        spans = [(i, 2 * n - i) for i in range(n)]
    else:
        raise ValueError(f"unknown family {family!r}")
    jobs = [Job(f"j{i}", s, f, 1) for i, (s, f) in enumerate(spans)]
    rng.shuffle(jobs)
    return jobs


def with_weights(jobs, scheme, seed=SEED):
    rng = _rng("weights", scheme, len(jobs), seed)
    if scheme == "equal":
        return [Job(j.id, j.start, j.finish, 1) for j in jobs]
    if scheme == "length":
        return [Job(j.id, j.start, j.finish, j.finish - j.start) for j in jobs]
    if scheme == "random":
        return [Job(j.id, j.start, j.finish, rng.randint(1, 100)) for j in jobs]
    raise ValueError(f"unknown weight scheme {scheme!r}")


# One long job of weight 2(n-1) over n-1 unit jobs: greedy takes the unit jobs and collects half.
def heavy_over_light(n, seed=SEED):
    if n < 2:
        raise ValueError("heavy_over_light needs n >= 2")
    rng = _rng("heavy", n, seed)
    jobs = [Job(f"j{i}", i, i + 1, 1) for i in range(n - 1)]
    jobs.append(Job(f"j{n - 1}", 0, n - 1, HEAVY_RATIO * (n - 1)))
    rng.shuffle(jobs)
    return jobs


def generate_small(n, seed, horizon=30):
    rng = _rng("small", n, seed, horizon)
    jobs = []
    for i in range(n):
        s = rng.randrange(horizon)
        jobs.append(Job(f"j{i}", s, s + rng.randint(1, 15), rng.randint(1, 20)))
    return jobs


def generate_day(seed, contention, cores=3, horizon=DAY_MINUTES):
    rng = _rng("day", seed, contention, cores, horizon)
    target = contention * cores * horizon
    rows = []
    booked = 0
    while booked < target:
        r = rng.random()
        if r < 0.80:
            length, priority = rng.randint(5, 30), rng.choice((1, 1, 1, 2))
        elif r < 0.95:
            length, priority = rng.randint(30, 90), rng.choice((2, 2, 3))
        else:
            length, priority = rng.randint(120, 360), 3
        if rng.random() < 0.75:
            start = int(rng.gauss(660, 180))
        else:
            start = rng.randrange(horizon)
        start = min(max(start, 0), horizon - length)
        rows.append((start, start + length, priority))
        booked += length
    rows.sort()
    return [
        (Job(f"B{i + 1:04d}", s, f, priority * (f - s)), priority)
        for i, (s, f, priority) in enumerate(rows)
    ]


def save_bookings(path, bookings):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "start", "finish", "weight", "priority"])
        for job, priority in bookings:
            writer.writerow([job.id, job.start, job.finish, job.weight, priority])


def sorted_by_finish(jobs):
    return sorted(jobs, key=lambda j: (j.finish, j.start, j.id))


FIFTEEN_SEED = 1


def generate_fifteen(seed=FIFTEEN_SEED):
    rng = random.Random(f"fifteen:{seed}")
    rows = []
    for _ in range(15):
        length = rng.randint(3, 25)
        start = rng.randint(0, 60 - length)
        rows.append((start, start + length, rng.choice((1, 1, 2, 3))))
    rows.sort()
    return [
        (Job(f"K{i + 1:02d}", s, f, priority * (f - s)), priority)
        for i, (s, f, priority) in enumerate(rows)
    ]
