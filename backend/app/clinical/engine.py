"""Integrated deterministic assessment.

Runs without any AI connectivity. Combines calculators, rules, medication module,
ASA suggestion and perioperative modules; attaches clinician decisions and marks
them STALE when the inputs they were made against have changed.
"""
from __future__ import annotations

import hashlib
import json

from app.clinical import asa, calculators, medications, perioperative, rules
from app.clinical.context import build_context
from app.clinical.procedures import CATALOGUE_META
from app.config import settings
from app.schemas_pac import PACData

ENGINE_VERSIONS = {
    "engine": "0.1.0",
    "calculators": calculators.CALCULATOR_ENGINE_VERSION,
    "rules": rules.RULES_ENGINE_VERSION,
    "procedure_catalogue": CATALOGUE_META["version"],
    "antithrombotic_intervals": "0.1.0-draft-unverified",
    "pac_schema": 1,
}


def fingerprint(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def _gate(items: list[dict], key: str = "reviewed") -> tuple[list[dict], int]:
    """In production, unreviewed outputs are suppressed. Returns (items, suppressed_count)."""
    if settings.allow_unreviewed_rules:
        return items, 0
    kept = [i for i in items if i.get(key)]
    return kept, len(items) - len(kept)


def _answered(q: dict, pac: PACData) -> bool:
    qid = q["id"]
    if qid.startswith("last_dose_"):
        mid = qid.removeprefix("last_dose_")
        return any(m.id == mid and m.last_dose_at for m in pac.history.medications)
    if qid == "surgery_urgency":
        return pac.surgery.urgency is not None
    if qid == "fc_two_flights":
        return pac.examination.climbs_two_flights != "unknown"
    v = pac.answers.get(qid)
    return v not in (None, "", "unknown")


def run(pac: PACData, sex: str | None, decisions: list[dict] | None = None) -> dict:
    ctx = build_context(pac, sex)
    score_list = [s.to_dict() for s in calculators.run_all(ctx)]
    scores = {s["id"]: s for s in score_list}
    ro = rules.evaluate(ctx).to_dict()
    med_plans = medications.antithrombotic_plans(ctx)
    for p in med_plans:
        if p.get("neuraxial_conflict"):
            ro["alerts"].append({
                "id": f"neuraxial-timing-{p['medication_id']}", "severity": "critical", "title": f"Unsafe neuraxial timing: {p['generic']}",
                "detail": "Last dose falls inside the (draft) neuraxial interval.", "action": "Reconsider neuraxial technique or timing; verify interval against ESAIC/ESRA 2022.",
                "supporting": [w for w in p["warnings"] if "NEURAXIAL" in w], "source": p["sources"][0] if p["sources"] else {},
                "rule_id": "AT-NEURAX", "reviewed": False, "requires_acknowledgement": True,
            })
    med_notes = medications.other_medication_notes(ctx)
    asa_s = asa.suggest(ctx)
    intraop = perioperative.intraop_matrix(ctx, ro["alerts"])
    dispo = perioperative.disposition(ctx, scores, ro["alerts"])

    # Questions: attach answer state
    for q in ro["questions"]:
        q["answered"] = _answered(q, pac)
        q["answer"] = pac.answers.get(q["id"])

    # Fingerprints and decisions
    decisions = decisions or []
    by_target: dict[tuple[str, str], dict] = {}
    for d in decisions:  # latest wins
        by_target[(d["target_type"], d["target_id"])] = d
    for kind, items in (("alert", ro["alerts"]), ("problem", ro["problems"]), ("investigation", ro["investigations"])):
        for it in items:
            it["fingerprint"] = fingerprint({k: v for k, v in it.items() if k not in ("fingerprint", "decision")})
            d = by_target.get((kind, it["id"]))
            if d:
                it["decision"] = {**d, "stale": d["input_fingerprint"] != it["fingerprint"]}
    for p in med_plans:
        p["fingerprint"] = fingerprint({k: v for k, v in p.items() if k != "fingerprint"})
        d = by_target.get(("medication_plan", p["medication_id"]))
        if d:
            p["decision"] = {**d, "stale": d["input_fingerprint"] != p["fingerprint"]}

    # Production gating
    suppressed = 0
    for key in ("alerts", "questions", "investigations", "problems"):
        ro[key], n = _gate(ro[key])
        suppressed += n
    if not settings.allow_unreviewed_rules:
        for s in score_list:
            if not s["reviewed"] and s["status"] != "not_applicable":
                s["status"] = "disabled_unreviewed"
                s["total"] = s["category"] = s["probability"] = None
        for p in med_plans:
            if not p["verified_intervals"]:
                p["timeline"] = []
                p["status"] = "disabled_unreviewed"

    # Overall optimisation status (never "cleared")
    unresolved_critical = [a for a in ro["alerts"] if a["severity"] == "critical" and not (a.get("decision") and not a["decision"]["stale"])]
    required_open = [q for q in ro["questions"] if q["required"] and not q["answered"]]
    if any(a["severity"] == "critical" and a["id"] in ("acs-active", "hf-decompensated", "sepsis", "as-severe-symptomatic") for a in ro["alerts"]):
        overall = "unstable_urgent_specialist_review"
    elif ro["problems"]:
        overall = "optimisation_required"
    elif required_open or ctx.lab_problems:
        overall = "further_information_required"
    else:
        overall = "no_major_unresolved_issue_identified"

    missing_essentials = [label for label, ok in [
        ("Age", pac.header.age_years is not None), ("Weight", pac.header.weight_kg is not None), ("Height", pac.header.height_cm is not None),
        ("Procedure", bool(pac.surgery.procedure)), ("Urgency", pac.surgery.urgency is not None), ("Scheduled date/time", bool(pac.surgery.scheduled_at)),
        ("Allergy status", pac.history.drug_allergy.status != "unknown"), ("Airway assessment (Mallampati)", pac.examination.mallampati is not None),
        ("Functional capacity", pac.examination.climbs_two_flights != "unknown"),
    ] if not ok]

    expand_to_comprehensive = bool(
        ro["alerts"] or any(c in medications.ANTITHROMBOTIC_CLASSES for c in (medications.resolve(m.generic or m.brand)[1] for m in pac.history.medications))
        or pac.surgery.urgency == "emergency" or (ctx.procedure and ctx.procedure["esc_risk"] == "high")
        or (pac.examination.clinical_frailty_scale or 0) >= 5
    )

    return {
        "engine_versions": ENGINE_VERSIONS,
        "deterministic": True,
        "production_mode": not settings.allow_unreviewed_rules,
        "suppressed_unreviewed": suppressed,
        "bmi": ctx.bmi,
        "procedure": ctx.procedure,
        "scores": score_list,
        "alerts": ro["alerts"],
        "questions": ro["questions"],
        "investigations": ro["investigations"],
        "problems": ro["problems"],
        "medication_plans": med_plans,
        "medication_notes": med_notes,
        "asa": asa_s,
        "intraoperative": intraop,
        "disposition": dispo,
        "overall_status": overall,
        "unresolved_critical": len(unresolved_critical),
        "required_questions_open": len(required_open),
        "missing_essentials": missing_essentials,
        "lab_problems": ctx.lab_problems,
        "expand_to_comprehensive": expand_to_comprehensive,
        "disclaimer": "Decision support only. Not clinical clearance. All outputs require anaesthesiologist review.",
    }
