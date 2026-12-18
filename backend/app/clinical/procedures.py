"""Procedure catalogue (starter set).

Each entry classifies the PROCEDURE, not the patient:
- esc_risk: ESC 2022 noncardiac surgery guideline, surgical risk estimate table
  (low <1%, intermediate 1-5%, high >5% 30-day CV death/MI/stroke).
- rcri_high_risk: Lee 1999 definition (intraperitoneal, intrathoracic or suprainguinal vascular).
- ariscat_incision: peripheral | upper_abdominal | intrathoracic (Canet 2010).
- bleeding_risk: low | high (procedural bleeding risk, ESAIC/ESRA 2022 framing). Local review needed.

ALL ENTRIES ARE UNREVIEWED. Categories must be checked against the current
published tables by a clinician before activation in production.
"""
from __future__ import annotations

PROCEDURES: list[dict] = [
    {"code": "URO_URS", "name": "Ureteroscopy (URS) / laser lithotripsy", "specialty": "Urology", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "URO_TURP", "name": "Transurethral resection of prostate (TURP)", "specialty": "Urology", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "URO_PCNL", "name": "Percutaneous nephrolithotomy (PCNL)", "specialty": "Urology", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "URO_NEPH", "name": "Nephrectomy (open/laparoscopic)", "specialty": "Urology", "esc_risk": "intermediate", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "URO_CYST", "name": "Radical cystectomy", "specialty": "Urology", "esc_risk": "high", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "high"},
    {"code": "GS_LAPCHOLE", "name": "Laparoscopic cholecystectomy", "specialty": "General surgery", "esc_risk": "intermediate", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "GS_HERNIA", "name": "Inguinal hernia repair", "specialty": "General surgery", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "GS_APPY", "name": "Appendicectomy", "specialty": "General surgery", "esc_risk": "intermediate", "rcri_high_risk": True, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "GS_EXLAP", "name": "Emergency laparotomy", "specialty": "General surgery", "esc_risk": "high", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "high"},
    {"code": "GS_COLECTOMY", "name": "Colectomy", "specialty": "General surgery", "esc_risk": "intermediate", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "high"},
    {"code": "GS_WHIPPLE", "name": "Pancreaticoduodenectomy", "specialty": "General surgery", "esc_risk": "high", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "high"},
    {"code": "GS_THYROID", "name": "Thyroidectomy", "specialty": "General surgery", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "GS_BREAST", "name": "Breast surgery", "specialty": "General surgery", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "ORTHO_TKA", "name": "Total knee arthroplasty", "specialty": "Orthopaedics", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "ORTHO_THA", "name": "Total hip arthroplasty", "specialty": "Orthopaedics", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "ORTHO_HIPFX", "name": "Hip fracture fixation", "specialty": "Orthopaedics", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "ORTHO_ARTHRO", "name": "Knee arthroscopy", "specialty": "Orthopaedics", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "VASC_AAA_OPEN", "name": "Open abdominal aortic aneurysm repair", "specialty": "Vascular", "esc_risk": "high", "rcri_high_risk": True, "ariscat_incision": "upper_abdominal", "bleeding_risk": "high", "fluid_shift": "high"},
    {"code": "VASC_FEMPOP", "name": "Peripheral arterial bypass (lower limb)", "specialty": "Vascular", "esc_risk": "high", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "VASC_CEA_ASYMP", "name": "Carotid endarterectomy (asymptomatic)", "specialty": "Vascular", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "THOR_LOBECTOMY", "name": "Lobectomy", "specialty": "Thoracic", "esc_risk": "high", "rcri_high_risk": True, "ariscat_incision": "intrathoracic", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "GYN_HYST_LAP", "name": "Laparoscopic hysterectomy", "specialty": "Gynaecology", "esc_risk": "intermediate", "rcri_high_risk": True, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "ENT_TONSIL", "name": "Tonsillectomy (adult)", "specialty": "ENT", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "low"},
    {"code": "EYE_CATARACT", "name": "Cataract surgery", "specialty": "Ophthalmology", "esc_risk": "low", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "low", "fluid_shift": "low"},
    {"code": "NEURO_CRANI", "name": "Craniotomy", "specialty": "Neurosurgery", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
    {"code": "NEURO_SPINE", "name": "Major spine surgery", "specialty": "Neurosurgery", "esc_risk": "intermediate", "rcri_high_risk": False, "ariscat_incision": "peripheral", "bleeding_risk": "high", "fluid_shift": "moderate"},
]

PROCEDURE_INDEX = {p["code"]: p for p in PROCEDURES}

CATALOGUE_META = {
    "version": "0.1.0-unreviewed",
    "reviewed": False,
    "sources": [
        {"org": "ESC (endorsed by ESAIC)", "title": "2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery", "year": 2022, "section": "Surgical risk estimate table", "url": "https://academic.oup.com/eurheartj/article/43/39/3826/6675076", "verified": False},
        {"org": "Lee et al. (non-European)", "title": "Derivation and prospective validation of a simple index for prediction of cardiac risk of major noncardiac surgery", "year": 1999, "journal": "Circulation 100:1043-9", "verified": False},
    ],
}


def search(q: str) -> list[dict]:
    q = q.lower().strip()
    if not q:
        return PROCEDURES
    return [p for p in PROCEDURES if q in p["name"].lower() or q in p["specialty"].lower() or q in p["code"].lower()]
