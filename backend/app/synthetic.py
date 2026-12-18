"""Synthetic clinical test cases (spec section 21). No real patient data.

Each case: patient demographics, PAC data, and `expect` - assertions used by tests.
Dates are relative to a fixed reference so tests are deterministic.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=3))  # Asia/Baghdad
REF = datetime(2026, 12, 18, 8, 0, tzinfo=TZ)


def t(days: float = 0, hours: float = 0) -> str:
    return (REF + timedelta(days=days, hours=hours)).isoformat()


def F(status="present", **kw):
    return {"status": status, **kw}


def lab(v, u):
    return {"value": v, "unit": u}


CASES: list[dict] = [
    {
        "key": "healthy_minor", "name": "SYN Healthy Minor", "sex": "F", "dob": "1994-03-02",
        "data": {"header": {"age_years": 32, "weight_kg": 62, "height_cm": 165},
                 "surgery": {"procedure": "Knee arthroscopy", "procedure_code": "ORTHO_ARTHRO", "urgency": "elective", "scheduled_at": t(5), "expected_duration_min": 60, "surgeon": "SYN Surgeon A", "specialty": "Orthopaedics"},
                 "history": {"drug_allergy": F("absent")},
                 "medical": {"findings": {k: F("absent") for k in ["hypertension", "diabetes", "cardiac", "ischemic_heart_disease", "heart_failure", "arrhythmia", "copd", "asthma", "osa", "ckd", "stroke_tia", "smoking", "thyroid", "cns", "respiratory"]}},
                 "prior": {"ponv_history": F("absent")},
                 "examination": {"spo2": 99, "on_oxygen": "no", "pr_bpm": 72, "bp_systolic": 118, "bp_diastolic": 74, "mallampati": 1, "climbs_two_flights": "yes", "neck_circumference_cm": 33},
                 "answers": {"osa_snoring": "no", "osa_tired": "no", "osa_observed": "no", "postop_opioids_expected": "yes"},
                 "final": {"anesthesia_plan": ["GA"]}},
        "expect": {"asa": "I", "no_critical": True, "stop_bang_complete": True, "apfel_total": 3},
    },
    {
        "key": "htn_dm", "name": "SYN Controlled HTN DM", "sex": "M", "dob": "1968-06-10",
        "data": {"header": {"age_years": 58, "weight_kg": 88, "height_cm": 175},
                 "surgery": {"procedure": "Laparoscopic cholecystectomy", "procedure_code": "GS_LAPCHOLE", "urgency": "elective", "scheduled_at": t(7), "expected_duration_min": 90},
                 "history": {"medications": [{"id": "m1", "generic": "amlodipine"}, {"id": "m2", "generic": "metformin"}, {"id": "m3", "generic": "empagliflozin"}], "drug_allergy": F("absent")},
                 "medical": {"findings": {"hypertension": F(control="controlled"), "diabetes": F(control="controlled"), "diabetes_on_insulin": F("absent"), "ischemic_heart_disease": F("absent"), "heart_failure": F("absent"), "stroke_tia": F("absent")}},
                 "investigations": {"labs": {"hba1c": lab(6.9, "%"), "creatinine": lab(1.0, "mg/dL"), "hb": lab(14.2, "g/dL")}},
                 "examination": {"climbs_two_flights": "yes", "mallampati": 2}},
        "expect": {"asa": "II", "questions_include": ["sglt2_last_dose", "dm_type"], "rcri_total": 1},
    },
    {
        "key": "cabg_urs", "name": "SYN CABG PAD URS", "sex": "M", "dob": "1959-01-15",
        "data": {"header": {"age_years": 67, "weight_kg": 80, "height_cm": 170},
                 "surgery": {"procedure": "Ureteroscopy", "procedure_code": "URO_URS", "urgency": "elective", "scheduled_at": t(4), "expected_duration_min": 60, "anticipated_anesthesia": ["spinal"]},
                 "history": {"previous_operations": [{"procedure": "CABG", "year": 2024}, {"procedure": "Left peripheral arterial bypass"}, {"procedure": "Appendicectomy"}],
                             "medications": [{"id": "m1", "generic": "nebivolol"}, {"id": "m2", "generic": "atorvastatin"}, {"id": "m3", "generic": "spironolactone", "dose": "25 mg"},
                                             {"id": "m4", "generic": "aspirin", "indication": "secondary prevention", "last_dose_at": t(0)},
                                             {"id": "m5", "brand": "Plavix", "indication": "", "last_dose_at": t(0)}]},
                 "medical": {"findings": {"cabg": F(), "peripheral_arterial_disease": F(), "cardiac": F(), "cardiac_cath": F(), "smoking": F()}},
                 "investigations": {"labs": {"hb": lab(13.8, "g/dL"), "wbc": lab(9.8, "10^9/L"), "plt": lab(256, "10^9/L"), "urea": lab(6.5, "mmol/L"), "creatinine": lab(93, "umol/L")}, "virology": "negative"},
                 "final": {"anesthesia_plan": ["spinal"]}},
        "expect": {"asa": "III", "alerts_include": ["dapt"], "questions_include": ["post_cabg_pci", "dapt_reason", "current_chest_pain", "latest_ef", "fc_two_flights"],
                   "no_lmwh_substitution": True, "disposition_not_icu": True, "clopidogrel_missing_indication": True},
    },
    {
        "key": "recent_des_acs_urgent", "name": "SYN Recent DES Urgent", "sex": "M", "dob": "1962-09-01",
        "data": {"header": {"age_years": 64, "weight_kg": 85, "height_cm": 178},
                 "surgery": {"procedure": "Colectomy", "procedure_code": "GS_COLECTOMY", "urgency": "urgent", "scheduled_at": t(2)},
                 "history": {"medications": [{"id": "m1", "generic": "aspirin", "indication": "ACS PCI", "last_dose_at": t(0)}, {"id": "m2", "brand": "Brilinta", "indication": "ACS PCI 2 months ago", "last_dose_at": t(0)}]},
                 "medical": {"findings": {"pci_stent": F(details="DES 2 months ago after NSTEMI"), "myocardial_infarction": F(), "ischemic_heart_disease": F()}},
                 "answers": {"pci_indication": "ACS"}},
        "expect": {"alerts_include": ["dapt"], "questions_include": ["pci_date", "can_postpone", "dapt_indication"], "p2y12_stent_warning": True},
    },
    {
        "key": "unstable_angina", "name": "SYN Unstable Angina", "sex": "F", "dob": "1955-04-04",
        "data": {"header": {"age_years": 71, "weight_kg": 70, "height_cm": 158},
                 "surgery": {"procedure": "Total hip arthroplasty", "procedure_code": "ORTHO_THA", "urgency": "elective", "scheduled_at": t(10)},
                 "medical": {"findings": {"unstable_angina": F(), "ischemic_heart_disease": F()}}},
        "expect": {"alerts_include": ["acs-active"], "overall": "unstable_urgent_specialist_review", "postpone": True, "asa": "IV"},
    },
    {
        "key": "apixaban_spinal", "name": "SYN Apixaban Spinal", "sex": "F", "dob": "1950-02-02",
        "data": {"header": {"age_years": 76, "weight_kg": 68, "height_cm": 160},
                 "surgery": {"procedure": "Total knee arthroplasty", "procedure_code": "ORTHO_TKA", "urgency": "elective", "scheduled_at": t(2), "anticipated_anesthesia": ["spinal"]},
                 "history": {"medications": [{"id": "m1", "brand": "Eliquis", "dose": "5 mg", "frequency": "BD", "indication": "AF", "last_dose_at": t(0)}]},
                 "medical": {"findings": {"atrial_fibrillation": F(), "arrhythmia": F()}},
                 "investigations": {"labs": {"creatinine": lab(90, "umol/L")}},
                 "final": {"anesthesia_plan": ["spinal"]}},
        "expect": {"alerts_include": ["neuraxial-timing-m1"], "plan_status": "draft_requires_verification", "no_bridging": True},
    },
    {
        "key": "severe_hf", "name": "SYN Severe HF", "sex": "M", "dob": "1956-07-07",
        "data": {"header": {"age_years": 70, "weight_kg": 77, "height_cm": 172},
                 "surgery": {"procedure": "Inguinal hernia repair", "procedure_code": "GS_HERNIA", "urgency": "elective", "scheduled_at": t(6)},
                 "medical": {"findings": {"heart_failure": F(severity="severe")}},
                 "examination": {"basal_crackles": "present"},
                 "investigations": {"ef_percent": 20},
                 "answers": {"hf_orthopnea": "yes", "hf_nyha": "IV"}},
        "expect": {"alerts_include": ["hf-decompensated"], "asa": "IV", "overall": "unstable_urgent_specialist_review"},
    },
    {
        "key": "copd_hypoxaemia", "name": "SYN COPD Hypoxaemia", "sex": "M", "dob": "1952-12-12",
        "data": {"header": {"age_years": 74, "weight_kg": 60, "height_cm": 170},
                 "surgery": {"procedure": "Laparoscopic cholecystectomy", "procedure_code": "GS_LAPCHOLE", "urgency": "elective", "scheduled_at": t(5), "expected_duration_min": 150},
                 "medical": {"findings": {"copd": F(severity="severe"), "smoking": F(), "chest_infection": F("absent")}},
                 "examination": {"spo2": 88, "on_oxygen": "no"},
                 "investigations": {"labs": {"hb": lab(14, "g/dL")}}},
        "expect": {"alerts_include": ["hypoxaemia"], "investigations_include": ["inv-abg"], "ariscat_category": "high risk"},
    },
    {
        "key": "severe_as", "name": "SYN Severe AS", "sex": "F", "dob": "1946-05-05",
        "data": {"header": {"age_years": 80, "weight_kg": 58, "height_cm": 155},
                 "surgery": {"procedure": "Colectomy", "procedure_code": "GS_COLECTOMY", "urgency": "elective", "scheduled_at": t(8)},
                 "medical": {"findings": {"aortic_stenosis": F(severity="severe"), "valvular_disease": F()}},
                 "answers": {"as_severe_symptomatic": "yes"}},
        "expect": {"alerts_include": ["as-severe-symptomatic"], "overall": "unstable_urgent_specialist_review"},
    },
    {
        "key": "septic_laparotomy", "name": "SYN Septic Laparotomy", "sex": "M", "dob": "1970-08-08",
        "data": {"header": {"age_years": 56, "weight_kg": 90, "height_cm": 180},
                 "surgery": {"procedure": "Emergency laparotomy", "procedure_code": "GS_EXLAP", "urgency": "emergency", "scheduled_at": t(0, 2)},
                 "medical": {"findings": {"sepsis": F()}},
                 "examination": {"pr_bpm": 128, "bp_systolic": 85, "bp_diastolic": 50}},
        "expect": {"alerts_include": ["sepsis", "hr-abnormal"], "disposition": "ICU", "asa_emergency": True},
    },
    {
        "key": "ckd_anticoag", "name": "SYN CKD Anticoag", "sex": "F", "dob": "1949-10-10",
        "data": {"header": {"age_years": 77, "weight_kg": 55, "height_cm": 156},
                 "surgery": {"procedure": "TURP", "procedure_code": "URO_TURP", "urgency": "elective", "scheduled_at": t(5)},
                 "history": {"medications": [{"id": "m1", "generic": "dabigatran", "indication": "AF", "last_dose_at": t(0)}]},
                 "medical": {"findings": {"ckd": F(severity="severe"), "atrial_fibrillation": F()}},
                 "investigations": {"labs": {"creatinine": lab(220, "umol/L"), "k": lab(5.4, "mmol/L")}}},
        "expect": {"plan_status": "specialist_review", "crcl_below": 30},
    },
    {
        "key": "obese_osa_airway", "name": "SYN Obese OSA Airway", "sex": "M", "dob": "1978-03-03",
        "data": {"header": {"age_years": 48, "weight_kg": 140, "height_cm": 175},
                 "surgery": {"procedure": "Laparoscopic cholecystectomy", "procedure_code": "GS_LAPCHOLE", "urgency": "elective", "scheduled_at": t(9)},
                 "medical": {"findings": {"osa": F(), "obesity": F(), "hypertension": F()}},
                 "prior": {"difficult_intubation": F()},
                 "examination": {"mallampati": 4, "neck_circumference_cm": 47, "mouth_opening_cm": 2.5},
                 "answers": {"osa_snoring": "yes", "osa_tired": "yes", "osa_observed": "yes"}},
        "expect": {"alerts_include": ["difficult-airway"], "stop_bang_category": "high risk of OSA", "asa": "III", "questions_include": ["airway_prior_technique"]},
    },
    {
        "key": "missing_data", "name": "SYN Missing Data", "sex": None, "dob": None,
        "data": {"surgery": {"procedure": "Unknown"}},
        "expect": {"asa_insufficient": True, "rcri_partial": True, "questions_include": ["surgery_urgency"], "overall": "further_information_required"},
    },
    {
        "key": "creatinine_units", "name": "SYN Creatinine Units", "sex": "M", "dob": "1960-01-01",
        "data": {"header": {"age_years": 66, "weight_kg": 70, "height_cm": 170},
                 "surgery": {"procedure": "Colectomy", "procedure_code": "GS_COLECTOMY", "urgency": "elective", "scheduled_at": t(5)},
                 "investigations": {"labs": {"creatinine": lab(2.3, "mg/dL")}}},
        "expect": {"rcri_creatinine_points": 1, "crcl_approx": 31.3},
    },
    {
        "key": "neuraxial_conflict", "name": "SYN Neuraxial Conflict", "sex": "M", "dob": "1957-11-11",
        "data": {"header": {"age_years": 69, "weight_kg": 75, "height_cm": 170},
                 "surgery": {"procedure": "TURP", "procedure_code": "URO_TURP", "urgency": "elective", "scheduled_at": t(1), "anticipated_anesthesia": ["spinal"]},
                 "history": {"medications": [{"id": "m1", "generic": "enoxaparin", "indication": "VTE treatment", "last_dose_at": t(0, 6)}]},
                 "investigations": {"labs": {"creatinine": lab(85, "umol/L")}},
                 "answers": {"lmwh_dose_m1": "therapeutic"},
                 "final": {"anesthesia_plan": ["spinal"]}},
        "expect": {"alerts_include": ["neuraxial-timing-m1"], "questions_include": ["lmwh_dose_m1"]},
    },
]
