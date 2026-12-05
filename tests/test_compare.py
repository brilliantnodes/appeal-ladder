"""Regression tests for tools/compare.py and tools/checks.py on the stored Bradbury records.
Skipped when the simulator is not cloned into vendor/sim (see README, Reproduce)."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SIM = os.path.join(ROOT, "vendor", "sim")
pytestmark = pytest.mark.skipif(not os.path.isdir(SIM), reason="simulator not cloned into vendor/sim")


def run_compare(net, ids, tmp_path):
    env = dict(os.environ, NET=net)
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "compare.py"), *ids], cwd=SIM, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.load(open(os.path.join(ROOT, "data", net, "compare.json")))


def test_replays_mutu_s_results():
    d = run_compare("mutu-replay", [], None)
    exact = [k for k, v in d.items() if v["address_mismatches"] == 0]
    assert sorted(exact) == ["S1_det_default", "S2_nondet_agree", "S3_disagree_rot3", "S5_min_budget", "S6_disagree_rot0", "S7_budget_1e13"]
    assert d["S4_det_prefunded_appeal"]["address_mismatches"] == 7  # Mutu-s F1, the voided appeal


@pytest.mark.parametrize("sid", ["A1", "A1b", "A4", "A4b", "A5", "smoke_T", "smoke_T2"])
def test_exact_paths_stay_exact(sid):
    d = run_compare("bradbury", [sid], None)[sid]
    assert d["address_mismatches"] == 0 and d["round_mismatches"] == 0 and d["invariants"] == "pass"


def test_successful_appeal_skips_the_appealed_round():
    d = run_compare("bradbury", ["A1"], None)["A1"]
    assert d["labels_final"][0] == "SKIP_ROUND" and d["chain_round_types"][0] == 2
    assert all(x["chain"] == 0 for x in d["per_round"] if x["round"] == 0)


@pytest.mark.parametrize("sid", ["A2", "A2b", "A3"])
def test_validator_appeal_records_have_47_seats_and_break_the_simulator(sid):
    d = run_compare("bradbury", [sid], None)[sid]
    assert d["committees"] == [5, 7, 47]
    assert "Fee pot overdrawn" in d["sim_error"]


def test_vote_type_2_counts_as_agreement_only_with_the_leader():
    sys.path.insert(0, SIM)
    cwd = os.getcwd()
    os.chdir(SIM)
    try:
        import importlib.util
        os.environ["NET"] = "bradbury"
        spec = importlib.util.spec_from_file_location("cmp", os.path.join(ROOT, "tools", "compare.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        assert m.vote_of(2, 2) == "AGREE" and m.vote_of(2, 1) == "DISAGREE" and m.vote_of(1, None) == "AGREE" and m.vote_of(4, 1) == "DISAGREE"
    finally:
        os.chdir(cwd)


@pytest.mark.parametrize("sid,pen", [("A1", 4025), ("A1b", 4025), ("A4", 1975), ("A4b", 1975), ("smoke_T2", 1975)])
def test_leader_penalty_is_on_chain_and_not_in_the_simulator(sid, pen):
    d = run_compare("bradbury", [sid], None)[sid]
    assert [p["chain_penalty"] for p in d["penalties"]] == [pen]
    assert [p["sim_slashed_plus_burned"] for p in d["penalties"]] == [0]
    q = d["leader_corrections"][0]
    assert q["appellantBonus"] + q["gainBound"] == pen


def test_sim_error_gives_null_mismatches():
    d = run_compare("bradbury", ["A2"], None)["A2"]
    assert d["address_mismatches"] is None and d["round_mismatches"] is None


def test_posthoc_budget_reproduces_the_47_seat_records():
    env = dict(os.environ, NET="bradbury", POSTHOC_APPEAL_ROUNDS="2")
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "compare.py"), "A2", "A2b", "A3"], cwd=SIM, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    d = json.load(open(os.path.join(ROOT, "data", "bradbury", "compare-posthoc.json")))
    for sid in ("A2", "A2b", "A3"):
        assert d[sid]["address_mismatches"] == 0 and d[sid]["round_mismatches"] == 0


def test_pr37_posthoc_matches_chain_bonus_and_leader():
    """Post hoc: PR #37 output (if generated) charges the chain's penalised leader with the chain's appellantBonus."""
    import json, os, pytest
    p = os.path.join(os.path.dirname(__file__), "..", "data", "bradbury", "compare-pr37.json")
    if not os.path.exists(p):
        pytest.skip("compare-pr37.json not generated")
    d = json.load(open(p))
    assert set(d) >= {"A1", "A1b", "A4", "A4b", "smoke_T2"}
    for k, r in d.items():
        assert r["same_leader"] and r["bonus_matches"], k
        assert r["pr37_total_charge"] == r["pr37_correction_bonus"] + r["pr37_other_gain_supplied"], k
