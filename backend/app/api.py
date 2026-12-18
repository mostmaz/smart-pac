from __future__ import annotations

import hashlib
import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import auth
from app.auth import CLINICAL_DECIDE, CLINICAL_EDIT, SIGNERS, audit, current_user, require
from app.clinical import engine, medications, procedures
from app.clinical.engine import ENGINE_VERSIONS, fingerprint
from app.db import get_db
from app.models import Assessment, AssessmentStatus, AuditLog, ClinicianDecision, Patient, Role, SignedReport, User
from app.reports import render_pdf
from app.schemas_pac import PACData

router = APIRouter(prefix="/api")


def err(status: int, code: str, message: str, **extra):
    raise HTTPException(status, detail={"code": code, "message": message, **extra})


# ------------------------------------------------------------------ auth
@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == form.username))
    if not user or not user.active or not auth.verify_password(form.password, user.password_hash):
        audit(db, None, "login_failed", "user", form.username[:64])
        db.commit()
        err(401, "invalid_credentials", "Incorrect username or password")
    audit(db, user, "login", "user", user.id)
    db.commit()
    return {"access_token": auth.create_token(user), "token_type": "bearer", "user": _user(user)}


def _user(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role.value}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return _user(user)


# ------------------------------------------------------------------ patients
class PatientIn(BaseModel):
    hospital_number: str = Field(min_length=1, max_length=64)
    full_name: str = Field(min_length=1, max_length=200)
    date_of_birth: date | None = None
    sex: str | None = Field(default=None, pattern="^[FM]$")


def _patient(p: Patient) -> dict:
    age = None
    if p.date_of_birth:
        dob = date.fromisoformat(p.date_of_birth)
        t = date.today()
        age = t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))
    return {"id": p.id, "hospital_number": p.hospital_number, "full_name": p.full_name, "date_of_birth": p.date_of_birth,
            "sex": p.sex, "age": age, "synthetic": p.synthetic}


@router.get("/patients")
def list_patients(q: str = "", db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(Patient).order_by(Patient.created_at.desc())
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Patient.full_name.ilike(like) | Patient.hospital_number.ilike(like))
    return [_patient(p) for p in db.scalars(stmt.limit(200))]


@router.post("/patients", status_code=201)
def create_patient(body: PatientIn, db: Session = Depends(get_db), user: User = Depends(require(*CLINICAL_EDIT))):
    if db.scalar(select(Patient).where(Patient.hospital_number == body.hospital_number)):
        err(409, "duplicate_hospital_number", "A patient with this hospital number already exists")
    p = Patient(hospital_number=body.hospital_number, full_name=body.full_name,
                date_of_birth=body.date_of_birth.isoformat() if body.date_of_birth else None, sex=body.sex)
    db.add(p)
    db.flush()
    audit(db, user, "create", "patient", p.id)
    db.commit()
    return _patient(p)


@router.get("/patients/{pid}")
def get_patient(pid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    p = db.get(Patient, pid) or err(404, "not_found", "Patient not found")
    audit(db, user, "view", "patient", pid)
    db.commit()
    return {**_patient(p), "assessments": [_assessment_summary(a, run_engine=False) for a in sorted(p.assessments, key=lambda a: a.created_at, reverse=True)]}


# ------------------------------------------------------------------ assessments
def _decisions(a: Assessment) -> list[dict]:
    return [{"id": d.id, "target_type": d.target_type, "target_id": d.target_id, "action": d.action, "reason": d.reason,
             "input_fingerprint": d.input_fingerprint, "user_id": d.user_id, "created_at": d.created_at.isoformat()}
            for d in sorted(a.decisions, key=lambda d: d.created_at)]


def _evaluate(a: Assessment) -> dict:
    pac = PACData.model_validate(a.data or {})
    return engine.run(pac, a.patient.sex, _decisions(a))


def _assessment_summary(a: Assessment, run_engine: bool = True) -> dict:
    pac = PACData.model_validate(a.data or {})
    s = {
        "id": a.id, "patient_id": a.patient_id, "status": a.status.value, "mode": a.mode, "current_stage": a.current_stage,
        "procedure": pac.surgery.procedure, "surgeon": pac.surgery.surgeon, "specialty": pac.surgery.specialty,
        "scheduled_at": pac.surgery.scheduled_at, "urgency": pac.surgery.urgency, "confirmed_asa": a.confirmed_asa,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None, "revision": a.revision,
        "planned_disposition": pac.final.planned_disposition,
    }
    if run_engine:
        ev = _evaluate(a)
        s.update({"provisional_asa": ev["asa"]["suggested_display"], "overall_status": ev["overall_status"],
                  "unresolved_critical": ev["unresolved_critical"], "open_questions": ev["required_questions_open"],
                  "pending_investigations": sum(1 for i in ev["investigations"] if i["classification"] in ("indicated", "consider") and not i.get("decision")),
                  "optimisation_items": len(ev["problems"]), "suggested_disposition": ev["disposition"]["suggested"],
                  "medication_deadlines": [{"generic": p["generic"], "timeline": [t for t in p["timeline"] if t["kind"] == "draft"]} for p in ev["medication_plans"] if p["timeline"]]})
    return s


class AssessmentCreate(BaseModel):
    patient_id: str
    mode: str = Field(default="rapid", pattern="^(rapid|comprehensive)$")


@router.post("/assessments", status_code=201)
def create_assessment(body: AssessmentCreate, db: Session = Depends(get_db), user: User = Depends(require(*CLINICAL_EDIT))):
    p = db.get(Patient, body.patient_id) or err(404, "not_found", "Patient not found")
    # Repeated assessments supported: each is a new record.
    a = Assessment(patient_id=p.id, mode=body.mode, data=PACData().model_dump(mode="json"), responsible_user_id=user.id)
    db.add(a)
    db.flush()
    audit(db, user, "create", "assessment", a.id, {"patient_id": p.id})
    db.commit()
    db.refresh(a)
    return _assessment_full(a)


@router.get("/assessments")
def list_assessments(status: str | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    stmt = select(Assessment).order_by(Assessment.updated_at.desc()).limit(200)
    if status:
        stmt = stmt.where(Assessment.status == AssessmentStatus(status))
    rows = []
    for a in db.scalars(stmt):
        rows.append({**_assessment_summary(a), "patient": _patient(a.patient)})
    return rows


def _assessment_full(a: Assessment) -> dict:
    return {**_assessment_summary(a, run_engine=False), "patient": _patient(a.patient), "data": a.data,
            "confirmed_asa_reason": a.confirmed_asa_reason, "evaluation": _evaluate(a), "decisions": _decisions(a)}


@router.get("/assessments/{aid}")
def get_assessment(aid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    audit(db, user, "view", "assessment", aid)
    db.commit()
    return _assessment_full(a)


class AssessmentUpdate(BaseModel):
    data: dict
    revision: int
    current_stage: int | None = Field(default=None, ge=1, le=10)
    mode: str | None = Field(default=None, pattern="^(rapid|comprehensive)$")


@router.put("/assessments/{aid}")
def save_assessment(aid: str, body: AssessmentUpdate, db: Session = Depends(get_db), user: User = Depends(require(*CLINICAL_EDIT))):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    if a.status == AssessmentStatus.signed:
        err(409, "signed_immutable", "Signed assessments cannot be edited. Create an amendment.")
    if body.revision != a.revision:
        err(409, "revision_conflict", "This assessment was changed elsewhere. Reload before saving.", current_revision=a.revision)
    try:
        pac = PACData.model_validate(body.data)
    except ValidationError as e:
        err(422, "validation_error", "PAC data failed validation", errors=json.loads(e.json()))
    medications.enrich(pac)
    old = a.data or {}
    new = pac.model_dump(mode="json")
    changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
    a.data = new
    a.revision += 1
    if body.current_stage:
        a.current_stage = body.current_stage
    if body.mode:
        a.mode = body.mode
    if a.status == AssessmentStatus.draft:
        a.status = AssessmentStatus.in_progress
    if changed:
        audit(db, user, "update", "assessment", aid, {"sections": changed, "revision": a.revision})
    db.commit()
    db.refresh(a)
    return _assessment_full(a)


@router.post("/evaluate")
def evaluate_unsaved(body: dict, sex: str | None = Query(default=None, pattern="^[FM]$"), user: User = Depends(current_user)):
    """Stateless evaluation (for live preview). Nothing is stored."""
    try:
        pac = PACData.model_validate(body)
    except ValidationError as e:
        err(422, "validation_error", "PAC data failed validation", errors=json.loads(e.json()))
    return engine.run(pac, sex)


class DecisionIn(BaseModel):
    target_type: str = Field(pattern="^(alert|problem|investigation|medication_plan|question)$")
    target_id: str
    action: str = Field(pattern="^(acknowledge|override|accept|modify|dismiss|ordered|available|deferred|not_indicated|resolved)$")
    reason: str | None = None


@router.post("/assessments/{aid}/decisions", status_code=201)
def add_decision(aid: str, body: DecisionIn, db: Session = Depends(get_db), user: User = Depends(require(*CLINICAL_DECIDE))):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    if a.status == AssessmentStatus.signed:
        err(409, "signed_immutable", "Signed assessments cannot be changed.")
    if body.action in ("override", "dismiss", "modify", "deferred", "not_indicated") and not (body.reason or "").strip():
        err(422, "reason_required", f"A reason is required to {body.action}.")
    ev = _evaluate(a)
    pool = {"alert": ev["alerts"], "problem": ev["problems"], "investigation": ev["investigations"],
            "medication_plan": [{**p, "id": p["medication_id"]} for p in ev["medication_plans"]], "question": ev["questions"]}[body.target_type]
    item = next((i for i in pool if i["id"] == body.target_id), None)
    if item is None:
        err(404, "target_not_found", "That item is not currently active for this assessment")
    fp = item.get("fingerprint") or fingerprint(item)
    d = ClinicianDecision(assessment_id=aid, target_type=body.target_type, target_id=body.target_id, action=body.action,
                          reason=body.reason, input_fingerprint=fp, user_id=user.id)
    db.add(d)
    audit(db, user, f"decision_{body.action}", body.target_type, body.target_id, {"assessment_id": aid, "reason": body.reason})
    db.commit()
    db.refresh(a)
    return _assessment_full(a)


class ASAConfirm(BaseModel):
    asa: str = Field(pattern="^(I|II|III|IV|V|VI)E?$")
    reason: str | None = None


@router.post("/assessments/{aid}/asa")
def confirm_asa(aid: str, body: ASAConfirm, db: Session = Depends(get_db), user: User = Depends(require(*CLINICAL_DECIDE))):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    if a.status == AssessmentStatus.signed:
        err(409, "signed_immutable", "Signed assessments cannot be changed.")
    ev = _evaluate(a)
    suggested = ev["asa"]["suggested_display"]
    if body.asa != suggested and not (body.reason or "").strip():
        err(422, "reason_required", "A reason is required when the confirmed ASA differs from the provisional suggestion.")
    a.confirmed_asa, a.confirmed_asa_reason = body.asa, body.reason
    audit(db, user, "asa_confirm", "assessment", aid, {"provisional": suggested, "confirmed": body.asa, "reason": body.reason})
    db.commit()
    db.refresh(a)
    return _assessment_full(a)


# ------------------------------------------------------------------ reports
class SignIn(BaseModel):
    attestation: bool
    amendment_reason: str | None = None


def _snapshot(a: Assessment, user: User) -> dict:
    return {"patient": _patient(a.patient), "data": a.data, "evaluation": _evaluate(a), "confirmed_asa": a.confirmed_asa,
            "confirmed_asa_reason": a.confirmed_asa_reason, "decisions": _decisions(a), "signed_by": _user(user)}


@router.post("/assessments/{aid}/sign", status_code=201)
def sign(aid: str, body: SignIn, db: Session = Depends(get_db), user: User = Depends(require(*SIGNERS))):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    if not body.attestation:
        err(422, "attestation_required", "You must attest that you have reviewed the assessment.")
    if not a.confirmed_asa:
        err(422, "asa_unconfirmed", "ASA physical status must be confirmed before signing.")
    ev = _evaluate(a)
    stale = [x["id"] for x in ev["alerts"] + ev["problems"] if x.get("decision", {}).get("stale")]
    unack = [x["id"] for x in ev["alerts"] if x["severity"] == "critical" and x.get("requires_acknowledgement") and not x.get("decision")]
    if stale or unack:
        err(422, "unresolved_alerts", "Critical alerts must be acknowledged and stale decisions re-reviewed before signing.", stale=stale, unacknowledged=unack)
    prev = db.scalar(select(SignedReport).where(SignedReport.assessment_id == aid).order_by(SignedReport.version.desc()))
    if prev and not (body.amendment_reason or "").strip():
        err(422, "amendment_reason_required", "This assessment already has a signed report; an amendment reason is required.")
    snap = _snapshot(a, user)
    digest = hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest()
    r = SignedReport(assessment_id=aid, version=(prev.version + 1) if prev else 1, supersedes_id=prev.id if prev else None,
                     amendment_reason=body.amendment_reason, snapshot=snap, content_sha256=digest, engine_versions=ENGINE_VERSIONS, signed_by=user.id)
    db.add(r)
    a.status = AssessmentStatus.signed
    db.flush()
    audit(db, user, "sign" if not prev else "amend_sign", "report", r.id, {"assessment_id": aid, "version": r.version, "sha256": digest})
    db.commit()
    return _report(r)


@router.post("/assessments/{aid}/amend")
def reopen_for_amendment(aid: str, db: Session = Depends(get_db), user: User = Depends(require(*SIGNERS))):
    """Reopen a signed assessment. The previous signed report stays unchanged; a new signature creates version+1."""
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    if a.status != AssessmentStatus.signed:
        err(409, "not_signed", "Only signed assessments can be reopened for amendment.")
    a.status = AssessmentStatus.in_progress
    audit(db, user, "reopen_for_amendment", "assessment", aid)
    db.commit()
    db.refresh(a)
    return _assessment_full(a)


def _report(r: SignedReport) -> dict:
    return {"id": r.id, "assessment_id": r.assessment_id, "version": r.version, "supersedes_id": r.supersedes_id,
            "amendment_reason": r.amendment_reason, "content_sha256": r.content_sha256, "signed_by": r.signed_by,
            "signed_at": r.signed_at.isoformat(), "engine_versions": r.engine_versions}


@router.get("/assessments/{aid}/reports")
def list_reports(aid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return [_report(r) for r in db.scalars(select(SignedReport).where(SignedReport.assessment_id == aid).order_by(SignedReport.version))]


@router.get("/reports/{rid}")
def get_report(rid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.get(SignedReport, rid) or err(404, "not_found", "Report not found")
    return {**_report(r), "snapshot": r.snapshot}


@router.get("/reports/{rid}/pdf")
def report_pdf(rid: str, condensed: bool = False, db: Session = Depends(get_db), user: User = Depends(current_user)):
    r = db.get(SignedReport, rid) or err(404, "not_found", "Report not found")
    audit(db, user, "export_pdf", "report", rid)
    db.commit()
    pdf = render_pdf(r.snapshot, report_meta=_report(r), condensed=condensed)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="PAC-{r.version}.pdf"'})


@router.get("/assessments/{aid}/preview.pdf")
def preview_pdf(aid: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    a = db.get(Assessment, aid) or err(404, "not_found", "Assessment not found")
    pdf = render_pdf(_snapshot(a, user), report_meta=None)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="PAC-draft.pdf"'})


# ------------------------------------------------------------------ reference data
@router.get("/medications")
def med_lookup(q: str = "", user: User = Depends(current_user)):
    return medications.lookup(q)


@router.get("/procedures")
def proc_lookup(q: str = "", user: User = Depends(current_user)):
    return {"meta": procedures.CATALOGUE_META, "items": procedures.search(q)}


@router.get("/guidelines")
def guideline_registry(user: User = Depends(current_user)):
    from app.clinical import rules
    srcs = [rules.ESC22, rules.ESAIC_PREOP, rules.ESRA22, rules.ASA_PS] + procedures.CATALOGUE_META["sources"]
    return {"sources": srcs, "engine_versions": ENGINE_VERSIONS,
            "note": "No source has been verified in this build. Verify current versions, amendments and recommendation wording before activation."}


# ------------------------------------------------------------------ dashboard & audit
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = [{**_assessment_summary(a), "patient": _patient(a.patient)} for a in db.scalars(select(Assessment).order_by(Assessment.updated_at.desc()).limit(200))]
    today = date.today().isoformat()
    counters = {
        "todays_assessments": sum(1 for r in rows if (r["updated_at"] or "").startswith(today)),
        "pending_review": sum(1 for r in rows if r["status"] in ("in_progress", "pending_review")),
        "pending_investigations": sum(1 for r in rows if r["pending_investigations"] and r["status"] != "signed"),
        "optimisation": sum(1 for r in rows if r["overall_status"] in ("optimisation_required", "unstable_urgent_specialist_review") and r["status"] != "signed"),
        "critical_alerts": sum(r["unresolved_critical"] for r in rows if r["status"] != "signed"),
        "signed_reports": sum(1 for r in rows if r["status"] == "signed"),
        "upcoming_surgery": sum(1 for r in rows if (r["scheduled_at"] or "") >= today),
        "anticipated_hdu_icu": sum(1 for r in rows if r["suggested_disposition"] in ("HDU", "ICU") or r["planned_disposition"] in ("hdu", "icu")),
    }
    return {"counters": counters, "rows": rows}


@router.get("/audit")
def audit_log(entity_id: str | None = None, db: Session = Depends(get_db), user: User = Depends(require(Role.admin, Role.anesthesiologist))):
    stmt = select(AuditLog).order_by(AuditLog.at.desc()).limit(500)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return [{"at": l.at.isoformat(), "user_id": l.user_id, "action": l.action, "entity_type": l.entity_type, "entity_id": l.entity_id, "detail": l.detail}
            for l in db.scalars(stmt)]
