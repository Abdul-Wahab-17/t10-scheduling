import csv
import zipfile

import pytest

import bench
import package
import plots


def test_bench_refuses_uncontrolled_timed_runs(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bench.env, "controlled", lambda info=None: ["governor is powersave, need performance"])
    assert bench.main(["e1", "--out", str(tmp_path)]) == 2
    assert "refusing" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_bench_quick_non_timed_experiments_and_plots(tmp_path, monkeypatch):
    monkeypatch.setattr(bench.os, "sched_setaffinity", lambda *a: None)
    raw = tmp_path / "raw"
    for name in ("e3", "mc", "sweep", "e5"):
        assert bench.main([name, "--quick", "--out", str(raw)]) == 0
    with open(raw / "e3_value_gap.csv") as fh:
        rows = list(csv.DictReader(fh))
    heavy = [r for r in rows if r["scheme"] == "heavy_over_light"]
    assert heavy and all(float(r["gap"]) > 0.4 for r in heavy)
    equal = [r for r in rows if r["scheme"] == "equal"]
    assert all(float(r["gap"]) == 0.0 for r in equal)
    with open(raw / "multicore_gap.csv") as fh:
        mc = list(csv.DictReader(fh))
    assert all(r["greedy_k_count"] == r["unit_opt_count"] for r in mc)
    assert all(float(r["iter_dp_weight"]) <= float(r["opt_weight"]) for r in mc)
    res = tmp_path / "res"
    assert plots.main(["--raw", str(raw), "--results", str(res), "--cases", str(tmp_path / "none")]) == 0
    for f in ("figures/e3_value_gap.png", "figures/e5_memory.png", "figures/sweep_count_value.png",
              "tables/multicore_gap_summary.csv", "tables/contention_summary.csv"):
        assert (res / f).exists()


def test_bench_timed_quick_run_shape(tmp_path, monkeypatch):
    monkeypatch.setattr(bench.os, "sched_setaffinity", lambda *a: None)
    raw = tmp_path / "raw"
    assert bench.main(["e2", "--quick", "--uncontrolled", "--out", str(raw)]) == 0
    with open(raw / "e2_exhaustive.csv") as fh:
        rows = list(csv.DictReader(fh))
    reps = {int(r["rep"]) for r in rows}
    assert reps == {0, 1, 2, 3}
    assert {r["algorithm"] for r in rows} == {"dp", "exhaustive"}
    assert max(int(r["n"]) for r in rows) == 16


def test_package_layout_and_report_guard(tmp_path):
    root = tmp_path / "proj"
    for d in ("src", "tests", "data", "results", "report", "src/__pycache__", ".venv"):
        (root / d).mkdir(parents=True)
    for f in ("README.md", "requirements.txt", "pytest.ini", "DAA-T10-Presentation.pdf", "src/a.py", "src/__pycache__/a.pyc", ".venv/x.py", "tests/t.py"):
        (root / f).write_text("x")
    with pytest.raises(SystemExit):
        package.build("07", root=root, out_dir=tmp_path / "out")
    target, has_report = package.build("07", allow_missing_report=True, root=root, out_dir=tmp_path / "out")
    assert target.name == "CS251_Project_07_T10.zip" and not has_report
    names = set(zipfile.ZipFile(target).namelist())
    assert names == {"README.md", "requirements.txt", "pytest.ini", "DAA-T10-Presentation.pdf", "src/a.py", "tests/t.py"}
    (root / "report/report.pdf").write_text("pdf")
    _, has_report = package.build("07", root=root, out_dir=tmp_path / "out")
    assert has_report
