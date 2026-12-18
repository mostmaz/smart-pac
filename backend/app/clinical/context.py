"""Normalised, read-only view of an assessment used by calculators and rules."""
from __future__ import annotations

from dataclasses import dataclass, field

from app.clinical.procedures import PROCEDURE_INDEX
from app.clinical.units import normalise
from app.schemas_pac import PACData, Tri


@dataclass
class Context:
    pac: PACData
    sex: str | None  # "F" | "M" | None
    labs: dict[str, float] = field(default_factory=dict)  # canonical units
    lab_problems: list[str] = field(default_factory=list)
    procedure: dict | None = None

    # ---- convenience accessors -------------------------------------------------
    def f(self, key: str) -> Tri:
        return self.pac.finding(key)

    def any_present(self, *keys: str) -> Tri:
        """present if any present; absent only if all absent; otherwise unknown."""
        vals = [self.f(k) for k in keys]
        if "present" in vals:
            return "present"
        if all(v == "absent" for v in vals):
            return "absent"
        return "unknown"

    @property
    def age(self) -> int | None:
        return self.pac.header.age_years

    @property
    def weight(self) -> float | None:
        return self.pac.header.weight_kg

    @property
    def bmi(self) -> float | None:
        h, w = self.pac.header.height_cm, self.pac.header.weight_kg
        if h and w:
            return round(w / (h / 100) ** 2, 1)
        return None

    @property
    def urgency(self) -> str | None:
        return self.pac.surgery.urgency

    @property
    def neuraxial_planned(self) -> bool:
        plan = set(self.pac.final.anesthesia_plan) | set(self.pac.surgery.anticipated_anesthesia)
        return bool(plan & {"spinal", "epidural"})

    def lab(self, key: str) -> float | None:
        return self.labs.get(key)


def build_context(pac: PACData, sex: str | None) -> Context:
    labs: dict[str, float] = {}
    problems: list[str] = []
    for key, lv in pac.investigations.labs.items():
        if not lv.verified:
            if lv.value is not None:
                problems.append(f"{key}: value not verified - excluded from calculations")
            continue
        v, problem = normalise(key, lv.value, lv.unit)
        if problem:
            problems.append(problem)
        elif v is not None:
            labs[key] = v
    proc = PROCEDURE_INDEX.get(pac.surgery.procedure_code or "")
    return Context(pac=pac, sex=sex, labs=labs, lab_problems=problems, procedure=proc)
