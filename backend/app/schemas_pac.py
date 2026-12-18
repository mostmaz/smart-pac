"""Structured PAC content.

Field groups follow the hospital's paper Preoperative Anesthesia Chart (PAC):
header, History, Medical, Prior, Examination, Investigation, Final score, Note.
Expanded clinical fields are added inside the same groups.

Tri-state rule: every finding is `present` / `absent` / `unknown` and defaults to
`unknown`. Blank or unknown is NEVER treated as negative by any calculator or rule.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Tri = Literal["present", "absent", "unknown"]
YesNoUnknown = Literal["yes", "no", "unknown"]
Urgency = Literal["elective", "time_sensitive", "urgent", "emergency"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Finding(_M):
    status: Tri = "unknown"
    severity: Literal["mild", "moderate", "severe"] | None = None
    control: Literal["controlled", "partially_controlled", "uncontrolled"] | None = None
    details: str = ""
    # Inactive answers are kept for audit but excluded from calculations until reconfirmed.
    active: bool = True


class Surgery(_M):
    surgeon: str = ""
    specialty: str = ""
    procedure: str = ""
    procedure_code: str | None = None  # key into the procedure catalogue
    indication: str = ""
    scheduled_at: str | None = None  # ISO datetime with offset
    timezone: str = "Asia/Baghdad"
    urgency: Urgency | None = None
    expected_duration_min: int | None = Field(default=None, ge=0, le=2880)
    expected_blood_loss_ml: int | None = Field(default=None, ge=0, le=50000)
    position: str = ""
    anticipated_anesthesia: list[Literal["GA", "spinal", "epidural", "USNB", "IV_sedation"]] = []


class Header(_M):
    age_years: int | None = Field(default=None, ge=0, le=120)
    weight_kg: float | None = Field(default=None, gt=0, le=400)
    height_cm: float | None = Field(default=None, gt=30, le=250)


class PreviousOperation(_M):
    procedure: str = ""
    year: int | None = Field(default=None, ge=1900, le=2100)
    anesthesia: str = ""
    complications: str = ""


class Medication(_M):
    id: str
    generic: str = ""
    brand: str = ""
    drug_class: str = ""
    dose: str = ""
    route: str = ""
    frequency: str = ""
    indication: str = ""
    duration: str = ""
    last_dose_at: str | None = None  # ISO datetime
    verified: bool = False


class History(_M):
    previous_operations: list[PreviousOperation] = []
    medications: list[Medication] = []
    drug_allergy: Finding = Finding()
    allergy_list: str = ""


MEDICAL_KEYS = [
    # Paper-form rows first
    "hypertension", "arrhythmia", "cardiac", "cardiac_cath", "musculoskeletal",
    "diabetes", "cns", "thyroid", "blood_diseases", "gut",
    "respiratory", "asthma", "smoking", "alcohol", "pregnancy",
    # Expanded structured conditions
    "ischemic_heart_disease", "unstable_angina", "myocardial_infarction", "pci_stent", "cabg",
    "heart_failure", "atrial_fibrillation", "valvular_disease", "aortic_stenosis", "cardiomyopathy",
    "pulmonary_hypertension", "pacemaker_icd", "peripheral_arterial_disease",
    "copd", "osa", "chest_infection", "interstitial_lung_disease", "home_oxygen", "pulmonary_embolism",
    "chronic_respiratory_failure",
    "diabetes_on_insulin", "adrenal_insufficiency", "chronic_steroids", "obesity",
    "stroke_tia", "epilepsy", "neuromuscular_disease", "dementia",
    "ckd", "aki", "dialysis", "cirrhosis", "portal_hypertension",
    "anemia", "thrombocytopenia", "coagulation_disorder", "dvt_history", "thrombophilia", "bleeding_history",
    "active_cancer", "immunosuppression", "active_infection", "sepsis", "frailty", "malnutrition",
]


class Medical(_M):
    findings: dict[str, Finding] = Field(default_factory=dict)
    others: str = ""


class Prior(_M):
    previous_ga: Finding = Finding()
    previous_regional_block: Finding = Finding()
    icu_admission: Finding = Finding()
    delayed_recovery: Finding = Finding()
    difficult_intubation: Finding = Finding()
    difficult_mask_ventilation: Finding = Finding()
    ponv_history: Finding = Finding()
    transfusion_history: Finding = Finding()
    family_anesthesia_complication: Finding = Finding()
    malignant_hyperthermia: Finding = Finding()
    prolonged_nm_block: Finding = Finding()


class Examination(_M):
    pr_bpm: int | None = Field(default=None, ge=10, le=300)
    bp_systolic: int | None = Field(default=None, ge=30, le=300)
    bp_diastolic: int | None = Field(default=None, ge=10, le=200)
    rr: int | None = Field(default=None, ge=2, le=80)
    spo2: int | None = Field(default=None, ge=40, le=100)
    on_oxygen: YesNoUnknown = "unknown"
    temp_c: float | None = Field(default=None, ge=25, le=45)
    gcs: int | None = Field(default=None, ge=3, le=15)
    cardiac_exam: str = ""
    chest_exam: str = ""
    basal_crackles: Tri = "unknown"
    peripheral_edema: Tri = "unknown"
    others: str = ""
    # Airway (paper form: Denture, Neck movement, Mouth opening, Mallampati)
    denture: Tri = "unknown"
    loose_teeth: Tri = "unknown"
    neck_movement: Literal["normal", "reduced", "fixed"] | None = None
    mouth_opening_cm: float | None = Field(default=None, ge=0, le=8)
    mallampati: Literal[1, 2, 3, 4] | None = None
    thyromental_cm: float | None = Field(default=None, ge=0, le=15)
    neck_circumference_cm: float | None = Field(default=None, ge=20, le=80)
    upper_lip_bite: Literal[1, 2, 3] | None = None
    beard: Tri = "unknown"
    # Functional capacity
    climbs_two_flights: YesNoUnknown = "unknown"
    exertional_symptoms: Tri = "unknown"
    clinical_frailty_scale: int | None = Field(default=None, ge=1, le=9)
    dasi_answers: dict[str, YesNoUnknown] = Field(default_factory=dict)


class LabValue(_M):
    value: float | None = None
    unit: str | None = None
    taken_at: str | None = None
    verified: bool = True


class Investigations(_M):
    labs: dict[str, LabValue] = Field(default_factory=dict)  # hb, wbc, plt, glucose, hba1c, urea, creatinine, ...
    virology: str = ""
    cxr: str = ""
    pft: str = ""
    ecg: str = ""
    echo: str = ""
    ef_percent: float | None = Field(default=None, ge=5, le=90)
    planned: list[dict] = []  # suggested / ordered investigations with status


class FinalScore(_M):
    anesthesia_plan: list[Literal["GA", "spinal", "epidural", "USNB", "IV_sedation"]] = []
    iv_sedation_with: str = ""
    risk_factors: list[str] = ["", "", "", "", ""]
    note: str = ""
    planned_disposition: Literal[
        "routine_pacu", "extended_pacu", "ward", "monitored_ward", "hdu", "icu"
    ] | None = None
    disposition_reason: str = ""


class PACData(_M):
    schema_version: Literal[1] = 1
    header: Header = Header()
    surgery: Surgery = Surgery()
    history: History = History()
    medical: Medical = Medical()
    prior: Prior = Prior()
    examination: Examination = Examination()
    investigations: Investigations = Investigations()
    final: FinalScore = FinalScore()
    answers: dict[str, str | float | int | bool | None] = Field(default_factory=dict)  # adaptive question answers

    def finding(self, key: str) -> Tri:
        f = self.medical.findings.get(key)
        if f is None or not f.active:
            return "unknown"
        return f.status
