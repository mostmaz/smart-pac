"""Medication catalogue and antithrombotic timing module.

INTERVALS BELOW ARE UNVERIFIED DRAFT VALUES transcribed for software structure
and testing. Each carries `verified: False` and the source it must be checked
against. The engine labels every derived time as "draft - verify" and disables
the plan in production until a clinician marks the row verified.
"""
from __future__ import annotations

import difflib
from datetime import datetime, timedelta

from app.clinical.context import Context

# generic -> metadata. aliases include common brand names; local brands can be added with verification.
CATALOGUE: dict[str, dict] = {
    "aspirin": {"class": "antiplatelet_aspirin", "brands": ["Aspirin", "Ascard", "Aspocid"], "group": "antithrombotic"},
    "clopidogrel": {"class": "antiplatelet_p2y12", "brands": ["Plavix"], "group": "antithrombotic"},
    "ticagrelor": {"class": "antiplatelet_p2y12", "brands": ["Brilinta", "Brilique"], "group": "antithrombotic"},
    "prasugrel": {"class": "antiplatelet_p2y12", "brands": ["Effient", "Efient"], "group": "antithrombotic"},
    "apixaban": {"class": "doac_xa", "brands": ["Eliquis"], "group": "antithrombotic"},
    "rivaroxaban": {"class": "doac_xa", "brands": ["Xarelto"], "group": "antithrombotic"},
    "edoxaban": {"class": "doac_xa", "brands": ["Lixiana", "Savaysa"], "group": "antithrombotic"},
    "dabigatran": {"class": "doac_iia", "brands": ["Pradaxa"], "group": "antithrombotic"},
    "warfarin": {"class": "vka", "brands": ["Marevan", "Coumadin"], "group": "antithrombotic"},
    "enoxaparin": {"class": "lmwh", "brands": ["Clexane", "Lovenox"], "group": "antithrombotic"},
    "fondaparinux": {"class": "fondaparinux", "brands": ["Arixtra"], "group": "antithrombotic"},
    "heparin": {"class": "ufh", "brands": ["Heparin"], "group": "antithrombotic"},
    "nebivolol": {"class": "beta_blocker", "brands": ["Nebilet"], "group": "cardiovascular"},
    "bisoprolol": {"class": "beta_blocker", "brands": ["Concor"], "group": "cardiovascular"},
    "metoprolol": {"class": "beta_blocker", "brands": ["Betaloc", "Lopressor"], "group": "cardiovascular"},
    "atenolol": {"class": "beta_blocker", "brands": ["Tenormin"], "group": "cardiovascular"},
    "lisinopril": {"class": "acei", "brands": ["Zestril"], "group": "cardiovascular"},
    "ramipril": {"class": "acei", "brands": ["Tritace"], "group": "cardiovascular"},
    "valsartan": {"class": "arb", "brands": ["Diovan"], "group": "cardiovascular"},
    "losartan": {"class": "arb", "brands": ["Cozaar"], "group": "cardiovascular"},
    "amlodipine": {"class": "ccb", "brands": ["Norvasc"], "group": "cardiovascular"},
    "furosemide": {"class": "loop_diuretic", "brands": ["Lasix"], "group": "cardiovascular"},
    "spironolactone": {"class": "mra", "brands": ["Aldactone"], "group": "cardiovascular"},
    "atorvastatin": {"class": "statin", "brands": ["Lipitor"], "group": "cardiovascular"},
    "rosuvastatin": {"class": "statin", "brands": ["Crestor"], "group": "cardiovascular"},
    "metformin": {"class": "biguanide", "brands": ["Glucophage"], "group": "diabetes"},
    "empagliflozin": {"class": "sglt2i", "brands": ["Jardiance"], "group": "diabetes"},
    "dapagliflozin": {"class": "sglt2i", "brands": ["Forxiga"], "group": "diabetes"},
    "semaglutide": {"class": "glp1", "brands": ["Ozempic", "Wegovy", "Rybelsus"], "group": "diabetes"},
    "tirzepatide": {"class": "gip_glp1", "brands": ["Mounjaro", "Zepbound"], "group": "diabetes"},
    "insulin glargine": {"class": "insulin_basal", "brands": ["Lantus", "Toujeo"], "group": "diabetes"},
    "insulin aspart": {"class": "insulin_rapid", "brands": ["NovoRapid"], "group": "diabetes"},
    "gliclazide": {"class": "sulfonylurea", "brands": ["Diamicron"], "group": "diabetes"},
    "prednisolone": {"class": "corticosteroid", "brands": ["Prednisolone"], "group": "endocrine"},
    "hydrocortisone": {"class": "corticosteroid", "brands": ["Solu-Cortef"], "group": "endocrine"},
    "levothyroxine": {"class": "thyroid", "brands": ["Eltroxin", "Euthyrox"], "group": "endocrine"},
    "levetiracetam": {"class": "antiepileptic", "brands": ["Keppra"], "group": "neuro"},
    "levodopa/carbidopa": {"class": "parkinson", "brands": ["Sinemet"], "group": "neuro"},
    "tacrolimus": {"class": "immunosuppressant", "brands": ["Prograf"], "group": "immuno"},
}

CLASS_LABELS = {
    "antiplatelet_aspirin": "Antiplatelet (aspirin)", "antiplatelet_p2y12": "Antiplatelet (P2Y12 inhibitor)",
    "doac_xa": "DOAC (factor Xa inhibitor)", "doac_iia": "DOAC (direct thrombin inhibitor)", "vka": "Vitamin K antagonist",
    "lmwh": "Low-molecular-weight heparin", "ufh": "Unfractionated heparin", "fondaparinux": "Fondaparinux",
    "beta_blocker": "Beta-blocker", "acei": "ACE inhibitor", "arb": "Angiotensin receptor blocker", "ccb": "Calcium channel blocker",
    "loop_diuretic": "Loop diuretic", "mra": "Mineralocorticoid receptor antagonist", "statin": "Statin",
    "biguanide": "Biguanide", "sglt2i": "SGLT2 inhibitor", "glp1": "GLP-1 receptor agonist", "gip_glp1": "GIP/GLP-1 receptor agonist",
    "insulin_basal": "Insulin (basal)", "insulin_rapid": "Insulin (rapid)", "sulfonylurea": "Sulfonylurea",
    "corticosteroid": "Corticosteroid", "thyroid": "Thyroid hormone", "antiepileptic": "Antiepileptic", "parkinson": "Antiparkinson",
    "immunosuppressant": "Immunosuppressant",
}


def lookup(q: str) -> list[dict]:
    q = q.lower().strip()
    out = []
    for generic, meta in CATALOGUE.items():
        if not q or q in generic or any(q in b.lower() for b in meta["brands"]):
            out.append({"generic": generic, "brands": meta["brands"], "drug_class": meta["class"],
                        "class_label": CLASS_LABELS.get(meta["class"], meta["class"]), "group": meta["group"]})
    return out


def resolve(name: str) -> tuple[str | None, str | None]:
    """Resolve a typed generic or brand name to (generic, class)."""
    n = name.lower().strip()
    if not n:
        return None, None
    for generic, meta in CATALOGUE.items():
        if n == generic or n in (b.lower() for b in meta["brands"]):
            return generic, meta["class"]
    # tolerant match for handwritten / misspelt entries (e.g. "Atrovastatin") - caller marks unverified
    names = {generic: generic for generic in CATALOGUE} | {b.lower(): g for g, meta in CATALOGUE.items() for b in meta["brands"]}
    close = difflib.get_close_matches(n, list(names), n=1, cutoff=0.8)
    if close:
        g = names[close[0]]
        return g, CATALOGUE[g]["class"]
    return None, None


# ---- Draft interval table (hours before surgery / neuraxial procedure) ------------------
_SRC_ESRA = {"org": "ESAIC/ESRA", "title": "Regional anaesthesia in patients on antithrombotic drugs: joint ESAIC/ESRA guidelines", "year": 2022, "journal": "Eur J Anaesthesiol 39:100-132", "verified": False}
_SRC_ESC = {"org": "ESC (endorsed by ESAIC)", "title": "2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery", "year": 2022, "url": "https://academic.oup.com/eurheartj/article/43/39/3826/6675076", "verified": False}

DRAFT_INTERVALS: dict[str, dict] = {
    # neuraxial_h: minimum time from last dose to neuraxial puncture / catheter removal
    "aspirin": {"neuraxial_h": 0, "neuraxial_note": "Low-dose aspirin alone: no interruption for neuraxial - verify.", "surgical": "Usually continue in secondary prevention unless bleeding risk outweighs; decision with surgeon/cardiology.", "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "clopidogrel": {"neuraxial_h": 5 * 24, "surgical_h": 5 * 24, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "ticagrelor": {"neuraxial_h": 5 * 24, "surgical_h": 3 * 24, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "prasugrel": {"neuraxial_h": 7 * 24, "surgical_h": 7 * 24, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "apixaban": {"neuraxial_h": 72, "neuraxial_low_dose_h": 36, "surgical_by_bleeding": {"low": 24, "high": 48}, "crcl_min": 15, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "rivaroxaban": {"neuraxial_h": 72, "neuraxial_low_dose_h": 36, "surgical_by_bleeding": {"low": 24, "high": 48}, "crcl_min": 15, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "edoxaban": {"neuraxial_h": 72, "neuraxial_low_dose_h": 36, "surgical_by_bleeding": {"low": 24, "high": 48}, "crcl_min": 15, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
    "dabigatran": {
        "neuraxial_by_crcl": [(80, 72), (50, 96), (30, 120)],
        "surgical_by_crcl": [(80, {"low": 24, "high": 48}), (50, {"low": 36, "high": 72}), (30, {"low": 48, "high": 96})],
        "crcl_min": 30, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False,
    },
    "enoxaparin": {"neuraxial_prophylactic_h": 12, "neuraxial_therapeutic_h": 24, "sources": [_SRC_ESRA], "verified": False},
    "fondaparinux": {"neuraxial_h": 36, "neuraxial_note": "Prophylactic dose; therapeutic dose: avoid neuraxial - verify.", "sources": [_SRC_ESRA], "verified": False},
    "warfarin": {"neuraxial_note": "Neuraxial requires INR within guideline threshold; stop ~5 days and check INR - verify.", "surgical_h": 5 * 24, "needs_inr": True, "sources": [_SRC_ESRA, _SRC_ESC], "verified": False},
}

ANTITHROMBOTIC_CLASSES = {"antiplatelet_aspirin", "antiplatelet_p2y12", "doac_xa", "doac_iia", "vka", "lmwh", "ufh", "fondaparinux"}


def _parse(dt: str | None) -> datetime | None:
    if not dt:
        return None
    try:
        d = datetime.fromisoformat(dt)
        return d if d.tzinfo else None  # naive datetimes rejected: timezone required
    except ValueError:
        return None


def _crcl(ctx: Context) -> float | None:
    from app.clinical.calculators import cockcroft_gault
    r = cockcroft_gault(ctx)
    return r.total if r.status == "complete" else None


def antithrombotic_plans(ctx: Context) -> list[dict]:
    """One plan per antithrombotic medication. Plans are drafts requiring clinician approval."""
    plans = []
    surgery_at = _parse(ctx.pac.surgery.scheduled_at)
    bleeding = ctx.procedure["bleeding_risk"] if ctx.procedure else None
    crcl = _crcl(ctx)
    for med in ctx.pac.history.medications:
        generic, cls = resolve(med.generic or med.brand)
        if cls not in ANTITHROMBOTIC_CLASSES:
            continue
        spec = DRAFT_INTERVALS.get(generic or "", {})
        plan = {
            "medication_id": med.id, "generic": generic, "drug_class": cls,
            "class_label": CLASS_LABELS.get(cls, cls), "status": "insufficient_data",
            "missing": [], "warnings": [], "timeline": [], "sources": spec.get("sources", []),
            "verified_intervals": spec.get("verified", False), "requires_clinician_approval": True,
        }
        last = _parse(med.last_dose_at)
        if med.indication.strip() == "":
            plan["missing"].append("Indication (e.g. stent/ACS, AF, VTE, secondary prevention)")
        if surgery_at is None:
            plan["missing"].append("Scheduled surgery date/time with timezone")
        if last is None:
            plan["missing"].append("Last dose date/time with timezone")
        if bleeding is None:
            plan["missing"].append("Procedure (for surgical bleeding risk)")
        if cls in ("doac_xa", "doac_iia") and crcl is None:
            plan["missing"].append("Creatinine clearance (age, weight, sex, creatinine with unit)")

        # Class-specific safety statements (structural, not interval values)
        if cls == "antiplatelet_p2y12":
            plan["warnings"].append("Do not substitute LMWH/UFH for coronary antiplatelet protection.")
            if ctx.f("pci_stent") == "present":
                plan["warnings"].append("Recent PCI/stent: premature P2Y12 interruption risks stent thrombosis - timing must be agreed with cardiology.")
        if cls in ("doac_xa", "doac_iia"):
            plan["warnings"].append("Routine heparin bridging is not recommended for DOAC interruption.")
        if cls == "vka":
            plan["warnings"].append("Bridging decision depends on thrombotic risk (e.g. mechanical valve) - specialist assessment.")
            if ctx.lab("inr") is None:
                plan["missing"].append("INR")
        if ctx.urgency == "emergency":
            plan["warnings"].append("Emergency surgery: reversal/haemostatic strategy requires specialist-directed assessment; do not delay necessary care.")

        if crcl is not None and spec.get("crcl_min") and crcl < spec["crcl_min"]:
            plan["warnings"].append(f"CrCl {crcl:.0f} mL/min is below the range covered by the draft interval table - specialist advice required.")
            plan["status"] = "specialist_review"
            plans.append(plan)
            continue

        if plan["missing"]:
            plans.append(plan)
            continue

        # Surgical interruption
        surg_h = spec.get("surgical_h")
        if "surgical_by_bleeding" in spec:
            surg_h = spec["surgical_by_bleeding"][bleeding]
        if "surgical_by_crcl" in spec:
            surg_h = next(v for thr, v in spec["surgical_by_crcl"] if crcl >= thr)[bleeding]
        # Neuraxial
        neu_h = None
        if ctx.neuraxial_planned:
            neu_h = spec.get("neuraxial_h")
            if "neuraxial_by_crcl" in spec:
                neu_h = next(v for thr, v in spec["neuraxial_by_crcl"] if crcl >= thr)
            if cls == "lmwh":
                dose_kind = ctx.pac.answers.get(f"lmwh_dose_{med.id}")
                if dose_kind not in ("prophylactic", "therapeutic"):
                    plan["missing"].append("LMWH dose category (prophylactic or therapeutic)")
                    plans.append(plan)
                    continue
                neu_h = spec[f"neuraxial_{dose_kind}_h"]
            if spec.get("neuraxial_note"):
                plan["warnings"].append(spec["neuraxial_note"])

        tl = [{"label": "Last recorded dose", "at": last.isoformat(), "kind": "fact"}]
        if surg_h is not None:
            t = surgery_at - timedelta(hours=surg_h)
            tl.append({"label": f"IF interrupted for surgery: latest dose (draft >= {surg_h} h)", "at": t.isoformat(), "kind": "draft"})
            if last > t:
                plan["warnings"].append(f"Last dose is within {surg_h} h of surgery: if interruption is decided, the draft interval is not met.")
        if neu_h:
            t = surgery_at - timedelta(hours=neu_h)
            tl.append({"label": f"Latest dose before neuraxial puncture (draft: >= {neu_h} h)", "at": t.isoformat(), "kind": "draft"})
            if last > t:
                plan["warnings"].append(f"UNSAFE NEURAXIAL TIMING: last dose is within the draft {neu_h} h neuraxial interval.")
                plan["neuraxial_conflict"] = True
            tl.append({"label": "Catheter removal and restart: per agreed plan (not computed)", "at": None, "kind": "pending"})
        tl.append({"label": "Surgery", "at": surgery_at.isoformat(), "kind": "fact"})
        tl.append({"label": "Restart: conditional on haemostasis - clinician to specify", "at": None, "kind": "pending"})
        plan["timeline"] = sorted([e for e in tl if e["at"]], key=lambda e: e["at"]) + [e for e in tl if not e["at"]]
        plan["status"] = "draft_requires_verification" if not spec.get("verified") else "proposed"
        plans.append(plan)
    return plans


def other_medication_notes(ctx: Context) -> list[dict]:
    """Class-level perioperative prompts for non-antithrombotic drugs (unreviewed)."""
    notes = []
    for med in ctx.pac.history.medications:
        generic, cls = resolve(med.generic or med.brand)
        if cls is None:
            notes.append({"medication_id": med.id, "generic": med.generic or med.brand, "note": "Not found in catalogue - verify drug name and class.", "kind": "unresolved"})
            continue
        text = {
            "beta_blocker": "Usually continue chronic beta-blocker; do not start de novo immediately before surgery - verify against ESC 2022.",
            "statin": "Usually continue statin perioperatively - verify against ESC 2022.",
            "acei": "Consider withholding on the day of surgery (hypotension risk), weighing indication e.g. heart failure - verify against ESC 2022.",
            "arb": "Consider withholding on the day of surgery (hypotension risk), weighing indication e.g. heart failure - verify against ESC 2022.",
            "mra": "Review volume status and potassium; day-of-surgery plan required.",
            "loop_diuretic": "Review volume status and electrolytes; day-of-surgery plan required.",
            "sglt2i": "Euglycaemic ketoacidosis risk: interruption before surgery per current guidance - verify interval; check ketones if unwell.",
            "glp1": "Delayed gastric emptying / aspiration risk: follow current multisociety guidance - verify; ask about GI symptoms.",
            "gip_glp1": "Delayed gastric emptying / aspiration risk: follow current multisociety guidance - verify; ask about GI symptoms.",
            "biguanide": "Review renal function and contrast exposure; day-of-surgery plan.",
            "insulin_basal": "Dose adjustment and glucose monitoring plan required.",
            "insulin_rapid": "Dose adjustment and glucose monitoring plan required.",
            "sulfonylurea": "Hypoglycaemia risk while fasting; day-of-surgery plan.",
            "corticosteroid": "Assess HPA-axis suppression risk; perioperative steroid cover decision.",
            "antiepileptic": "Continue; avoid missed doses; plan route if NPO.",
            "parkinson": "Continue; avoid missed doses; avoid dopamine antagonist antiemetics.",
            "immunosuppressant": "Continue unless specialist advises; check levels and renal function.",
        }.get(cls)
        if text:
            notes.append({"medication_id": med.id, "generic": generic, "drug_class": cls, "note": text, "kind": "prompt", "verified": False})
    return notes


def enrich(pac) -> None:
    """Fill generic name and class from the catalogue for typed generic/brand names.

    An exact generic/brand match is marked verified; a fuzzy (prefix) match fills the
    class but leaves verified=False so the clinician confirms it.
    """
    for m in pac.history.medications:
        if m.drug_class:
            continue
        typed = (m.generic or m.brand).strip()
        generic, cls = resolve(typed)
        if not cls:
            continue
        exact = typed.lower() == generic or typed.lower() in (b.lower() for b in CATALOGUE[generic]["brands"])
        if not m.brand and typed.lower() != generic:
            m.brand = typed
        m.generic, m.drug_class = generic, cls
        m.verified = m.verified or exact
