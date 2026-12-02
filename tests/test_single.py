import random

import pytest

from t10.model import is_feasible, load_jobs
from t10.single import dp, exhaustive, greedy, sort_jobs

from conftest import make, random_jobs

ALGORITHMS = [greedy, dp, exhaustive]


def test_clrs_eleven_activities(inputs):
    jobs = load_jobs(inputs / "clrs_11.csv")
    for algo in ALGORITHMS:
        result = algo(jobs)
        assert result.count == 4
        assert is_feasible(jobs, result.chosen)
    assert greedy(jobs).chosen == ("a1", "a4", "a8", "a11")


def test_fifteen_hand_set(inputs):
    jobs = load_jobs(inputs / "fifteen_hand.csv")
    expected_opt = [8, 20, 20, 26, 38, 38, 38, 44, 68, 68, 68, 74, 113, 113, 158]
    ordered = sort_jobs(jobs)
    for j in range(1, 16):
        assert dp(ordered[:j]).total_weight == expected_opt[j - 1]
    assert dp(jobs).chosen == ("J01", "J04", "J08", "J12", "J15")
    assert dp(jobs).total_weight == 158
    assert exhaustive(jobs).total_weight == 158
    assert greedy(jobs).chosen == ("J01", "J03", "J06", "J09", "J11", "J13", "J15")
    assert greedy(jobs).total_weight == 93


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_empty_input(algo):
    result = algo([])
    assert (result.count, result.total_weight, result.chosen) == (0, 0, ())


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_single_job(algo):
    result = algo(make((3, 7, 5)))
    assert (result.count, result.total_weight) == (1, 5)


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_touching_endpoints_do_not_conflict(algo):
    jobs = make((0, 5, 1), (5, 10, 1), (10, 15, 1))
    assert algo(jobs).count == 3


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_identical_jobs_pick_one(algo):
    jobs = make((2, 6, 4), (2, 6, 4), (2, 6, 4))
    result = algo(jobs)
    assert result.count == 1
    assert is_feasible(jobs, result.chosen)


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_equal_finish_times(algo):
    jobs = make((0, 5, 1), (4, 5, 1), (5, 9, 1))
    result = algo(jobs)
    assert result.count == 2
    assert is_feasible(jobs, result.chosen)


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_all_overlapping(algo):
    jobs = make((0, 10, 3), (1, 11, 9), (2, 12, 5), (9, 19, 1))
    result = algo(jobs)
    assert result.count == 1
    assert is_feasible(jobs, result.chosen)


def test_all_overlapping_dp_takes_heaviest():
    jobs = make((0, 10, 3), (1, 11, 9), (2, 12, 5))
    assert dp(jobs).total_weight == 9
    assert exhaustive(jobs).total_weight == 9


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_none_overlapping(algo):
    jobs = make(*[(2 * i, 2 * i + 1, i + 1) for i in range(12)])
    result = algo(jobs)
    assert result.count == 12
    assert result.total_weight == sum(range(1, 13))


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_all_zero_weights_stay_feasible(algo):
    jobs = make((0, 5, 0), (3, 8, 0), (6, 9, 0))
    result = algo(jobs)
    assert result.total_weight == 0
    assert is_feasible(jobs, result.chosen)


@pytest.mark.parametrize("algo", ALGORITHMS)
def test_input_order_does_not_matter(algo):
    jobs = random_jobs(random.Random(7), 12)
    shuffled = jobs[:]
    random.Random(8).shuffle(shuffled)
    assert algo(jobs) == algo(shuffled)


def test_exhaustive_refuses_above_cap():
    jobs = make(*[(2 * i, 2 * i + 1, 1) for i in range(26)])
    with pytest.raises(ValueError):
        exhaustive(jobs)


def test_exhaustive_all_disjoint_n18():
    jobs = make(*[(2 * i, 2 * i + 1, 1) for i in range(18)])
    assert exhaustive(jobs).count == 18


def test_dp_matches_exhaustive_random_cross_check():
    rng = random.Random(20261202)
    for trial in range(5000):
        n = rng.randint(0, 15)
        jobs = random_jobs(rng, n)
        d, e = dp(jobs), exhaustive(jobs)
        assert d.total_weight == e.total_weight, (trial, jobs)
        assert is_feasible(jobs, d.chosen)
        assert is_feasible(jobs, e.chosen)


def test_greedy_count_is_maximum_random_cross_check():
    rng = random.Random(20261203)
    for trial in range(5000):
        n = rng.randint(0, 15)
        jobs = [type(j)(j.id, j.start, j.finish, 1) for j in random_jobs(rng, n)]
        g, e = greedy(jobs), exhaustive(jobs)
        assert g.count == e.count, (trial, jobs)
        assert is_feasible(jobs, g.chosen)


def earliest_start(jobs):
    picked, last = [], None
    for j in sorted(jobs, key=lambda j: (j.start, j.finish, j.id)):
        if last is None or j.start >= last:
            picked.append(j)
            last = j.finish
    return picked


def shortest_first(jobs):
    picked = []
    for j in sorted(jobs, key=lambda j: (j.finish - j.start, j.start, j.id)):
        if all(j.finish <= p.start or p.finish <= j.start for p in picked):
            picked.append(j)
    return picked


def test_earliest_start_rule_fails_on_count():
    jobs = make((0, 100, 1), (1, 2, 1), (3, 4, 1))
    assert len(earliest_start(jobs)) == 1
    assert greedy(jobs).count == exhaustive(jobs).count == 2


def test_shortest_first_rule_fails_on_count():
    jobs = make((0, 5, 1), (4, 6, 1), (5, 10, 1))
    assert len(shortest_first(jobs)) == 1
    assert greedy(jobs).count == exhaustive(jobs).count == 2


def test_greedy_ignores_weight_and_loses_value():
    jobs = make((0, 2, 1), (1, 10, 100), (2, 3, 1))
    g, d = greedy(jobs), dp(jobs)
    assert g.count == 2 and g.total_weight == 2
    assert d.count == 1 and d.total_weight == 100
    assert exhaustive(jobs).total_weight == 100
