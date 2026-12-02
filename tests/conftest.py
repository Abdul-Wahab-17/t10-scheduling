import random
from pathlib import Path

import pytest

from t10.model import Job

INPUTS = Path(__file__).parent / "inputs"


@pytest.fixture
def inputs():
    return INPUTS


def random_jobs(rng, n, horizon=40, max_len=15, max_weight=10):
    jobs = []
    for i in range(n):
        s = rng.randint(0, horizon)
        jobs.append(Job(f"j{i}", s, s + rng.randint(1, max_len), rng.randint(0, max_weight)))
    return jobs


def make(*rows):
    return [Job(f"j{i}", s, f, w) for i, (s, f, w) in enumerate(rows)]
