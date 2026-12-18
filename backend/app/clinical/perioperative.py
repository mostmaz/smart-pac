"""Intraoperative risk matrix and postoperative disposition (qualitative).

No numerical ICU probability is generated: no independently validated model for
this purpose is implemented. Output is a qualitative, clinician-reviewed suggestion.
Local criteria are labelled local policy.
"""
from __future__ import annotations

from app.clinical.context import Context

QUALITATIVE = "Qualitative concern - no validated probability"


def intraop_matrix(ctx: Context, alerts: list[dict]) -> list[dict]:
    rows = []
    alert_ids = {a["id"] for a in alerts}
    cad = ctx.any_present("ischemic_heart_disease", "cabg", "pci_stent", "myocardial_infarction") == "present"
    if cad:
        rows.append({"risk": "Myocardial ischaemia", "factors": ["Coronary artery disease"], "considerations": ["Avoid hypotension and tachycardia", "Continue beta-blocker if chronic"],
                     "monitoring": ["5-lead ECG with ST analysis"], "preparation": ["Vasopressor available"], "level": QUALITATIVE})
    if ctx.f("heart_failure") == "present" or (ctx.pac.investigations.ef_percent or 100) < 40:
        rows.append({"risk": "Heart failure / haemodynamic instability", "factors": ["Heart failure or reduced EF"], "considerations": ["Goal-directed fluids"],
                     "monitoring": ["Consider arterial line", "Consider cardiac output monitoring"], "preparation": ["Inotrope/vasopressor available"], "level": QUALITATIVE})
    if "difficult-airway" in alert_ids or ctx.pac.prior.difficult_intubation.status == "present":
        rows.append({"risk": "Difficult airway", "factors": [a for a in next((x["supporting"] for x in alerts if x["id"] == "difficult-airway"), [])],
                     "considerations": ["Plan A-D strategy", "Consider awake technique if indicated"], "monitoring": ["Capnography"],
                     "preparation": ["Videolaryngoscope", "Second-generation SGA", "Front-of-neck access kit", "Experienced help"], "level": QUALITATIVE})
    if ctx.f("osa") == "present" or (ctx.bmi or 0) >= 35:
        rows.append({"risk": "Hypoxaemia / airway obstruction", "factors": ["OSA or BMI >= 35"], "considerations": ["Ramped position, preoxygenation", "Minimise opioids"],
                     "monitoring": ["Continuous SpO2 into recovery"], "preparation": ["CPAP availability"], "level": QUALITATIVE})
    if ctx.any_present("copd", "asthma") == "present":
        rows.append({"risk": "Bronchospasm", "factors": ["COPD/asthma"], "considerations": ["Consider regional technique where appropriate", "Bronchodilator available"],
                     "monitoring": ["Airway pressures, capnography"], "preparation": ["Salbutamol"], "level": QUALITATIVE})
    if ctx.procedure and ctx.procedure["bleeding_risk"] == "high" or any(a["id"] in ("dapt", "triple-or-dual-pathway") for a in alerts):
        rows.append({"risk": "Haemorrhage / transfusion", "factors": [f for f, c in [("High bleeding-risk procedure", ctx.procedure and ctx.procedure["bleeding_risk"] == "high"), ("Antithrombotic therapy", any(a["id"] in ("dapt", "triple-or-dual-pathway") for a in alerts))] if c],
                     "considerations": ["Blood conservation strategy", "Antifibrinolytic per local protocol"], "monitoring": ["Hb / point-of-care coagulation if bleeding"],
                     "preparation": ["Group and screen / crossmatch per local MSBOS", "Platelets availability if on antiplatelets (per haematology/local policy)"], "level": QUALITATIVE})
    if ctx.f("diabetes") == "present" or ctx.f("diabetes_on_insulin") == "present":
        rows.append({"risk": "Glycaemic abnormality", "factors": ["Diabetes"], "considerations": ["Perioperative glucose protocol"], "monitoring": ["Capillary glucose hourly"], "preparation": [], "level": QUALITATIVE})
    if ctx.f("ckd") == "present":
        rows.append({"risk": "Acute kidney injury", "factors": ["CKD"], "considerations": ["Avoid nephrotoxins and hypotension"], "monitoring": ["Urine output"], "preparation": [], "level": QUALITATIVE})
    rows.append({"risk": "Residual neuromuscular blockade", "factors": ["Any use of NMBA"], "considerations": ["Reversal guided by monitoring"], "monitoring": ["Quantitative neuromuscular monitoring"], "preparation": [], "level": "Standard practice"})
    return rows


def disposition(ctx: Context, scores: dict, alerts: list[dict]) -> dict:
    reasons: list[str] = []
    level = 0  # 0 routine PACU/ward, 1 monitored ward / extended PACU, 2 HDU, 3 ICU
    crit = [a for a in alerts if a["severity"] == "critical"]
    if ctx.f("sepsis") == "present":
        reasons.append("Sepsis - likely need for organ support")
        level = max(level, 3)
    if ctx.urgency == "emergency" and ctx.procedure and ctx.procedure["esc_risk"] == "high":
        reasons.append("Emergency high-risk surgery")
        level = max(level, 2)
    if ctx.procedure and ctx.procedure["fluid_shift"] == "high":
        reasons.append("Major fluid shifts expected")
        level = max(level, 2)
    if ctx.f("heart_failure") == "present" and (ctx.pac.investigations.ef_percent or 100) < 35:
        reasons.append("Heart failure with severely reduced EF")
        level = max(level, 2)
    if any(a["id"] == "hypoxaemia" for a in alerts) or ctx.f("home_oxygen") == "present":
        reasons.append("Baseline hypoxaemia / home oxygen")
        level = max(level, 2)
    if ctx.f("osa") == "present" or scores.get("stop_bang", {}).get("category") == "high risk of OSA":
        reasons.append("OSA / high STOP-Bang: continuous SpO2 monitoring postoperatively")
        level = max(level, 1)
    if (ctx.pac.examination.clinical_frailty_scale or 0) >= 6:
        reasons.append("Moderate-severe frailty")
        level = max(level, 1)
    ariscat = scores.get("ariscat", {})
    if ariscat.get("category") == "high risk":
        reasons.append("ARISCAT high risk of pulmonary complications")
        level = max(level, 1)
    if crit:
        reasons.append(f"{len(crit)} unresolved critical alert(s)")
    destinations = ["routine PACU then ward", "extended PACU / monitored ward", "HDU", "ICU"]
    unknown_inputs = []
    if ctx.procedure is None:
        unknown_inputs.append("Procedure")
    if ctx.urgency is None:
        unknown_inputs.append("Urgency")
    return {
        "suggested": destinations[level],
        "reasons": reasons or ["No factors identified from recorded data"],
        "critical_care_likelihood": ["low (qualitative)", "low-moderate (qualitative)", "moderate (qualitative)", "high (qualitative)"][level],
        "expected_organ_support": ["none anticipated", "none anticipated", "possible", "likely"][level] if not unknown_inputs else "uncertain",
        "bed_request_consideration": level >= 2,
        "uncertainty": unknown_inputs,
        "escalation_criteria": ["New oxygen requirement or rising RR", "Hypotension requiring vasopressor", "Reduced GCS / delirium", "Oliguria", "Bleeding requiring transfusion"],
        "note": "Qualitative suggestion; no numerical ICU probability. Local admission criteria apply (local policy). Requires clinician approval and postoperative reassessment.",
        "planned": True,
        "reviewed": False,
    }
