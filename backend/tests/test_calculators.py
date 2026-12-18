import pytest

from app.clinical import calculators as C
from app.clinical.context import build_context
from app.clinical.units import normalise
from app.schemas_pac import PACData


def ctx(data, sex="M"):
    return build_context(PACData.model_validate(data), sex)


def comp(r, key):
    return next(c for c in r.components if c.key == key)


# ---------- units ----------
def test_creatinine_mgdl_to_umol():
    v, p = normalise("creatinine", 2.0, "mg/dL")
    assert p is None and v == pytest.approx(176.84, abs=0.01)


def test_missing_unit_rejected():
    v, p = normalise("creatinine", 93, None)
    assert v is None and "unit missing" in p


def test_implausible_value_rejected():
    # 93 mg/dL creatinine (user meant µmol/L) -> 8223 µmol/L, implausible
    v, p = normalise("creatinine", 93, "mg/dL")
    assert v is None and "plausible" in p


def test_unverified_lab_excluded():
    c = ctx({"investigations": {"labs": {"creatinine": {"value": 90, "unit": "umol/L", "verified": False}}}})
    assert c.lab("creatinine") is None and c.lab_problems


# ---------- RCRI ----------
def test_rcri_unknowns_give_range_not_zero():
    r = C.rcri(ctx({}))
    assert r.status == "partial" and r.total is None
    assert (r.range_min, r.range_max) == (0, 6)
    assert "indeterminate" in r.category
    assert len(r.missing) == 6


def test_rcri_all_absent_is_zero():
    d = {"surgery": {"procedure_code": "GS_HERNIA"}, "medical": {"findings": {k: {"status": "absent"} for k in
         ["ischemic_heart_disease", "heart_failure", "stroke_tia", "diabetes_on_insulin"]}},
         "investigations": {"labs": {"creatinine": {"value": 80, "unit": "umol/L"}}}}
    r = C.rcri(ctx(d))
    assert r.status == "complete" and r.total == 0 and r.category == "RCRI 0"


@pytest.mark.parametrize("cr,unit,pts", [(2.0, "mg/dL", 0), (2.01, "mg/dL", 1), (177, "umol/L", 1), (176, "umol/L", 0)])
def test_rcri_creatinine_boundary(cr, unit, pts):
    r = C.rcri(ctx({"investigations": {"labs": {"creatinine": {"value": cr, "unit": unit}}}}))
    assert comp(r, "creatinine").points == pts


def test_rcri_revascularisation_alone_does_not_score_ihd():
    r = C.rcri(ctx({"medical": {"findings": {"cabg": {"status": "present"}}}}))
    assert comp(r, "ihd").points is None  # prompts confirmation instead


def test_inactive_finding_excluded():
    r = C.rcri(ctx({"medical": {"findings": {"heart_failure": {"status": "present", "active": False}}}}))
    assert comp(r, "chf").points is None


# ---------- Cockcroft-Gault ----------
def test_cg_male():
    r = C.cockcroft_gault(ctx({"header": {"age_years": 60, "weight_kg": 72}, "investigations": {"labs": {"creatinine": {"value": 1.0, "unit": "mg/dL"}}}}))
    assert r.total == pytest.approx(80.0, abs=0.1)


def test_cg_female_factor():
    r = C.cockcroft_gault(ctx({"header": {"age_years": 60, "weight_kg": 72}, "investigations": {"labs": {"creatinine": {"value": 1.0, "unit": "mg/dL"}}}}, sex="F"))
    assert r.total == pytest.approx(68.0, abs=0.1)


def test_cg_missing_sex():
    r = C.cockcroft_gault(ctx({"header": {"age_years": 60, "weight_kg": 72}, "investigations": {"labs": {"creatinine": {"value": 1.0, "unit": "mg/dL"}}}}, sex=None))
    assert r.status == "insufficient_data" and "Sex" in r.missing


# ---------- STOP-Bang ----------
def test_stop_bang_bands():
    d = {"header": {"age_years": 55, "weight_kg": 120, "height_cm": 175}, "medical": {"findings": {"hypertension": {"status": "present"}}},
         "examination": {"neck_circumference_cm": 44}, "answers": {"osa_snoring": "yes", "osa_tired": "no", "osa_observed": "no"}}
    r = C.stop_bang(ctx(d))
    assert r.status == "complete" and r.total == 6 and r.category == "high risk of OSA"


def test_stop_bang_threshold_strict():
    d = {"header": {"age_years": 50, "weight_kg": 35 * 1.7 ** 2, "height_cm": 170}, "medical": {"findings": {"hypertension": {"status": "absent"}}},
         "examination": {"neck_circumference_cm": 40}, "answers": {"osa_snoring": "no", "osa_tired": "no", "osa_observed": "no"}}
    r = C.stop_bang(ctx(d, sex="F"))
    assert r.total == 0  # age 50, BMI 35.0, neck 40 are NOT > thresholds


# ---------- Apfel ----------
def test_apfel_complete_probability():
    d = {"medical": {"findings": {"smoking": {"status": "absent"}}}, "prior": {"ponv_history": {"status": "present"}}, "answers": {"postop_opioids_expected": "yes"}}
    r = C.apfel(ctx(d, sex="F"))
    assert r.total == 4 and r.probability.startswith("~80%")


def test_apfel_partial_has_no_probability():
    r = C.apfel(ctx({}, sex="F"))
    assert r.status == "partial" and r.probability is None


def test_apfel_not_applicable_without_ga():
    r = C.apfel(ctx({"final": {"anesthesia_plan": ["spinal"]}}))
    assert r.status == "not_applicable"


# ---------- ARISCAT ----------
@pytest.mark.parametrize("age,pts", [(50, 0), (51, 3), (80, 3), (81, 16)])
def test_ariscat_age(age, pts):
    assert comp(C.ariscat(ctx({"header": {"age_years": age}})), "age").points == pts


@pytest.mark.parametrize("spo2,pts", [(96, 0), (95, 8), (91, 8), (90, 24)])
def test_ariscat_spo2(spo2, pts):
    assert comp(C.ariscat(ctx({"examination": {"spo2": spo2, "on_oxygen": "no"}})), "spo2").points == pts


def test_ariscat_spo2_on_oxygen_unknown():
    assert comp(C.ariscat(ctx({"examination": {"spo2": 97, "on_oxygen": "yes"}})), "spo2").points is None


@pytest.mark.parametrize("d,pts", [(120, 0), (121, 16), (180, 16), (181, 23)])
def test_ariscat_duration(d, pts):
    assert comp(C.ariscat(ctx({"surgery": {"expected_duration_min": d}})), "duration").points == pts


def test_ariscat_full_high():
    d = {"header": {"age_years": 82}, "examination": {"spo2": 89, "on_oxygen": "no"}, "medical": {"findings": {"chest_infection": {"status": "present"}}},
         "investigations": {"labs": {"hb": {"value": 9.5, "unit": "g/dL"}}}, "surgery": {"procedure_code": "THOR_LOBECTOMY", "expected_duration_min": 200, "urgency": "emergency"}}
    r = C.ariscat(ctx(d))
    assert r.total == 16 + 24 + 17 + 11 + 24 + 23 + 8 and r.category == "high risk"


# ---------- DASI ----------
def test_dasi_max():
    r = C.dasi(ctx({"examination": {"dasi_answers": {k: "yes" for k, _, _ in C.DASI_ITEMS}}}))
    assert r.total == pytest.approx(58.2) and r.category == "> 34"


def test_dasi_none_answered():
    assert C.dasi(ctx({})).status == "insufficient_data"


# ---------- BMI ----------
def test_bmi():
    r = C.bmi(ctx({"header": {"weight_kg": 100, "height_cm": 200}}))
    assert r.total == 25.0 and r.category == "overweight"


def test_placeholders_are_not_applicable():
    for fn in C.CALCULATORS[-3:]:
        r = fn(ctx({}))
        assert r.status == "not_applicable" and r.total is None


def test_medication_enrich_brand():
    from app.clinical.medications import enrich
    pac = PACData.model_validate({"history": {"medications": [{"id": "a", "brand": "Plavix"}, {"id": "b", "generic": "Atrovastatin"}]}})
    enrich(pac)
    a, b = pac.history.medications
    assert (a.generic, a.drug_class, a.verified) == ("clopidogrel", "antiplatelet_p2y12", True)
    # misspelt handwritten name: class filled but left unverified for clinician confirmation
    assert b.generic == "atorvastatin" and b.verified is False
