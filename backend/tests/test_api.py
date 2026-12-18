import uuid

from sqlalchemy import text

from app.db import engine
from app.synthetic import CASES


def new_patient(client, h, **kw):
    body = {"hospital_number": f"T-{uuid.uuid4().hex[:8]}", "full_name": "SYN API Test", "sex": "M", "date_of_birth": "1960-01-01", **kw}
    r = client.post("/api/patients", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def new_assessment(client, h, data=None):
    p = new_patient(client, h)
    a = client.post("/api/assessments", json={"patient_id": p["id"]}, headers=h).json()
    if data:
        a = client.put(f"/api/assessments/{a['id']}", json={"data": data, "revision": a["revision"]}, headers=h).json()
    return a


def test_unauthenticated_rejected(client):
    r = client.get("/api/patients")
    assert r.status_code == 401
    assert client.get("/api/patients", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_bad_password(client):
    r = client.post("/api/auth/login", data={"username": "anesth", "password": "wrong"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "invalid_credentials"


def test_register_and_retrieve(client, anesth):
    p = new_patient(client, anesth)
    r = client.get(f"/api/patients/{p['id']}", headers=anesth)
    assert r.status_code == 200 and r.json()["hospital_number"] == p["hospital_number"]
    assert client.post("/api/patients", json={"hospital_number": p["hospital_number"], "full_name": "x"}, headers=anesth).status_code == 409


def test_save_resume_and_revision_conflict(client, anesth):
    a = new_assessment(client, anesth)
    data = a["data"]
    data["header"]["age_years"] = 70
    r = client.put(f"/api/assessments/{a['id']}", json={"data": data, "revision": a["revision"], "current_stage": 4}, headers=anesth)
    assert r.status_code == 200
    resumed = client.get(f"/api/assessments/{a['id']}", headers=anesth).json()
    assert resumed["data"]["header"]["age_years"] == 70 and resumed["current_stage"] == 4
    stale = client.put(f"/api/assessments/{a['id']}", json={"data": data, "revision": a["revision"]}, headers=anesth)
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "revision_conflict"


def test_invalid_data_rejected(client, anesth):
    a = new_assessment(client, anesth)
    bad = a["data"]
    bad["examination"]["spo2"] = 150
    r = client.put(f"/api/assessments/{a['id']}", json={"data": bad, "revision": a["revision"]}, headers=anesth)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "validation_error"


def test_condition_change_reevaluates(client, anesth):
    a = new_assessment(client, anesth)
    assert "acs-active" not in {x["id"] for x in a["evaluation"]["alerts"]}
    d = a["data"]
    d["medical"]["findings"]["unstable_angina"] = {"status": "present"}
    a2 = client.put(f"/api/assessments/{a['id']}", json={"data": d, "revision": a["revision"]}, headers=anesth).json()
    assert "acs-active" in {x["id"] for x in a2["evaluation"]["alerts"]}


def test_nurse_cannot_decide_or_sign(client, anesth, nurse):
    a = new_assessment(client, anesth, next(c for c in CASES if c["key"] == "unstable_angina")["data"])
    r = client.post(f"/api/assessments/{a['id']}/decisions", json={"target_type": "alert", "target_id": "acs-active", "action": "acknowledge"}, headers=nurse)
    assert r.status_code == 403
    assert client.post(f"/api/assessments/{a['id']}/sign", json={"attestation": True}, headers=nurse).status_code == 403


def test_override_requires_reason_and_is_audited(client, anesth):
    a = new_assessment(client, anesth, next(c for c in CASES if c["key"] == "unstable_angina")["data"])
    r = client.post(f"/api/assessments/{a['id']}/decisions", json={"target_type": "alert", "target_id": "acs-active", "action": "override"}, headers=anesth)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "reason_required"
    r = client.post(f"/api/assessments/{a['id']}/decisions", json={"target_type": "alert", "target_id": "acs-active", "action": "override", "reason": "Cardiology reviewed, stable"}, headers=anesth)
    assert r.status_code == 201
    log = client.get("/api/audit", params={"entity_id": "acs-active"}, headers=anesth).json()
    assert any(l["action"] == "decision_override" for l in log)


def test_decision_goes_stale_when_inputs_change(client, anesth):
    a = new_assessment(client, anesth, next(c for c in CASES if c["key"] == "apixaban_spinal")["data"])
    a = client.post(f"/api/assessments/{a['id']}/decisions", json={"target_type": "medication_plan", "target_id": "m1", "action": "accept"}, headers=anesth).json()
    plan = a["evaluation"]["medication_plans"][0]
    assert plan["decision"]["stale"] is False
    d = a["data"]
    d["surgery"]["scheduled_at"] = "2026-12-21T09:00:00+03:00"
    a2 = client.put(f"/api/assessments/{a['id']}", json={"data": d, "revision": a["revision"]}, headers=anesth).json()
    assert a2["evaluation"]["medication_plans"][0]["decision"]["stale"] is True


def test_sign_flow_and_immutability(client, anesth):
    a = new_assessment(client, anesth, next(c for c in CASES if c["key"] == "healthy_minor")["data"])
    aid = a["id"]
    r = client.post(f"/api/assessments/{aid}/sign", json={"attestation": True}, headers=anesth)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "asa_unconfirmed"
    # override ASA without reason -> rejected
    assert client.post(f"/api/assessments/{aid}/asa", json={"asa": "II"}, headers=anesth).status_code == 422
    assert client.post(f"/api/assessments/{aid}/asa", json={"asa": "I"}, headers=anesth).status_code == 200
    r = client.post(f"/api/assessments/{aid}/sign", json={"attestation": True}, headers=anesth)
    assert r.status_code == 201, r.text
    rep = r.json()
    assert rep["version"] == 1
    # cannot edit a signed assessment
    full = client.get(f"/api/assessments/{aid}", headers=anesth).json()
    assert client.put(f"/api/assessments/{aid}", json={"data": full["data"], "revision": full["revision"]}, headers=anesth).status_code == 409
    # DB refuses changes to signed reports and audit logs
    import pytest
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):
        with engine.begin() as c:
            c.execute(text("UPDATE signed_reports SET content_sha256='x' WHERE id=:i"), {"i": rep["id"]})
    with pytest.raises(DBAPIError):
        with engine.begin() as c:
            c.execute(text("DELETE FROM audit_logs"))
    # PDF readable
    pdf = client.get(f"/api/reports/{rep['id']}/pdf", headers=anesth)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # amendment creates v2, v1 unchanged
    client.post(f"/api/assessments/{aid}/amend", headers=anesth)
    full = client.get(f"/api/assessments/{aid}", headers=anesth).json()
    d = full["data"]
    d["final"]["note"] = "Amended note"
    client.put(f"/api/assessments/{aid}", json={"data": d, "revision": full["revision"]}, headers=anesth)
    assert client.post(f"/api/assessments/{aid}/sign", json={"attestation": True}, headers=anesth).json()["detail"]["code"] == "amendment_reason_required"
    r2 = client.post(f"/api/assessments/{aid}/sign", json={"attestation": True, "amendment_reason": "Note corrected"}, headers=anesth).json()
    assert r2["version"] == 2 and r2["supersedes_id"] == rep["id"]
    v1 = client.get(f"/api/reports/{rep['id']}", headers=anesth).json()
    assert v1["snapshot"]["data"]["final"]["note"] == "" and v1["content_sha256"] == rep["content_sha256"]


def test_critical_alerts_block_signing_until_acknowledged(client, anesth):
    a = new_assessment(client, anesth, next(c for c in CASES if c["key"] == "septic_laparotomy")["data"])
    aid = a["id"]
    asa = a["evaluation"]["asa"]["suggested_display"]
    client.post(f"/api/assessments/{aid}/asa", json={"asa": asa}, headers=anesth)
    r = client.post(f"/api/assessments/{aid}/sign", json={"attestation": True}, headers=anesth)
    assert r.status_code == 422 and "sepsis" in r.json()["detail"]["unacknowledged"]


def test_reference_endpoints(client, anesth):
    meds = client.get("/api/medications", params={"q": "plavix"}, headers=anesth).json()
    assert meds[0]["generic"] == "clopidogrel"
    procs = client.get("/api/procedures", params={"q": "ureter"}, headers=anesth).json()
    assert procs["items"][0]["code"] == "URO_URS" and procs["meta"]["reviewed"] is False
    dash = client.get("/api/dashboard", headers=anesth).json()
    assert dash["counters"]["critical_alerts"] > 0


def test_no_real_identifiers_in_seed(client, anesth):
    pts = client.get("/api/patients", headers=anesth).json()
    seeded = [p for p in pts if p["hospital_number"].startswith("SYN-")]
    assert seeded and all(p["synthetic"] and p["full_name"].startswith("SYN ") for p in seeded)
