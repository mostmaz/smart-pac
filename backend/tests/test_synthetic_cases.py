import pytest

from app.clinical.engine import run
from app.synthetic import CASES
from app.schemas_pac import PACData


@pytest.fixture(params=CASES, ids=lambda c: c["key"])
def case(request):
    c = request.param
    return c, run(PACData.model_validate(c["data"]), c["sex"])


def ids(items):
    return {i["id"] for i in items}


def test_case(case):
    c, ev = case
    e = c["expect"]
    if "asa" in e:
        assert ev["asa"]["suggested"] == e["asa"], ev["asa"]
    if e.get("asa_insufficient"):
        assert ev["asa"]["suggested"] is None
    if e.get("asa_emergency"):
        assert ev["asa"]["suggested_display"].endswith("E")
    if e.get("no_critical"):
        assert not [a for a in ev["alerts"] if a["severity"] == "critical"]
    for a in e.get("alerts_include", []):
        assert a in ids(ev["alerts"]), ids(ev["alerts"])
    for q in e.get("questions_include", []):
        assert q in ids(ev["questions"]), ids(ev["questions"])
    for i in e.get("investigations_include", []):
        assert i in ids(ev["investigations"])
    if "overall" in e:
        assert ev["overall_status"] == e["overall"]
    if e.get("postpone"):
        assert any(p["postpone_elective"] for p in ev["problems"])
    scores = {s["id"]: s for s in ev["scores"]}
    if "rcri_total" in e:
        assert scores["rcri"]["total"] == e["rcri_total"] or scores["rcri"]["range_min"] == e["rcri_total"]
    if e.get("rcri_partial"):
        assert scores["rcri"]["status"] == "partial"
    if "rcri_creatinine_points" in e:
        assert next(c for c in scores["rcri"]["components"] if c["key"] == "creatinine")["points"] == e["rcri_creatinine_points"]
    if "crcl_approx" in e:
        assert scores["crcl_cg"]["total"] == pytest.approx(e["crcl_approx"], abs=0.2)
    if "crcl_below" in e:
        assert scores["crcl_cg"]["total"] < e["crcl_below"]
    if "stop_bang_category" in e:
        assert scores["stop_bang"]["category"] == e["stop_bang_category"]
    if e.get("stop_bang_complete"):
        assert scores["stop_bang"]["status"] == "complete"
    if "apfel_total" in e:
        assert scores["apfel"]["total"] == e["apfel_total"]
    if "ariscat_category" in e:
        assert scores["ariscat"]["category"] == e["ariscat_category"]
    if "plan_status" in e:
        assert ev["medication_plans"][0]["status"] == e["plan_status"], ev["medication_plans"][0]
    if e.get("no_bridging"):
        assert any("bridging is not recommended" in w for w in ev["medication_plans"][0]["warnings"])
    if e.get("no_lmwh_substitution"):
        clop = next(p for p in ev["medication_plans"] if p["generic"] == "clopidogrel")
        assert any("Do not substitute LMWH" in w for w in clop["warnings"])
    if e.get("clopidogrel_missing_indication"):
        clop = next(p for p in ev["medication_plans"] if p["generic"] == "clopidogrel")
        assert clop["status"] == "insufficient_data" and clop["timeline"] == []
    if e.get("p2y12_stent_warning"):
        assert any("stent thrombosis" in w for p in ev["medication_plans"] for w in p["warnings"])
    if e.get("disposition_not_icu"):
        assert ev["disposition"]["suggested"] != "ICU"
    if "disposition" in e:
        assert ev["disposition"]["suggested"] == e["disposition"]


def test_no_duplicate_questions():
    for c in CASES:
        ev = run(PACData.model_validate(c["data"]), c["sex"])
        q = [x["id"] for x in ev["questions"]]
        assert len(q) == len(set(q)), c["key"]


def test_never_says_cleared():
    for c in CASES:
        ev = run(PACData.model_validate(c["data"]), c["sex"])
        assert "clear" not in ev["overall_status"]


def test_schedule_change_changes_medication_fingerprint():
    c = next(c for c in CASES if c["key"] == "apixaban_spinal")
    a = run(PACData.model_validate(c["data"]), c["sex"])["medication_plans"][0]
    d2 = {**c["data"], "surgery": {**c["data"]["surgery"], "scheduled_at": "2026-12-25T09:00:00+03:00"}}
    b = run(PACData.model_validate(d2), c["sex"])["medication_plans"][0]
    assert a["fingerprint"] != b["fingerprint"]
    assert not b.get("neuraxial_conflict")  # 7 days later: no conflict


def test_missing_renal_blocks_doac_plan():
    c = next(c for c in CASES if c["key"] == "apixaban_spinal")
    d = {**c["data"], "investigations": {"labs": {}}}
    p = run(PACData.model_validate(d), c["sex"])["medication_plans"][0]
    assert p["status"] == "insufficient_data" and p["timeline"] == []
    assert any("Creatinine clearance" in m for m in p["missing"])


def test_naive_datetime_rejected_as_missing():
    c = next(c for c in CASES if c["key"] == "apixaban_spinal")
    d = {**c["data"], "surgery": {**c["data"]["surgery"], "scheduled_at": "2026-12-20T09:00:00"}}
    p = run(PACData.model_validate(d), c["sex"])["medication_plans"][0]
    assert any("Scheduled surgery" in m for m in p["missing"])


def test_spinal_activates_neuraxial_checks():
    c = next(c for c in CASES if c["key"] == "apixaban_spinal")
    d = {**c["data"], "surgery": {**c["data"]["surgery"], "anticipated_anesthesia": []}, "final": {"anesthesia_plan": ["GA"]}}
    ev = run(PACData.model_validate(d), c["sex"])
    assert "neuraxial-timing-m1" not in ids(ev["alerts"])


def test_production_mode_disables_unreviewed(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "allow_unreviewed_rules", False)
    c = next(c for c in CASES if c["key"] == "cabg_urs")
    ev = run(PACData.model_validate(c["data"]), c["sex"])
    assert ev["production_mode"] and ev["suppressed_unreviewed"] > 0
    assert all(a["reviewed"] for a in ev["alerts"])
    rc = next(s for s in ev["scores"] if s["id"] == "rcri")
    assert rc["status"] == "disabled_unreviewed" and rc["total"] is None
    assert all(p["timeline"] == [] for p in ev["medication_plans"])


def test_airway_alert_only_cleared_by_yes():
    c = next(c for c in CASES if c["key"] == "obese_osa_airway")
    for ans, cleared in (("no", False), ("unknown", False), ("yes", True)):
        d = {**c["data"], "answers": {**c["data"]["answers"], "airway_plan_documented": ans}}
        ev = run(PACData.model_validate(d), c["sex"])
        assert ("difficult-airway" not in ids(ev["alerts"])) == cleared, ans
