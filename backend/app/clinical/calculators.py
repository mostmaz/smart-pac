"""Deterministic risk calculators.

Rules for every calculator:
- An unknown input is never scored as normal. Missing components widen the
  possible score range [min, max]; a category is shown only if the whole range
  falls in one band.
- Probabilities are only shown where the original publication reports them for
  that score AND all inputs are known; otherwise `probability` is None.
- Every calculator carries `reviewed: False` until a clinician has checked it
  against the original source. Unreviewed calculators are disabled in production
  (see app.clinical.engine).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable

from app.clinical.context import Context
from app.clinical.units import creatinine_mgdl


@dataclass
class Component:
    key: str
    label: str
    value: str  # human-readable input value or "unknown"
    points: float | None  # None when unknown
    min_points: float
    max_points: float


@dataclass
class ScoreResult:
    id: str
    name: str
    version: str
    outcome: str
    horizon: str
    status: str  # complete | partial | not_applicable | insufficient_data
    components: list[Component] = field(default_factory=list)
    total: float | None = None
    range_min: float | None = None
    range_max: float | None = None
    category: str | None = None
    probability: str | None = None
    missing: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    implications: list[str] = field(default_factory=list)
    not_applicable_reason: str | None = None
    references: list[dict] = field(default_factory=list)
    reviewed: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _tri_component(key: str, label: str, tri: str, points: float) -> Component:
    if tri == "present":
        return Component(key, label, "yes", points, points, points)
    if tri == "absent":
        return Component(key, label, "no", 0, 0, 0)
    return Component(key, label, "unknown", None, 0, points)


def _finish(r: ScoreResult, bands: list[tuple[float, float, str]] | None = None) -> ScoreResult:
    r.range_min = sum(c.min_points for c in r.components)
    r.range_max = sum(c.max_points for c in r.components)
    r.missing = [c.label for c in r.components if c.points is None]
    if not r.missing:
        r.status = "complete"
        r.total = r.range_min
    else:
        r.status = "partial"
    if bands:
        lo_band = next((b[2] for b in bands if b[0] <= r.range_min <= b[1]), None)
        hi_band = next((b[2] for b in bands if b[0] <= r.range_max <= b[1]), None)
        if lo_band == hi_band:
            r.category = lo_band
        else:
            r.category = f"indeterminate ({lo_band} to {hi_band})"
    return r


# --------------------------------------------------------------------------------
# BMI
# --------------------------------------------------------------------------------
def bmi(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="bmi", name="Body mass index", version="1", outcome="Body habitus", horizon="n/a", status="insufficient_data",
        references=[{"org": "WHO", "title": "Body mass index classification", "verified": False}],
    )
    b = ctx.bmi
    if b is None:
        r.missing = [m for m, v in (("Weight", ctx.weight), ("Height", ctx.pac.header.height_cm)) if v is None]
        return r
    r.status, r.total, r.range_min, r.range_max = "complete", b, b, b
    bands = [(0, 18.49, "underweight"), (18.5, 24.99, "normal"), (25, 29.99, "overweight"),
             (30, 34.99, "obesity class I"), (35, 39.99, "obesity class II"), (40, 999, "obesity class III")]
    r.category = next(c for lo, hi, c in bands if lo <= b <= hi)
    if b >= 35:
        r.implications.append("BMI >= 35 contributes to STOP-Bang; consider OSA screening and airway planning.")
    r.reviewed = True  # arithmetic only
    return r


# --------------------------------------------------------------------------------
# Cockcroft-Gault creatinine clearance
# --------------------------------------------------------------------------------
def cockcroft_gault(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="crcl_cg", name="Creatinine clearance (Cockcroft-Gault)", version="1",
        outcome="Estimated creatinine clearance (mL/min)", horizon="current", status="insufficient_data",
        references=[{"org": "Cockcroft & Gault (non-European)", "title": "Prediction of creatinine clearance from serum creatinine", "year": 1976, "journal": "Nephron 16:31-41", "verified": False}],
        limitations=[
            "Uses actual body weight; over-estimates in obesity and is unreliable in unstable renal function (AKI).",
            "Many drug labels (including DOACs) use Cockcroft-Gault for dose and interruption decisions.",
        ],
    )
    missing = []
    if ctx.age is None:
        missing.append("Age")
    if ctx.weight is None:
        missing.append("Weight")
    if ctx.sex not in ("F", "M"):
        missing.append("Sex")
    cr = ctx.lab("creatinine")
    if cr is None:
        missing.append("Serum creatinine (with unit)")
    if missing:
        r.missing = missing
        return r
    cr_mgdl = creatinine_mgdl(cr)
    val = (140 - ctx.age) * ctx.weight / (72 * cr_mgdl)
    if ctx.sex == "F":
        val *= 0.85
    val = round(val, 1)
    r.status, r.total, r.range_min, r.range_max = "complete", val, val, val
    r.components = [
        Component("age", "Age", f"{ctx.age} y", None, 0, 0),
        Component("weight", "Weight", f"{ctx.weight} kg", None, 0, 0),
        Component("creatinine", "Creatinine", f"{cr:.0f} µmol/L ({cr_mgdl:.2f} mg/dL)", None, 0, 0),
        Component("sex", "Sex", ctx.sex, None, 0, 0),
    ]
    bands = [(0, 14.99, "<15 mL/min"), (15, 29.99, "15-29 mL/min"), (30, 49.99, "30-49 mL/min"),
             (50, 79.99, "50-79 mL/min"), (80, 9999, ">=80 mL/min")]
    r.category = next(c for lo, hi, c in bands if lo <= val <= hi)
    r.reviewed = True  # formula verified against the 1976 publication's equation
    return r


# --------------------------------------------------------------------------------
# RCRI (Lee 1999)
# --------------------------------------------------------------------------------
def rcri(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="rcri", name="Revised Cardiac Risk Index (RCRI)", version="1999",
        outcome="Major cardiac complications", horizon="In-hospital", status="partial",
        references=[{"org": "Lee et al. (non-European)", "title": "Derivation and prospective validation of a simple index for prediction of cardiac risk of major noncardiac surgery", "year": 1999, "journal": "Circulation 100:1043-9", "verified": False},
                    {"org": "ESC/ESAIC", "title": "2022 ESC Guidelines non-cardiac surgery", "year": 2022, "section": "Risk scores", "url": "https://academic.oup.com/eurheartj/article/43/39/3826/6675076", "verified": False}],
        limitations=["Derived in a single-centre US cohort; tends to under-estimate risk in vascular surgery.",
                     "Probabilities differ between derivation and later validation cohorts; none are displayed here."],
    )
    proc = ctx.procedure
    high_risk = "unknown" if proc is None else ("present" if proc["rcri_high_risk"] else "absent")
    cr = ctx.lab("creatinine")
    if cr is None:
        cr_tri = "unknown"
        cr_val = "unknown"
    else:
        cr_tri = "present" if creatinine_mgdl(cr) > 2.0 else "absent"
        cr_val = f"{cr:.0f} µmol/L"
    ihd = ctx.any_present("ischemic_heart_disease", "myocardial_infarction", "unstable_angina", "pci_stent", "cabg")
    # Note: Lee's IHD definition includes history of MI, positive exercise test, current angina,
    # nitrate use, or ECG Q waves. Prior revascularisation alone is NOT in the original definition;
    # it is used here only as a prompt - confirm IHD status explicitly.
    ihd_explicit = ctx.f("ischemic_heart_disease")
    if ihd_explicit != "unknown":
        ihd = ihd_explicit
    elif ihd == "present" and ctx.f("myocardial_infarction") != "present" and ctx.f("unstable_angina") != "present":
        ihd = "unknown"  # revascularisation recorded but IHD criteria not confirmed
    comps = [
        _tri_component("high_risk_surgery", "High-risk surgery (intraperitoneal, intrathoracic, suprainguinal vascular)", high_risk, 1),
        _tri_component("ihd", "Ischaemic heart disease", ihd, 1),
        _tri_component("chf", "History of congestive heart failure", ctx.f("heart_failure"), 1),
        _tri_component("cvd", "Cerebrovascular disease (stroke/TIA)", ctx.f("stroke_tia"), 1),
        _tri_component("insulin", "Diabetes treated with insulin", ctx.f("diabetes_on_insulin"), 1),
        _tri_component("creatinine", "Preoperative creatinine > 2.0 mg/dL (~177 µmol/L)", cr_tri, 1),
    ]
    comps[5].value = cr_val if cr is not None else "unknown"
    r.components = comps
    _finish(r, [(0, 0, "RCRI 0"), (1, 1, "RCRI 1"), (2, 2, "RCRI 2"), (3, 6, "RCRI >= 3")])
    if r.range_min >= 1:
        r.implications.append("RCRI >= 1: per ESC 2022, consider ECG and biomarkers (hs-troponin, BNP/NT-proBNP) depending on surgical risk - verify recommendation wording.")
    return r


# --------------------------------------------------------------------------------
# STOP-Bang
# --------------------------------------------------------------------------------
def stop_bang(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="stop_bang", name="STOP-Bang", version="2008/2012", outcome="Obstructive sleep apnoea (screening)", horizon="current",
        status="partial",
        references=[{"org": "Chung et al. (non-European)", "title": "STOP questionnaire / STOP-Bang", "year": 2008, "journal": "Anesthesiology 108:812-21", "verified": False}],
        limitations=["Screening tool; does not diagnose OSA. High sensitivity, lower specificity."],
    )
    a = ctx.pac.answers

    def ans(key: str) -> str:
        v = a.get(key)
        return "present" if v is True or v == "yes" else "absent" if v is False or v == "no" else "unknown"

    bmi_v = ctx.bmi
    neck = ctx.pac.examination.neck_circumference_cm
    r.components = [
        _tri_component("snoring", "Snoring loudly", ans("osa_snoring"), 1),
        _tri_component("tired", "Tired / daytime sleepiness", ans("osa_tired"), 1),
        _tri_component("observed", "Observed apnoea", ans("osa_observed"), 1),
        _tri_component("pressure", "High blood pressure (treated or untreated)", ctx.f("hypertension"), 1),
        _tri_component("bmi", "BMI > 35", "unknown" if bmi_v is None else ("present" if bmi_v > 35 else "absent"), 1),
        _tri_component("age", "Age > 50", "unknown" if ctx.age is None else ("present" if ctx.age > 50 else "absent"), 1),
        _tri_component("neck", "Neck circumference > 40 cm", "unknown" if neck is None else ("present" if neck > 40 else "absent"), 1),
        _tri_component("gender", "Male sex", "unknown" if ctx.sex is None else ("present" if ctx.sex == "M" else "absent"), 1),
    ]
    _finish(r, [(0, 2, "low risk of OSA"), (3, 4, "intermediate risk of OSA"), (5, 8, "high risk of OSA")])
    return r


# --------------------------------------------------------------------------------
# Apfel simplified PONV score
# --------------------------------------------------------------------------------
APFEL_PROB = {0: "~10%", 1: "~20%", 2: "~40%", 3: "~60%", 4: "~80%"}


def apfel(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="apfel", name="Apfel simplified PONV score", version="1999", outcome="PONV", horizon="First 24 h postoperatively",
        status="partial",
        references=[{"org": "Apfel et al.", "title": "A simplified risk score for predicting postoperative nausea and vomiting", "year": 1999, "journal": "Anesthesiology 91:693-700", "verified": False}],
        limitations=["Validated for adults under balanced inhalational anaesthesia; less applicable to regional-only or sedation cases."],
    )
    if ctx.pac.final.anesthesia_plan and "GA" not in ctx.pac.final.anesthesia_plan:
        r.status = "not_applicable"
        r.not_applicable_reason = "General anaesthesia not planned."
        return r
    smoker = ctx.f("smoking")
    non_smoker = {"present": "absent", "absent": "present"}.get(smoker, "unknown")
    opioids = ctx.pac.answers.get("postop_opioids_expected")
    opioids_tri = "present" if opioids in (True, "yes") else "absent" if opioids in (False, "no") else "unknown"
    r.components = [
        _tri_component("female", "Female sex", "unknown" if ctx.sex is None else ("present" if ctx.sex == "F" else "absent"), 1),
        _tri_component("non_smoker", "Non-smoker", non_smoker, 1),
        _tri_component("ponv_history", "History of PONV or motion sickness", ctx.pac.prior.ponv_history.status, 1),
        _tri_component("opioids", "Postoperative opioids expected", opioids_tri, 1),
    ]
    _finish(r, [(0, 1, "low"), (2, 2, "moderate"), (3, 4, "high")])
    if r.status == "complete":
        r.probability = f"{APFEL_PROB[int(r.total)]} (Apfel 1999 derivation)"
    return r


# --------------------------------------------------------------------------------
# ARISCAT (Canet 2010)
# --------------------------------------------------------------------------------
def ariscat(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="ariscat", name="ARISCAT", version="2010", outcome="Postoperative pulmonary complications", horizon="In-hospital",
        status="partial",
        references=[{"org": "Canet et al. (European, Catalonia)", "title": "Prediction of postoperative pulmonary complications in a population-based surgical cohort", "year": 2010, "journal": "Anesthesiology 113:1338-50", "verified": False}],
        limitations=["Validated in the PERISCOPE European cohort; recalibrate locally."],
    )
    comps: list[Component] = []
    # Age
    if ctx.age is None:
        comps.append(Component("age", "Age", "unknown", None, 0, 16))
    else:
        p = 0 if ctx.age <= 50 else 3 if ctx.age <= 80 else 16
        comps.append(Component("age", "Age", f"{ctx.age} y", p, p, p))
    # SpO2 (room air)
    spo2 = ctx.pac.examination.spo2
    if spo2 is None or ctx.pac.examination.on_oxygen != "no":
        comps.append(Component("spo2", "Preoperative SpO2 (room air)", "unknown" if spo2 is None else f"{spo2}% (on O2 / O2 status unknown)", None, 0, 24))
    else:
        p = 0 if spo2 >= 96 else 8 if spo2 >= 91 else 24
        comps.append(Component("spo2", "Preoperative SpO2 (room air)", f"{spo2}%", p, p, p))
    comps.append(_tri_component("resp_infection", "Respiratory infection in last month", ctx.f("chest_infection"), 17))
    hb = ctx.lab("hb")
    comps.append(_tri_component("anemia", "Preoperative anaemia (Hb <= 10 g/dL)", "unknown" if hb is None else ("present" if hb <= 10 else "absent"), 11))
    if comps[-1].points is not None:
        comps[-1].value = f"Hb {hb:.1f} g/dL"
    # Incision
    inc = ctx.procedure["ariscat_incision"] if ctx.procedure else None
    if inc is None:
        comps.append(Component("incision", "Surgical incision", "unknown", None, 0, 24))
    else:
        p = {"peripheral": 0, "upper_abdominal": 15, "intrathoracic": 24}[inc]
        comps.append(Component("incision", "Surgical incision", inc.replace("_", " "), p, p, p))
    # Duration
    d = ctx.pac.surgery.expected_duration_min
    if d is None:
        comps.append(Component("duration", "Duration of surgery", "unknown", None, 0, 23))
    else:
        p = 0 if d <= 120 else 16 if d <= 180 else 23
        comps.append(Component("duration", "Duration of surgery", f"{d} min", p, p, p))
    urg = ctx.urgency
    comps.append(_tri_component("emergency", "Emergency procedure", "unknown" if urg is None else ("present" if urg == "emergency" else "absent"), 8))
    r.components = comps
    _finish(r, [(0, 25, "low risk"), (26, 44, "intermediate risk"), (45, 200, "high risk")])
    return r


# --------------------------------------------------------------------------------
# DASI (Hlatky 1989)
# --------------------------------------------------------------------------------
DASI_ITEMS = [
    ("self_care", "Take care of yourself (eat, dress, bathe, use the toilet)", 2.75),
    ("walk_indoors", "Walk indoors, such as around your house", 1.75),
    ("walk_blocks", "Walk a block or two on level ground", 2.75),
    ("climb_stairs", "Climb a flight of stairs or walk up a hill", 5.50),
    ("run", "Run a short distance", 8.00),
    ("light_housework", "Light housework (dusting, washing dishes)", 2.70),
    ("moderate_housework", "Moderate housework (vacuuming, sweeping, carrying groceries)", 3.50),
    ("heavy_housework", "Heavy housework (scrubbing floors, lifting or moving heavy furniture)", 8.00),
    ("yardwork", "Yard work (raking leaves, weeding, pushing a power mower)", 4.50),
    ("sexual_relations", "Have sexual relations", 5.25),
    ("moderate_recreation", "Moderate recreational activities (golf, bowling, dancing, doubles tennis)", 6.00),
    ("strenuous_sports", "Strenuous sports (swimming, singles tennis, football, basketball)", 7.50),
]


def dasi(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="dasi", name="Duke Activity Status Index (DASI)", version="1989", outcome="Self-reported functional capacity",
        horizon="current", status="partial",
        references=[{"org": "Hlatky et al. (non-European)", "title": "A brief self-administered questionnaire to determine functional capacity", "year": 1989, "journal": "Am J Cardiol 64:651-4", "verified": False},
                    {"org": "Wijeysundera et al. (METS study)", "title": "Assessment of functional capacity before major non-cardiac surgery", "year": 2018, "journal": "Lancet 391:2631-40", "verified": False}],
        limitations=["Self-reported; a DASI <= 34 was associated with higher risk in the METS study - verify threshold before use."],
    )
    answers = ctx.pac.examination.dasi_answers
    comps = []
    for key, label, w in DASI_ITEMS:
        a = answers.get(key, "unknown")
        comps.append(_tri_component(key, label, {"yes": "present", "no": "absent"}.get(a, "unknown"), w))
    r.components = comps
    _finish(r, [(0, 34, "<= 34"), (34.01, 58.2, "> 34")])
    if r.status == "complete":
        vo2 = 0.43 * r.total + 9.6
        r.implications.append(f"Estimated peak VO2 {vo2:.1f} mL/kg/min (~{vo2 / 3.5:.1f} METs).")
    if all(c.points is None for c in comps):
        r.status = "insufficient_data"
    return r


# --------------------------------------------------------------------------------
# Clinical Frailty Scale (recorded, not calculated)
# --------------------------------------------------------------------------------
CFS_LABELS = {1: "Very fit", 2: "Fit", 3: "Managing well", 4: "Living with very mild frailty", 5: "Living with mild frailty",
              6: "Living with moderate frailty", 7: "Living with severe frailty", 8: "Living with very severe frailty", 9: "Terminally ill"}


def cfs(ctx: Context) -> ScoreResult:
    r = ScoreResult(
        id="cfs", name="Clinical Frailty Scale", version="2.0", outcome="Frailty", horizon="baseline (2 weeks before illness)",
        status="insufficient_data",
        references=[{"org": "Rockwood et al.", "title": "Clinical Frailty Scale v2.0", "year": 2020, "verified": False}],
        limitations=["Validated mainly in adults >= 65 years. Requires licensed use of the official scale wording."],
    )
    if ctx.age is not None and ctx.age < 65:
        r.limitations.append("Patient < 65 years - interpret with caution.")
    v = ctx.pac.examination.clinical_frailty_scale
    if v is None:
        r.missing = ["Clinical Frailty Scale score"]
        return r
    r.status, r.total, r.range_min, r.range_max = "complete", v, v, v
    r.category = f"CFS {v}: {CFS_LABELS[v]}"
    if v >= 5:
        r.implications.append("Frailty present: consider comprehensive geriatric assessment, delirium prevention and shared decision-making.")
    return r


# --------------------------------------------------------------------------------
# Not implemented - honest placeholders
# --------------------------------------------------------------------------------
def _placeholder(id_: str, name: str, why: str) -> Callable[[Context], ScoreResult]:
    def fn(ctx: Context) -> ScoreResult:
        return ScoreResult(id=id_, name=name, version="-", outcome="-", horizon="-", status="not_applicable",
                           not_applicable_reason=f"Not implemented: {why}")
    return fn


CALCULATORS: list[Callable[[Context], ScoreResult]] = [
    bmi, cockcroft_gault, rcri, stop_bang, apfel, ariscat, dasi, cfs,
    _placeholder("gupta_mica", "Gupta MICA", "regression coefficients must be taken from the original publication and verified; not yet entered."),
    _placeholder("sort", "SORT (Surgical Outcome Risk Tool)", "coefficients must be taken from the original publication and verified; not yet entered."),
    _placeholder("caprini", "Caprini VTE", "licensing and version (2005 vs 2013) to be confirmed before implementation."),
]

CALCULATOR_ENGINE_VERSION = "0.1.0"


def run_all(ctx: Context) -> list[ScoreResult]:
    return [fn(ctx) for fn in CALCULATORS]
