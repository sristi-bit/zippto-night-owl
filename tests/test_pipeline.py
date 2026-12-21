"""Run: pytest -q   (builds synthetic data with planted truths, checks the pipeline recovers them)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("syn")
    raw, proc = d / "raw", d / "proc"
    subprocess.run([sys.executable, str(ROOT / "tools/make_synthetic.py"), str(raw)], check=True)
    subprocess.run([sys.executable, str(ROOT / "pipeline/clean.py"), str(raw), str(proc)], check=True)
    subprocess.run([sys.executable, str(ROOT / "pipeline/run_answers.py"), str(proc)], check=True)
    return json.loads((raw / "truth.json").read_text()), json.loads((proc / "answers.json").read_text())


def test_duplicates_and_utc_recovered(built):
    truth, a = built
    assert a["Q10"]["rows"][0]["duplicate_rows_removed"] == truth["dups"]
    assert a["Q11"]["rows"][0]["raw_rows_utc"] == truth["utc_raw_rows"]


def test_refund_rows_and_test_orders(built):
    truth, a = built
    assert a["_dq"]["refund_rows_negative"] == truth["refund_rows"]
    assert a["_dq"]["test_orders_removed"] == truth["test_orders"]
    assert a["_dq"]["clean_rows"] == 20000 - 0  # 20000 real orders survive (dups, refund rows, tests removed)


def test_experiment_outputs(built):
    _, a = built
    ex = a["_experiment"]
    assert ex["randomisation"]["srm_ok"] and len(ex["effects"]) == 5
    assert len(ex["novelty"]["weekly"]) == 8
    assert a["_forecast"]["backtest"] and len(a["_forecast"]["series"]) == 5 * 28


def test_night_cost_includes_empty_store_nights(built):
    _, a = built
    assert a["_dq"]["nights_since_launch"] == 56
    assert a["_dq"]["night_store_cost_total"] == 12 * 1500 * 56


def test_sql_guard():
    from sqlguard import check
    assert check("SELECT 1")
    for bad in ["DROP TABLE o", "SELECT 1; SELECT 2", "SELECT * FROM read_csv('x')", "WITH a AS (SELECT 1) DELETE FROM o"]:
        with pytest.raises(ValueError):
            check(bad)


def test_memo_guard_rejects_new_numbers(built):
    from memo import numbers_in, template_memo, facts
    _, a = built
    base = template_memo(facts(a))
    assert numbers_in(base + " 12345") - numbers_in(base) == {"12345"}
