import random

import pytest

from t10.model import Job, is_feasible
from t10.multi import exhaustive_k, greedy_k, iterated_dp
from t10.single import dp, exhaustive, greedy

from conftest import make, random_jobs


def dense_jobs(rng, n):
    jobs = []
    for i in range(n):
        s = rng.randint(0, 15)
        jobs.append(Job(f"j{i}", s, s + rng.randint(1, 10), rng.randint(0, 20)))
    return jobs


def unit(jobs):
    return [Job(j.id, j.start, j.finish, 1) for j in jobs]


def test_k1_matches_single_core():
    rng = random.Random(1)
    for _ in range(100):
        jobs = random_jobs(rng, rng.randint(0, 11))
        assert greedy_k(jobs, 1).count == greedy(jobs).count
        assert iterated_dp(jobs, 1).total_weight == dp(jobs).total_weight
        assert exhaustive_k(jobs, 1).total_weight == exhaustive(jobs).total_weight


@pytest.mark.parametrize("k", [1, 2, 3])
def test_greedy_k_count_matches_exhaustive_k(k):
    rng = random.Random(100 + k)
    for trial in range(300):
        jobs = unit(dense_jobs(rng, rng.randint(0, 11)))
        g, e = greedy_k(jobs, k), exhaustive_k(jobs, k)
        assert g.count == e.count, (trial, jobs)
        assert is_feasible(jobs, g.chosen, g.core_of, k)


@pytest.mark.parametrize("k", [2, 3])
def test_iterated_dp_feasible_and_never_above_optimum(k):
    rng = random.Random(200 + k)
    for trial in range(300):
        jobs = dense_jobs(rng, rng.randint(0, 11))
        it, ex = iterated_dp(jobs, k), exhaustive_k(jobs, k)
        assert is_feasible(jobs, it.chosen, it.core_of, k)
        assert is_feasible(jobs, ex.chosen, ex.core_of, k)
        assert it.total_weight <= ex.total_weight, (trial, jobs)


def test_exhaustive_k_assigns_valid_cores():
    rng = random.Random(3)
    for _ in range(100):
        jobs = dense_jobs(rng, rng.randint(0, 10))
        for k in (2, 3):
            e = exhaustive_k(jobs, k)
            assert is_feasible(jobs, e.chosen, e.core_of, k)
            assert set(e.core_of.values()) <= set(range(k))


def test_three_overlapping_jobs_need_three_cores():
    jobs = make((0, 10, 1), (2, 12, 1), (4, 14, 1))
    assert greedy_k(jobs, 1).count == 1
    assert greedy_k(jobs, 2).count == 2
    assert greedy_k(jobs, 3).count == 3
    assert exhaustive_k(jobs, 2).count == 2


def test_touching_jobs_share_a_core():
    jobs = make((0, 5, 1), (5, 10, 1))
    s = greedy_k(jobs, 1)
    assert s.count == 2 and set(s.core_of.values()) == {0}


def test_empty_and_cap():
    assert greedy_k([], 3).count == 0
    assert iterated_dp([], 3).count == 0
    assert exhaustive_k([], 3).count == 0
    too_many = make(*[(2 * i, 2 * i + 1, 1) for i in range(21)])
    with pytest.raises(ValueError):
        exhaustive_k(too_many, 3)


def test_best_fit_prefers_core_with_latest_finish():
    jobs = make((0, 2, 1), (0, 5, 1), (6, 8, 1))
    s = greedy_k(jobs, 2)
    assert s.core_of["j2"] == s.core_of["j1"]
