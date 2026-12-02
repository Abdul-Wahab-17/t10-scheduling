import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Job:
    id: str
    start: int
    finish: int
    weight: int

    def __post_init__(self):
        for name in ("start", "finish", "weight"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"job {self.id}: {name} must be an integer, got {value!r}")
        if self.start >= self.finish:
            raise ValueError(f"job {self.id}: start {self.start} must be below finish {self.finish}")
        if self.weight < 0:
            raise ValueError(f"job {self.id}: weight {self.weight} must be non-negative")


@dataclass(frozen=True)
class Schedule:
    chosen: tuple
    count: int
    total_weight: int
    core_of: dict = None

    @classmethod
    def of(cls, jobs, core_of=None):
        jobs = list(jobs)
        return cls(tuple(j.id for j in jobs), len(jobs), sum(j.weight for j in jobs), core_of)


def validate_jobs(jobs):
    ids = [j.id for j in jobs]
    if len(set(ids)) != len(ids):
        raise ValueError("job ids must be unique")
    return jobs


def load_jobs(path):
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        missing = {"id", "start", "finish", "weight"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path}: missing columns {sorted(missing)}")
        jobs = []
        for line, row in enumerate(reader, start=2):
            try:
                jobs.append(Job(row["id"], int(row["start"]), int(row["finish"]), int(row["weight"])))
            except ValueError as exc:
                raise ValueError(f"{path}:{line}: {exc}") from exc
    return validate_jobs(jobs)


def save_jobs(path, jobs):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "start", "finish", "weight"])
        for j in jobs:
            writer.writerow([j.id, j.start, j.finish, j.weight])


def is_feasible(jobs, chosen, core_of=None, k=1):
    by_id = {j.id: j for j in jobs}
    if len(by_id) != len(jobs):
        return False
    if len(set(chosen)) != len(chosen) or any(c not in by_id for c in chosen):
        return False
    if core_of is None:
        if k != 1:
            raise ValueError("core_of is required when k > 1")
        core_of = dict.fromkeys(chosen, 0)
    lanes = {}
    for c in chosen:
        core = core_of.get(c)
        if core is None or not 0 <= core < k:
            return False
        lanes.setdefault(core, []).append(by_id[c])
    for lane in lanes.values():
        lane.sort(key=lambda j: (j.start, j.finish))
        for a, b in zip(lane, lane[1:]):
            if b.start < a.finish:
                return False
    return True
