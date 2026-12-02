import pytest

from t10.generators import (
    FAMILIES,
    WEIGHT_SCHEMES,
    generate,
    generate_day,
    heavy_over_light,
    save_bookings,
    sorted_by_finish,
    with_weights,
)
from t10.model import load_jobs
from t10.multi import greedy_k, iterated_dp
from t10.single import dp, greedy


@pytest.mark.parametrize("family", FAMILIES)
def test_deterministic_and_sized(family):
    a, b = generate(family, 200), generate(family, 200)
    assert a == b
    assert len(a) == 200
    assert len({j.id for j in a}) == 200
    assert generate(family, 200, seed=1) != generate(family, 200, seed=2) or family in ("nested",)


def test_disjoint_family_is_conflict_free():
    jobs = generate("disjoint", 300)
    assert greedy(jobs).count == 300


def test_overlapping_family_shares_a_point():
    jobs = generate("overlapping", 300)
    assert all(j.start <= 300 < j.finish for j in jobs)
    assert greedy(jobs).count == 1


def test_nested_family_is_a_chain():
    jobs = generate("nested", 100)
    assert greedy(jobs).count == 1


def test_shuffled_output_not_sorted():
    jobs = generate("random", 500)
    assert jobs != sorted_by_finish(jobs)


def test_weight_schemes():
    jobs = generate("random", 100)
    assert {j.weight for j in with_weights(jobs, "equal")} == {1}
    assert all(j.weight == j.finish - j.start for j in with_weights(jobs, "length"))
    assert all(1 <= j.weight <= 100 for j in with_weights(jobs, "random"))
    with pytest.raises(ValueError):
        with_weights(jobs, "bogus")
    assert set(WEIGHT_SCHEMES) == {"equal", "length", "random"}


def test_heavy_over_light_defeats_greedy():
    jobs = heavy_over_light(101)
    g, d = greedy(jobs), dp(jobs)
    assert g.count == 100 and g.total_weight == 100
    assert d.count == 1 and d.total_weight == 200


def test_day_is_deterministic_and_contended(tmp_path):
    day = generate_day(5, 2.0)
    assert day == generate_day(5, 2.0)
    jobs = [j for j, _ in day]
    assert all(0 <= j.start < j.finish <= 1440 for j in jobs)
    assert all(j.weight == p * (j.finish - j.start) for j, p in day)
    booked = sum(j.finish - j.start for j in jobs)
    assert booked >= 2.0 * 3 * 1440
    g, it = greedy_k(jobs, 3), iterated_dp(jobs, 3)
    assert g.count < len(jobs) and it.count < len(jobs)
    path = tmp_path / "day.csv"
    save_bookings(path, day)
    assert load_jobs(path) == jobs
