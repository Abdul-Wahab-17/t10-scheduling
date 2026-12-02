import pytest

from t10.model import Job, Schedule, is_feasible, load_jobs, save_jobs, validate_jobs

from conftest import make


def test_job_rejects_start_not_below_finish():
    with pytest.raises(ValueError):
        Job("a", 5, 5, 1)
    with pytest.raises(ValueError):
        Job("a", 6, 5, 1)


def test_job_rejects_negative_weight_and_non_integers():
    with pytest.raises(ValueError):
        Job("a", 0, 1, -1)
    with pytest.raises(ValueError):
        Job("a", 0.5, 1, 1)
    with pytest.raises(ValueError):
        Job("a", 0, 1, True)


def test_duplicate_ids_rejected():
    with pytest.raises(ValueError):
        validate_jobs([Job("a", 0, 1, 1), Job("a", 2, 3, 1)])


def test_csv_round_trip(tmp_path):
    jobs = make((0, 5, 3), (5, 9, 0))
    save_jobs(tmp_path / "x.csv", jobs)
    assert load_jobs(tmp_path / "x.csv") == jobs


def test_load_rejects_bad_rows(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("id,start,finish,weight\na,1.5,3,1\n")
    with pytest.raises(ValueError):
        load_jobs(p)
    p.write_text("id,start,finish\na,1,3\n")
    with pytest.raises(ValueError):
        load_jobs(p)
    p.write_text("id,start,finish,weight\na,3,3,1\n")
    with pytest.raises(ValueError):
        load_jobs(p)


def test_load_ignores_priority_column(inputs):
    jobs = load_jobs(inputs / "fifteen_hand.csv")
    assert len(jobs) == 15


def test_schedule_of_sums():
    s = Schedule.of(make((0, 1, 4), (1, 2, 6)))
    assert (s.count, s.total_weight, s.chosen) == (2, 10, ("j0", "j1"))


def test_feasible_single_core():
    jobs = make((0, 5, 1), (5, 9, 1), (4, 6, 1))
    assert is_feasible(jobs, ["j0", "j1"])
    assert not is_feasible(jobs, ["j0", "j2"])
    assert not is_feasible(jobs, ["j1", "j2"])
    assert is_feasible(jobs, [])


def test_feasible_rejects_unknown_and_repeated_ids():
    jobs = make((0, 5, 1))
    assert not is_feasible(jobs, ["zzz"])
    assert not is_feasible(jobs, ["j0", "j0"])


def test_feasible_multi_core():
    jobs = make((0, 5, 1), (2, 6, 1), (4, 8, 1))
    assert is_feasible(jobs, ["j0", "j1", "j2"], {"j0": 0, "j1": 1, "j2": 1}, k=2) is False
    assert is_feasible(jobs, ["j0", "j1", "j2"], {"j0": 0, "j1": 1, "j2": 2}, k=3)
    assert not is_feasible(jobs, ["j0"], {"j0": 5}, k=3)
    assert not is_feasible(jobs, ["j0"], {}, k=3)
    with pytest.raises(ValueError):
        is_feasible(jobs, ["j0"], None, k=2)
