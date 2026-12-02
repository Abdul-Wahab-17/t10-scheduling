import json
import subprocess
import sys
from pathlib import Path

import pytest

import run_algorithm

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("algo,count,weight", [
    ("greedy", 4, 4),
    ("dp", 4, 4),
    ("exhaustive", 4, 4),
])
def test_cli_clrs(inputs, capsys, algo, count, weight):
    assert run_algorithm.main(["--algorithm", algo, "--input", str(inputs / "clrs_11.csv"), "--reps", "2", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["algorithm"], out["n"], out["count"], out["total_weight"]) == (algo, 11, count, weight)
    assert out["median_time_ms"] > 0 and out["peak_memory_kib"] >= 0


def test_cli_multi_core(inputs, capsys):
    run_algorithm.main(["--algorithm", "dp-iter", "--input", str(inputs / "fifteen_hand.csv"), "--cores", "3", "--reps", "2", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["cores"] == 3 and out["total_weight"] >= 158 and out["core_of"]


def test_cli_text_output_names_fields(inputs, capsys):
    run_algorithm.main(["--algorithm", "dp", "--input", str(inputs / "fifteen_hand.csv"), "--reps", "2"])
    text = capsys.readouterr().out
    for field in ("algorithm", "n ", "total_weight", "median_time_ms", "peak_memory_kib"):
        assert field in text


def test_cli_as_script(inputs):
    proc = subprocess.run(
        [sys.executable, str(ROOT / "src/run_algorithm.py"), "--algorithm", "greedy", "--input", str(inputs / "clrs_11.csv"), "--reps", "2"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0 and "count            4" in proc.stdout


def test_cli_rejects_bad_input(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("id,start,finish,weight\na,5,5,1\n")
    with pytest.raises(ValueError):
        run_algorithm.main(["--algorithm", "greedy", "--input", str(bad)])
