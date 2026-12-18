"""Provisional ASA physical status suggestion.

ASA PS is a clinical judgement. This module only proposes a class with the
supporting factors, missing information and an alternative class when uncertain.
It does NOT use age, surgical complexity or risk scores alone. The clinician must
confirm or override with a reason.
"""
from __future__ import annotations

from app.clinical.context import Context

DEFINITIONS = {
    "I": "A normal healthy patient",
    "II": "A patient with mild systemic disease",
    "III": "A patient with severe systemic disease",
    "IV": "A patient with severe systemic disease that is a constant threat to life",
    "V": "A moribund patient who is not expected to survive without the operation",
    "VI": "A declared brain-dead patient whose organs are being removed for donor purposes",
}
ORDER = ["I", "II", "III", "IV", "V", "VI"]

SOURCE = {"org": "ASA (non-European)", "title": "ASA Physical Status Classification System", "year": 2020,
          "url": "https://www.asahq.org/standards-and-practice-parameters/asa-physical-status-classification-system", "verified": False}

# condition -> (class it supports when present, condition text)
# Conservative mapping informed by the ASA example lists; requires clinician review.
SEVERE_III = {
    "cabg": "History of CABG / coronary artery disease",
    "pci_stent": "History of PCI/stent",
    "myocardial_infarction": "History of MI",
    "stroke_tia": "History of stroke/TIA",
    "copd": "COPD",
    "ckd": "Chronic kidney disease",
    "dialysis": "Regularly scheduled dialysis",
    "peripheral_arterial_disease": "Peripheral arterial disease",
    "pacemaker_icd": "Implanted pacemaker/ICD",
    "heart_failure": "Heart failure",
    "cirrhosis": "Cirrhosis / chronic liver disease",
    "home_oxygen": "Home oxygen",
}
MILD_II = {
    "hypertension": "Hypertension",
    "diabetes": "Diabetes",
    "asthma": "Asthma",
    "smoking": "Current smoker",
    "obesity": "Obesity",
    "thyroid": "Thyroid disease",
    "osa": "Obstructive sleep apnoea",
}
LIFE_THREAT_IV = {
    "unstable_angina": "Ongoing cardiac ischaemia / unstable angina",
    "sepsis": "Sepsis",
}


def suggest(ctx: Context) -> dict:
    supporting: list[str] = []
    level = 0  # index into ORDER
    for k, label in LIFE_THREAT_IV.items():
        if ctx.f(k) == "present":
            supporting.append(f"{label} -> supports ASA IV")
            level = max(level, 3)
    for k, label in SEVERE_III.items():
        if ctx.f(k) == "present":
            supporting.append(f"{label} -> supports ASA III if functional limitation or significant disease")
            level = max(level, 2)
    for k, label in MILD_II.items():
        if ctx.f(k) == "present":
            supporting.append(f"{label} -> supports ASA II if well controlled")
            level = max(level, 1)
    bmi = ctx.bmi
    if bmi is not None:
        if bmi >= 40:
            supporting.append(f"BMI {bmi} (>= 40) -> supports ASA III")
            level = max(level, 2)
        elif bmi > 30:
            supporting.append(f"BMI {bmi} (30-40) -> supports ASA II")
            level = max(level, 1)

    # Missing information: key domains still unknown
    domains = {
        "Cardiac status": ["hypertension", "ischemic_heart_disease", "heart_failure", "arrhythmia", "cardiac", "cabg", "pci_stent", "myocardial_infarction"],
        "Respiratory status": ["copd", "asthma", "osa", "respiratory"],
        "Diabetes / endocrine": ["diabetes", "diabetes_on_insulin", "thyroid"],
        "Renal status": ["ckd"],
        "Neurological status": ["stroke_tia", "cns"],
    }
    missing = [d for d, keys in domains.items() if all(ctx.f(k) == "unknown" for k in keys)]
    hf_symptom = ctx.pac.answers.get("hf_nyha") in ("III", "IV") or ctx.pac.answers.get("exertional_dyspnea") in ("NYHA III", "NYHA IV")
    if hf_symptom:
        supporting.append("Marked functional limitation (NYHA III-IV) -> supports ASA III-IV")
        level = max(level, 2)
    ef = ctx.pac.investigations.ef_percent
    if ef is not None and ef < 25:
        supporting.append(f"Severely reduced EF {ef}% -> supports ASA IV")
        level = max(level, 3)

    if ctx.pac.examination.climbs_two_flights == "unknown" and level >= 1:
        missing.append("Functional capacity")

    suggested = ORDER[level] if supporting or not missing else None
    alternative = None
    uncertain = bool(missing) or any("if" in s for s in supporting)
    if suggested and uncertain:
        alternative = ORDER[min(level + 1, 4)] if level >= 1 else None
    emergency = ctx.urgency == "emergency"
    return {
        "suggested": suggested,
        "suggested_display": (suggested + ("E" if emergency else "")) if suggested else None,
        "emergency_modifier": emergency,
        "alternative": alternative,
        "definition": DEFINITIONS.get(suggested or "", None),
        "supporting": supporting,
        "missing": missing,
        "status": "insufficient_data" if suggested is None else ("provisional_uncertain" if uncertain else "provisional"),
        "note": "Provisional suggestion only. ASA PS is not a mortality or ICU probability and must be confirmed by the anaesthesiologist.",
        "source": SOURCE,
        "reviewed": False,
    }
