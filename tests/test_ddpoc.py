import json, pathlib, sqlite3, subprocess, sys
import pytest
root = pathlib.Path(__file__).parent.parent; sys.path[:0] = [str(root), str(root / "eval")]
from ddpoc import baseline
from ddpoc.checks import INFO, number, route, run_checks, scale
from ddpoc.llm import LLMError, make
from ddpoc.pipeline import FIELDS, ground, on_page, read_pack, save
from run_eval import same, tally
KEY = json.loads((root / "eval/answer_key.json").read_text())
fails = lambda x: {i for i, r in run_checks(x).items() if r["result"] == "fail"}
def edit(**k): return {**KEY["lotus_grid"]["fields"], **k}

@pytest.mark.parametrize("s,v", [("1,234", 1234), ("(1,234)", -1234), ("33.2", 33.2), ("HK$318.4 million", 318.4), ("60%", 60), ("-5", -5), ("n/a", None), (None, None)])
def test_number(s, v): assert number(s) == v
def test_scale(): assert (scale("HK$"), scale("HK$'000"), scale("HK$ million"), scale(None)) == (1, 1e3, 1e6, None)
@pytest.mark.parametrize("pack", KEY)
def test_seeded_defects_are_exactly_what_the_checks_find(pack): assert fails(KEY[pack]["fields"]) == set(KEY[pack]["defects"])
def test_balance_sheet_by_hand():      # lotus: assets 55,500 = liabilities 27,500 + equity 28,000
    x = KEY["lotus_grid"]["fields"]; assert (x["total_assets"], x["total_liabilities"], x["equity"]) == ("55,500", "27,500", "28,000") and "F6" in fails(edit(equity="28,900"))
def test_exactly_25_percent_is_not_more_than_25():
    o = [{"name": "A", "percent": "75"}, {"name": "B", "percent": "25"}]; assert "V3" not in fails(edit(owners=o, beneficial_owners=["A"]))
    o[1]["percent"], o[0]["percent"] = "25.1", "74.9"; assert "V3" in fails(edit(owners=o, beneficial_owners=["A"]))
def test_dates():
    assert "V9" not in fails(edit(br_valid_until="2026-06-15")) and "V9" in fails(edit(br_valid_until="2026-06-14"))
    assert "V8" not in fails(edit(year_end="2024-12-31")) and "V8" in fails(edit(year_end="2024-11-30"))
def test_missing_field_is_never_a_pass():
    r = run_checks(edit(equity=None)); assert r["F6"]["result"] == "cannot_check" and route(r) == "Manual completion needed"
    assert run_checks({})["F1"]["result"] == "cannot_check" and all(v["result"] != "pass" for v in run_checks({}).values())
def test_routes(): assert [route(run_checks(KEY[p]["fields"])) for p in ("lotus_grid", "sable_peak", "marble_quay")] == ["Ready for officer review", "Query applicant", "Escalate to senior reviewer"]
def test_grounding():
    t = "Revenue 131,500\nCost 98,400\nMarble Quay Logistics Limited"
    assert on_page("131,500", t) and not on_page("31,500", t) and not on_page("131", t) and not on_page("131,501", t)
    kept, bad = ground({"revenue": "131,500", "tax": "77", "company_name": "Marble Bay", "cash": None}, {}, t); assert kept["revenue"] == "131,500" and kept["tax"] is None and sorted(bad) == ["company_name", "tax"]
def test_judgements_need_a_real_quote():
    t = "In our opinion the financial statements give a true and fair view."
    assert ground({"audit_opinion": "unmodified"}, {"audit_opinion": "give a true and fair view"}, t)[1] == [] and ground({"audit_opinion": "qualified"}, {"audit_opinion": "except for the matter"}, t)[1] == ["audit_opinion"]
def test_baseline_reads_known_labels_only():
    right = lambda p: sum(same(k, baseline.parse(read_pack(root / f"samples/{p}.pdf")).get(k), KEY[p]["fields"].get(k)) for k in FIELDS)
    assert right("lotus_grid") == len(FIELDS) == 39 and right("opal_reef") == 17
def test_tally_by_hand():
    k = {"p": {"defects": ["F1", "V3"]}}; r = {i: "pass" for i in INFO}; r.update(F1="fail", F2="fail", V9="cannot_check"); t = tally({"p": r}, k)
    assert (t["tp"], t["fp"], t["fn"], t["cannot_check"], t["packs_exact"]) == (1, 1, 1, 1, 0) and t["precision"] == t["recall"] == .5
def test_audit_database(tmp_path):
    x = KEY["marble_quay"]["fields"]; c = run_checks(x); save(tmp_path / "a.db", [dict(pack="m", fields=x, rejected=["tax"], checks=c, route=route(c))], "test")
    q = sqlite3.connect(tmp_path / "a.db").execute; assert q("SELECT group_concat(check_id) FROM result WHERE result='fail'").fetchone()[0] == "F6,V1" and q("SELECT name FROM field WHERE grounded=0").fetchall() == [("tax",)]
def test_recorded_mode_never_invents():
    with pytest.raises(LLMError): make("recorded").ask("never asked")
def test_replay_reproduces_published_results(tmp_path):
    out = tmp_path / "r.json"; subprocess.run([sys.executable, str(root / "eval/run_eval.py"), "--out", str(out)], check=True, capture_output=True)
    a, b = json.loads(out.read_text()), json.loads((root / "runs/results.json").read_text()); assert all(a[k] == b[k] for k in ("splits", "checks", "reviews"))
