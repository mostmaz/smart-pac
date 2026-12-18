"""Unit normalisation. All internal calculations use the canonical units below."""
from __future__ import annotations

CREATININE_UMOL_PER_MGDL = 88.42  # 1 mg/dL creatinine = 88.42 µmol/L
UREA_MMOL_PER_MGDL_BUN = 0.357  # BUN mg/dL -> urea mmol/L
GLUCOSE_MMOL_PER_MGDL = 1 / 18.016


class UnitError(ValueError):
    pass


# canonical unit, accepted units -> factor to canonical, plausible canonical range
LAB_SPECS: dict[str, dict] = {
    "creatinine": {"canonical": "umol/L", "units": {"umol/L": 1.0, "µmol/L": 1.0, "mg/dL": CREATININE_UMOL_PER_MGDL}, "plausible": (10, 2500), "label": "Serum creatinine"},
    "urea": {"canonical": "mmol/L", "units": {"mmol/L": 1.0, "mg/dL BUN": UREA_MMOL_PER_MGDL_BUN, "mg/dL urea": 1 / 6.006}, "plausible": (0.5, 100), "label": "Urea"},
    "hb": {"canonical": "g/dL", "units": {"g/dL": 1.0, "g/L": 0.1, "mmol/L": 1.611}, "plausible": (2, 25), "label": "Haemoglobin"},
    "wbc": {"canonical": "10^9/L", "units": {"10^9/L": 1.0, "/µL": 0.001, "/uL": 0.001}, "plausible": (0.1, 200), "label": "WBC"},
    "plt": {"canonical": "10^9/L", "units": {"10^9/L": 1.0}, "plausible": (1, 2000), "label": "Platelets"},
    "glucose": {"canonical": "mmol/L", "units": {"mmol/L": 1.0, "mg/dL": GLUCOSE_MMOL_PER_MGDL}, "plausible": (0.5, 80), "label": "Blood glucose"},
    "hba1c": {"canonical": "%", "units": {"%": 1.0}, "plausible": (3, 20), "label": "HbA1c"},
    "na": {"canonical": "mmol/L", "units": {"mmol/L": 1.0, "mEq/L": 1.0}, "plausible": (90, 200), "label": "Sodium"},
    "k": {"canonical": "mmol/L", "units": {"mmol/L": 1.0, "mEq/L": 1.0}, "plausible": (1, 10), "label": "Potassium"},
    "ca": {"canonical": "mmol/L", "units": {"mmol/L": 1.0, "mg/dL": 0.2495}, "plausible": (0.5, 5), "label": "Calcium"},
    "inr": {"canonical": "ratio", "units": {"ratio": 1.0, "": 1.0}, "plausible": (0.5, 15), "label": "INR"},
    "pt": {"canonical": "s", "units": {"s": 1.0}, "plausible": (5, 200), "label": "PT"},
    "aptt": {"canonical": "s", "units": {"s": 1.0}, "plausible": (10, 250), "label": "aPTT"},
    "alt": {"canonical": "U/L", "units": {"U/L": 1.0}, "plausible": (1, 20000), "label": "ALT"},
    "ast": {"canonical": "U/L", "units": {"U/L": 1.0}, "plausible": (1, 20000), "label": "AST"},
    "tsh": {"canonical": "mIU/L", "units": {"mIU/L": 1.0}, "plausible": (0.001, 500), "label": "TSH"},
}


def normalise(test: str, value: float | None, unit: str | None) -> tuple[float | None, str | None]:
    """Return (canonical value, problem). problem is None when value is usable."""
    if value is None:
        return None, None
    spec = LAB_SPECS.get(test)
    if spec is None:
        return None, f"unsupported test '{test}'"
    if unit is None or unit == "" and "" not in spec["units"]:
        return None, f"{spec['label']}: unit missing - value not used until unit is recorded"
    factor = spec["units"].get(unit)
    if factor is None:
        return None, f"{spec['label']}: unit '{unit}' not recognised"
    v = value * factor
    lo, hi = spec["plausible"]
    if not (lo <= v <= hi):
        return None, f"{spec['label']}: {value} {unit} is outside the plausible range - check value and unit"
    return v, None


def creatinine_mgdl(umol: float) -> float:
    return umol / CREATININE_UMOL_PER_MGDL
