import csv
import json
import shutil
from pathlib import Path

import pytest

import gateway
import validate

T0 = 1_000_000_000_000
UNIT = 1_000_000_000
BOOKINGS = [("A", 0, 4, 4), ("B", 4, 8, 8), ("C", 2, 6, 6), ("D", 3, 5, 100)]
PLAN = [("A", 0, 4, 4, 0, "1,5"), ("B", 4, 8, 8, 0, "1,5"), ("C", 2, 6, 6, 1, "2,6")]


def build_run(tmp_path, mutate=None):
    run = tmp_path / "r"
    run.mkdir()
    with open(run / "bookings.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "start", "finish", "weight"])
        w.writerows(BOOKINGS)
    with open(run / "plan.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "start", "finish", "weight", "core", "cpuset"])
        w.writerows(PLAN)
    rows = []
    for jid, s, f, wgt, core, cpuset in PLAN:
        rows.append({
            "run_id": "r", "job_id": jid, "core": core, "cpuset": cpuset, "planned_s": s, "planned_f": f,
            "planned_start_ns": T0 + s * UNIT, "deadline_ns": T0 + f * UNIT, "start_requested_ns": T0 + s * UNIT,
            "docker_started_at": "x", "docker_finished_at": "y", "proc_start_ns": T0 + s * UNIT + 400_000_000,
            "proc_stop_ns": T0 + f * UNIT + 500_000, "ops": 1000, "exit_code": 0, "cpuset_actual": cpuset, "error": "",
        })
    summary = {
        "run_id": "r", "algorithm": "dp-iter", "cores": 2, "rejected_ids": ["D"], "planned_count": 3,
        "planned_value": 18, "containers_created": ["A", "B", "C"], "t0_ns": T0, "time_unit_s": 1.0,
    }
    if mutate:
        mutate(rows, summary)
    with open(run / "execution.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=gateway.EXEC_FIELDS)
        w.writeheader()
        w.writerows(rows)
    (run / "summary.json").write_text(json.dumps(summary))
    return run


def failed(result):
    return {n for n, c in result["checks"].items() if not c["passed"]}


def test_clean_run_passes(tmp_path):
    result = validate.validate_run(build_run(tmp_path))
    assert result["passed"] and result["executed_value"] == 18
    assert (tmp_path / "r/validation.json").exists()
    assert 399 < result["start_delay_ms"]["median"] < 401


def test_overlap_on_one_core_fails(tmp_path):
    def mutate(rows, summary):
        rows[1]["proc_start_ns"] = rows[0]["proc_stop_ns"] - 1000
    assert "no_overlap_per_core" in failed(validate.validate_run(build_run(tmp_path, mutate)))


def test_running_past_deadline_fails(tmp_path):
    def mutate(rows, summary):
        rows[0]["proc_stop_ns"] = rows[0]["deadline_ns"] + 200_000_000
    assert "stopped_by_deadline" in failed(validate.validate_run(build_run(tmp_path, mutate)))


def test_wrong_cpuset_fails(tmp_path):
    def mutate(rows, summary):
        rows[2]["cpuset_actual"] = "1,5"
    assert "cpuset_matches_plan" in failed(validate.validate_run(build_run(tmp_path, mutate)))


def test_rejected_job_that_ran_fails(tmp_path):
    def mutate(rows, summary):
        rows.append({**rows[0], "job_id": "D"})
        summary["containers_created"].append("D")
    result = validate.validate_run(build_run(tmp_path, mutate))
    assert {"one_execution_per_accepted", "containers_match_plan"} <= failed(result)


def test_failed_container_and_value_mismatch_fail(tmp_path):
    def mutate(rows, summary):
        rows[1]["exit_code"] = 1
    result = validate.validate_run(build_run(tmp_path, mutate))
    assert {"all_exited_ok", "value_matches_plan"} <= failed(result)


def test_infeasible_plan_fails(tmp_path):
    def mutate(rows, summary):
        summary["cores"] = 1
    assert "plan_feasible" in failed(validate.validate_run(build_run(tmp_path, mutate)))


def test_main_exit_codes(tmp_path):
    run = build_run(tmp_path)
    assert validate.main(["--run", run.name, "--root", str(run.parent)]) == 0
    (run / "execution.csv").write_text(",".join(gateway.EXEC_FIELDS) + "\n")
    assert validate.main(["--run", run.name, "--root", str(run.parent)]) == 1


def docker_available():
    try:
        import docker

        docker.from_env().ping()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not docker_available(), reason="docker not available")
def test_gateway_replay_end_to_end(tmp_path):
    bookings = tmp_path / "b.csv"
    bookings.write_text("id,start,finish,weight\nT1,0,3,3\nT2,1,4,6\nT3,3,6,3\nT4,2,5,9\nT5,2,5,1\nT6,2,5,1\n")
    code = gateway.main(["run", "--bookings", str(bookings), "--algorithm", "greedy-k", "--cores", "3",
                         "--run-id", "pytest", "--lead", "4", "--out", str(tmp_path)])
    assert code == 0
    result = validate.validate_run(tmp_path / "pytest")
    assert result["passed"], result["checks"]
    assert result["planned_count"] < 6
