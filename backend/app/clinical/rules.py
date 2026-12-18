"""Deterministic clinical rules: alerts, adaptive questions, investigations, problems.

Every rule output carries:
  rule_id, source (org/title/year/section, verified flag), reviewed flag, trigger text.
Rules with `reviewed=False` are shown in development with an "UNREVIEWED" label and
suppressed in production (engine.py).
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field

from app.clinical.context import Context
from app.clinical.medications import resolve

ESC22 = {"org": "ESC (endorsed by ESAIC)", "title": "2022 ESC Guidelines on cardiovascular assessment and management of patients undergoing non-cardiac surgery", "year": 2022, "url": "https://academic.oup.com/eurheartj/article/43/39/3826/6675076", "verified": False}
ESAIC_PREOP = {"org": "ESAIC", "title": "Pre-operative evaluation of adults undergoing elective noncardiac surgery (updated guideline)", "year": 2024, "url": "https://esaic.org/", "verified": False}
ESRA22 = {"org": "ESAIC/ESRA", "title": "Regional anaesthesia in patients on antithrombotic drugs", "year": 2022, "verified": False}
ASA_PS = {"org": "ASA (non-European)", "title": "ASA Physical Status Classification System", "year": 2020, "url": "https://www.asahq.org/standards-and-practice-parameters/asa-physical-status-classification-system", "verified": False}
LOCAL = {"org": "Local policy", "title": "Requires local definition", "verified": False}


@dataclass
class Alert:
    id: str
    severity: str  # critical | warning | info
    title: str
    detail: str
    action: str
    supporting: list[str]
    source: dict
    rule_id: str
    reviewed: bool = False
    requires_acknowledgement: bool = True


@dataclass
class Question:
    id: str
    trigger: str
    text: str
    rationale: str
    answer_type: str  # yes_no_unknown | choice | number | date | datetime | text
    choices: list[str] = field(default_factory=list)
    unit: str | None = None
    priority: int = 3  # 1 immediate safety, 2 surgical timing, 3 medication, 4 score input, 5 supplementary
    required: bool = False
    depends_on: list[str] = field(default_factory=list)
    source: dict = field(default_factory=lambda: LOCAL)
    rule_id: str = ""
    reviewed: bool = False
    origin: str = "rule"  # rule | ai_suggestion


@dataclass
class Investigation:
    id: str
    test: str
    classification: str  # indicated | consider | available | repeat | not_routinely_indicated
    reason: str
    changes_management: str
    timing: str
    priority: str
    source: dict
    rule_id: str
    reviewed: bool = False


@dataclass
class Problem:
    id: str
    title: str
    supporting: list[str]
    significance: str
    action: str
    consult: str | None
    timing: str
    postpone_elective: bool
    source: dict
    rule_id: str
    reviewed: bool = False


@dataclass
class RuleOutput:
    alerts: list[Alert] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    investigations: list[Investigation] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {k: [asdict(x) for x in getattr(self, k)] for k in ("alerts", "questions", "investigations", "problems")}


def _q(out: RuleOutput, **kw):
    # deduplicate by id - shared questions are asked once
    if any(q.id == kw["id"] for q in out.questions):
        return
    out.questions.append(Question(**kw))


def _med_classes(ctx: Context) -> dict[str, list[str]]:
    classes: dict[str, list[str]] = {}
    for m in ctx.pac.history.medications:
        g, c = resolve(m.generic or m.brand)
        if c:
            classes.setdefault(c, []).append(g or "")
    return classes


def evaluate(ctx: Context) -> RuleOutput:
    out = RuleOutput()
    a = ctx.pac.answers
    ex = ctx.pac.examination
    classes = _med_classes(ctx)
    elective = ctx.urgency in ("elective", None)

    # ---------------- Core data completeness -----------------------------------------
    if ctx.urgency is None:
        _q(out, id="surgery_urgency", trigger="Urgency not recorded", text="Surgical urgency (elective / time-sensitive / urgent / emergency)?",
           rationale="Determines which recommendations apply and whether delay for optimisation is possible.", answer_type="choice",
           choices=["elective", "time_sensitive", "urgent", "emergency"], priority=2, required=True, rule_id="CORE-001", source=ESC22)
    for lab_problem in ctx.lab_problems:
        out.alerts.append(Alert(id="lab-" + hashlib.sha1(lab_problem.encode()).hexdigest()[:8], severity="warning", title="Laboratory value not usable",
                                detail=lab_problem, action="Correct the value/unit or verify it.", supporting=[], source=LOCAL,
                                rule_id="CORE-LAB", reviewed=True, requires_acknowledgement=False))

    # ---------------- Cardiac ---------------------------------------------------------
    if ctx.f("unstable_angina") == "present" or a.get("current_chest_pain") == "rest_or_crescendo":
        out.alerts.append(Alert(id="acs-active", severity="critical", title="Possible active acute coronary syndrome",
                                detail="Unstable angina / rest or crescendo chest pain recorded.",
                                action="Urgent cardiology assessment. Elective surgery: consider postponement.",
                                supporting=["Unstable angina: present"], source=ESC22, rule_id="CV-ACS-001"))
        out.problems.append(Problem(id="p-acs", title="Active coronary syndrome", supporting=["Unstable angina recorded"],
                                    significance="High risk of perioperative MI and death", action="Urgent cardiology review",
                                    consult="Cardiology", timing="Before any elective surgery", postpone_elective=elective,
                                    source=ESC22, rule_id="CV-ACS-001"))

    if ctx.f("pci_stent") == "present":
        _q(out, id="pci_date", trigger="PCI/stent present", text="Date of most recent PCI?", rationale="Time since PCI determines DAPT duration and timing of elective surgery.", answer_type="date", priority=2, required=True, rule_id="CV-PCI-001", source=ESC22)
        _q(out, id="pci_indication", trigger="PCI/stent present", text="PCI indication: acute coronary syndrome or chronic coronary syndrome?", rationale="ACS indication generally requires longer DAPT.", answer_type="choice", choices=["ACS", "chronic coronary syndrome", "unknown"], priority=2, required=True, rule_id="CV-PCI-002", source=ESC22)
        _q(out, id="pci_stent_type", trigger="PCI/stent present", text="Stent type, number and complexity (DES / BMS / DCB; left main, bifurcation, long stents)?", rationale="Complex PCI affects thrombotic risk.", answer_type="text", priority=3, rule_id="CV-PCI-003", source=ESC22)
        _q(out, id="stent_thrombosis_history", trigger="PCI/stent present", text="Any previous stent thrombosis?", rationale="Very high thrombotic risk modifier.", answer_type="yes_no_unknown", priority=2, rule_id="CV-PCI-004", source=ESC22)
        _q(out, id="dapt_indication", trigger="PCI/stent present", text="Current DAPT indication and planned end date (per cardiologist)?", rationale="Determines whether P2Y12 interruption is permissible.", answer_type="text", priority=2, required=True, rule_id="CV-PCI-005", source=ESC22)
        _q(out, id="can_postpone", trigger="PCI/stent present", text="Can surgery be safely postponed until the minimum DAPT period is complete?", rationale="Elective surgery should be delayed rather than interrupting DAPT prematurely when feasible.", answer_type="yes_no_unknown", priority=2, rule_id="CV-PCI-006", source=ESC22)

    if ctx.f("cabg") == "present":
        _q(out, id="cabg_year", trigger="Previous CABG", text="Year and indication of CABG?", rationale="Context for current coronary status.", answer_type="text", priority=4, rule_id="CV-CABG-001", source=ESC22)
        _q(out, id="post_cabg_pci", trigger="Previous CABG", text="Any PCI/stent after CABG?", rationale="Subsequent PCI changes the antiplatelet plan.", answer_type="yes_no_unknown", priority=2, required=True, rule_id="CV-CABG-002", source=ESC22)
        _q(out, id="cabg_followup", trigger="Previous CABG", text="Date and findings of last cardiology follow-up?", rationale="Determines need for further assessment.", answer_type="text", priority=4, rule_id="CV-CABG-003", source=ESC22)
        out.investigations.append(Investigation(id="inv-no-routine-stress-cabg", test="Stress testing", classification="not_routinely_indicated",
                                                reason="Previous CABG alone is not an indication for routine stress testing.",
                                                changes_management="Only if symptoms/poor functional capacity AND result would change management.",
                                                timing="-", priority="low", source=ESC22, rule_id="CV-CABG-004"))

    if ctx.any_present("ischemic_heart_disease", "cabg", "pci_stent", "myocardial_infarction") == "present":
        _q(out, id="current_chest_pain", trigger="Coronary disease", text="Current chest pain pattern?", rationale="New, rest or crescendo angina indicates instability.", answer_type="choice", choices=["none", "stable_exertional", "rest_or_crescendo", "unknown"], priority=1, required=True, rule_id="CV-IHD-001", source=ESC22)
        _q(out, id="exertional_dyspnea", trigger="Coronary disease", text="Exertional dyspnoea? (NYHA class if present)", rationale="Symptoms of ischaemia or heart failure.", answer_type="choice", choices=["none", "NYHA II", "NYHA III", "NYHA IV", "unknown"], priority=1, required=True, rule_id="CV-IHD-002", source=ESC22)
        if ctx.pac.investigations.ef_percent is None:
            _q(out, id="latest_ef", trigger="Coronary disease, EF unknown", text="Most recent ejection fraction and date of echo?", rationale="LV function informs risk and monitoring.", answer_type="text", priority=4, rule_id="CV-IHD-003", source=ESC22)
        if not ctx.pac.investigations.ecg:
            out.investigations.append(Investigation(id="inv-ecg", test="12-lead ECG", classification="indicated",
                                                    reason="Known coronary artery disease.", changes_management="Baseline for perioperative ischaemia; detects arrhythmia/conduction disease.",
                                                    timing="Before surgery", priority="routine", source=ESC22, rule_id="CV-IHD-ECG"))

    if ctx.f("heart_failure") == "present":
        for qid, text, at, ch in [
            ("hf_ef", "Ejection fraction and date of last echo?", "text", []),
            ("hf_nyha", "Current NYHA class?", "choice", ["I", "II", "III", "IV", "unknown"]),
            ("hf_orthopnea", "Orthopnoea or PND?", "yes_no_unknown", []),
            ("hf_recent_admission", "Heart-failure admission or deterioration in the last 3 months?", "yes_no_unknown", []),
        ]:
            _q(out, id=qid, trigger="Heart failure", text=text, rationale="Compensation status determines timing and monitoring.", answer_type=at, choices=ch, priority=1 if qid != "hf_ef" else 4, required=True, rule_id="CV-HF-" + qid, source=ESC22)
        if a.get("hf_orthopnea") == "yes" or ex.basal_crackles == "present" or a.get("hf_nyha") == "IV":
            out.alerts.append(Alert(id="hf-decompensated", severity="critical", title="Possible decompensated heart failure",
                                    detail="Orthopnoea / basal crackles / NYHA IV recorded.", action="Cardiology review; postpone elective surgery until optimised.",
                                    supporting=[s for s, c in [("Orthopnoea", a.get("hf_orthopnea") == "yes"), ("Basal crackles", ex.basal_crackles == "present"), ("NYHA IV", a.get("hf_nyha") == "IV")] if c],
                                    source=ESC22, rule_id="CV-HF-ALERT"))
            out.problems.append(Problem(id="p-hf", title="Possible decompensated heart failure", supporting=["See alert"], significance="High perioperative cardiac risk",
                                        action="Diuresis/optimisation per cardiology", consult="Cardiology", timing="Before elective surgery", postpone_elective=elective, source=ESC22, rule_id="CV-HF-ALERT"))
        out.investigations.append(Investigation(id="inv-echo-hf", test="Transthoracic echocardiography", classification="consider",
                                                reason="Heart failure: if no recent echo or symptoms changed.", changes_management="Guides fluid strategy, monitoring and disposition.",
                                                timing="Before elective surgery", priority="routine", source=ESC22, rule_id="CV-HF-ECHO"))
        out.investigations.append(Investigation(id="inv-ntprobnp-hf", test="BNP / NT-proBNP", classification="consider",
                                                reason="Heart failure; baseline for perioperative risk.", changes_management="Risk stratification.", timing="Before surgery", priority="routine", source=ESC22, rule_id="CV-HF-BNP"))

    if ctx.f("aortic_stenosis") == "present" or (ctx.f("valvular_disease") == "present"):
        _q(out, id="valve_symptoms", trigger="Valvular disease", text="Valve lesion, severity on last echo, and symptoms (syncope, angina, dyspnoea)?", rationale="Symptomatic severe AS before elective intermediate/high-risk surgery requires heart-team assessment.", answer_type="text", priority=1, required=True, rule_id="CV-VALVE-001", source=ESC22)
        if a.get("as_severe_symptomatic") == "yes":
            out.alerts.append(Alert(id="as-severe-symptomatic", severity="critical", title="Symptomatic severe aortic stenosis",
                                    detail="Recorded as severe and symptomatic.", action="Heart-team assessment before elective surgery.", supporting=["Severe symptomatic AS"], source=ESC22, rule_id="CV-VALVE-ALERT"))
        _q(out, id="as_severe_symptomatic", trigger="Valvular disease", text="Is this severe AND symptomatic aortic stenosis?", rationale="Safety alert trigger.", answer_type="yes_no_unknown", priority=1, rule_id="CV-VALVE-002", source=ESC22)

    if ex.pr_bpm is not None and (ex.pr_bpm > 120 or ex.pr_bpm < 40):
        out.alerts.append(Alert(id="hr-abnormal", severity="critical", title="Heart rate outside safe range", detail=f"PR {ex.pr_bpm}/min.", action="ECG and assessment for unstable arrhythmia.", supporting=[f"PR {ex.pr_bpm}"], source=LOCAL, rule_id="CV-HR-001"))
    if ex.bp_systolic is not None and ex.bp_diastolic is not None and (ex.bp_systolic >= 180 or ex.bp_diastolic >= 110):
        out.problems.append(Problem(id="p-htn", title="Severely elevated blood pressure", supporting=[f"BP {ex.bp_systolic}/{ex.bp_diastolic}"],
                                    significance="Repeat measurement; assess for end-organ damage", action="Repeat BP; review antihypertensives",
                                    consult=None, timing="Before elective surgery", postpone_elective=False, source=ESC22, rule_id="CV-HTN-001"))

    # ---------------- Antithrombotic combinations --------------------------------------
    n_antiplatelet = len(classes.get("antiplatelet_aspirin", [])) + len(classes.get("antiplatelet_p2y12", []))
    n_anticoag = sum(len(classes.get(c, [])) for c in ("doac_xa", "doac_iia", "vka", "lmwh", "ufh", "fondaparinux"))
    if n_antiplatelet >= 2:
        out.alerts.append(Alert(id="dapt", severity="warning", title="Dual antiplatelet therapy", detail="Aspirin + P2Y12 inhibitor recorded.",
                                action="Establish DAPT indication (stent? ACS?) and agree interruption with cardiology. Neuraxial techniques need timing check.",
                                supporting=classes.get("antiplatelet_aspirin", []) + classes.get("antiplatelet_p2y12", []), source=ESRA22, rule_id="AT-COMB-001"))
        _q(out, id="dapt_reason", trigger="DAPT", text="Why is the patient on dual antiplatelet therapy (recent stent, ACS, peripheral revascularisation, other)?", rationale="Interruption safety depends on indication.", answer_type="text", priority=2, required=True, rule_id="AT-COMB-001", source=ESC22)
    if n_antiplatelet >= 1 and n_anticoag >= 1:
        out.alerts.append(Alert(id="triple-or-dual-pathway", severity="warning", title="Antiplatelet + anticoagulant combination", detail="High bleeding-risk combination.",
                                action="Specialist-agreed plan for each agent.", supporting=[], source=ESRA22, rule_id="AT-COMB-002"))
    for m in ctx.pac.history.medications:
        g, c = resolve(m.generic or m.brand)
        if c and c.startswith(("antiplatelet", "doac", "vka", "lmwh", "fondaparinux")):
            _q(out, id=f"last_dose_{m.id}", trigger=f"{g} recorded", text=f"Exact date/time of last {g} dose?", rationale="Required for interruption and neuraxial timing.", answer_type="datetime", priority=3, required=True, rule_id="AT-LASTDOSE", source=ESRA22)
        if c == "lmwh":
            _q(out, id=f"lmwh_dose_{m.id}", trigger="LMWH", text=f"{g} dose category?", rationale="Neuraxial interval differs for prophylactic vs therapeutic dose.", answer_type="choice", choices=["prophylactic", "therapeutic"], priority=3, required=True, rule_id="AT-LMWH-DOSE", source=ESRA22)

    # ---------------- Respiratory ------------------------------------------------------
    if ctx.any_present("copd", "asthma") == "present":
        for qid, text in [("resp_baseline", "Baseline symptoms and room-air SpO2?"), ("resp_exacerbation", "Exacerbation or steroid course in the last 6 weeks?"),
                          ("resp_icu", "Previous ICU admission / intubation for respiratory disease?"), ("resp_inhalers", "Current inhalers and adherence?")]:
            _q(out, id=qid, trigger="COPD/asthma", text=text, rationale="Respiratory optimisation and risk.", answer_type="text", priority=3, rule_id="RESP-" + qid, source=ESAIC_PREOP)
    if ex.spo2 is not None and ex.on_oxygen == "no" and ex.spo2 < 92:
        out.alerts.append(Alert(id="hypoxaemia", severity="critical", title="Hypoxaemia on room air", detail=f"SpO2 {ex.spo2}%.", action="Assess cause (infection, HF, chronic disease); consider ABG.", supporting=[f"SpO2 {ex.spo2}%"], source=LOCAL, rule_id="RESP-HYPOX"))
        out.investigations.append(Investigation(id="inv-abg", test="Arterial blood gas", classification="indicated", reason=f"SpO2 {ex.spo2}% on room air.", changes_management="Identifies hypercapnia/chronic respiratory failure; informs ventilation and disposition.", timing="Before surgery", priority="urgent", source=LOCAL, rule_id="RESP-HYPOX"))
    if ctx.f("chest_infection") == "present":
        out.problems.append(Problem(id="p-chest-infection", title="Active respiratory infection", supporting=["Chest infection recorded"], significance="Increases pulmonary complications (ARISCAT +17)",
                                    action="Treat; consider delaying elective surgery", consult=None, timing="Before elective surgery", postpone_elective=elective, source=ESAIC_PREOP, rule_id="RESP-INF"))
    if ctx.f("osa") == "present" or ctx.bmi and ctx.bmi >= 35 or ctx.f("osa") == "unknown":
        for qid, text in [("osa_snoring", "Does the patient snore loudly?"), ("osa_tired", "Often tired or sleepy during the day?"), ("osa_observed", "Has anyone observed the patient stop breathing during sleep?")]:
            _q(out, id=qid, trigger="OSA screening (STOP-Bang)", text=text, rationale="STOP-Bang input.", answer_type="yes_no_unknown", priority=4, rule_id="RESP-STOPBANG", source=ESAIC_PREOP)

    # ---------------- Endocrine --------------------------------------------------------
    if ctx.f("diabetes") == "present" or ctx.f("diabetes_on_insulin") == "present":
        for qid, text, at in [("dm_type", "Diabetes type?", "choice"), ("dm_hypo", "Recent hypoglycaemia or DKA?", "yes_no_unknown"),
                              ("dm_gastroparesis", "Symptoms of gastroparesis (early satiety, vomiting)?", "yes_no_unknown")]:
            _q(out, id=qid, trigger="Diabetes", text=text, rationale="Perioperative glycaemic and aspiration planning.", answer_type=at, choices=["type 1", "type 2", "other"] if at == "choice" else [], priority=3, rule_id="DM-" + qid, source=ESAIC_PREOP)
        if ctx.lab("hba1c") is None:
            out.investigations.append(Investigation(id="inv-hba1c", test="HbA1c", classification="indicated", reason="Diabetes without recent HbA1c.", changes_management="Glycaemic optimisation before elective surgery.", timing="Within 3 months of surgery", priority="routine", source=ESAIC_PREOP, rule_id="DM-HBA1C"))
        hba1c = ctx.lab("hba1c")
        if hba1c is not None and hba1c > 8.5:
            out.problems.append(Problem(id="p-dm", title="Suboptimal glycaemic control", supporting=[f"HbA1c {hba1c}%"], significance="Associated with perioperative complications",
                                        action="Diabetes team optimisation if surgery can be delayed", consult="Diabetes team", timing="Before elective surgery", postpone_elective=False, source=ESAIC_PREOP, rule_id="DM-CONTROL"))
    if "sglt2i" in classes:
        _q(out, id="sglt2_last_dose", trigger="SGLT2 inhibitor", text="Date/time of last SGLT2 inhibitor dose?", rationale="Euglycaemic DKA risk; interruption interval.", answer_type="datetime", priority=3, required=True, rule_id="DM-SGLT2", source=ESAIC_PREOP)
    if "glp1" in classes or "gip_glp1" in classes:
        _q(out, id="glp1_gi_symptoms", trigger="GLP-1 / GIP-GLP-1 agonist", text="Nausea, vomiting, bloating or early satiety today?", rationale="Aspiration risk from delayed gastric emptying.", answer_type="yes_no_unknown", priority=1, required=True, rule_id="DM-GLP1", source=ESAIC_PREOP)
    if ctx.lab("glucose") is not None and ctx.lab("glucose") > 20:
        out.alerts.append(Alert(id="hyperglycaemia", severity="critical", title="Marked hyperglycaemia", detail=f"Glucose {ctx.lab('glucose'):.1f} mmol/L.", action="Check ketones/acid-base to exclude DKA/HHS.", supporting=[], source=LOCAL, rule_id="DM-HYPERGLY"))

    # ---------------- Renal / electrolytes ---------------------------------------------
    if ctx.f("ckd") == "present" or ctx.f("dialysis") == "present":
        _q(out, id="ckd_baseline_cr", trigger="CKD", text="Baseline creatinine (with unit) and date?", rationale="Distinguish CKD from AKI.", answer_type="text", priority=4, rule_id="RENAL-001", source=ESAIC_PREOP)
        if ctx.f("dialysis") == "present":
            _q(out, id="dialysis_last", trigger="Dialysis", text="Date/time of last dialysis session and dry weight?", rationale="Volume and potassium status.", answer_type="text", priority=2, required=True, rule_id="RENAL-002", source=ESAIC_PREOP)
        if ctx.lab("k") is None:
            out.investigations.append(Investigation(id="inv-k", test="Electrolytes (Na, K)", classification="indicated", reason="CKD.", changes_management="Hyperkalaemia management.", timing="Within 24-48 h before surgery", priority="routine", source=ESAIC_PREOP, rule_id="RENAL-K"))
    k = ctx.lab("k")
    if k is not None and (k >= 6.0 or k < 3.0):
        out.alerts.append(Alert(id="potassium", severity="critical", title="Significant potassium abnormality", detail=f"K {k:.1f} mmol/L.", action="Repeat and treat; ECG.", supporting=[f"K {k:.1f}"], source=LOCAL, rule_id="LYTE-K"))
    na = ctx.lab("na")
    if na is not None and (na < 125 or na > 155):
        out.alerts.append(Alert(id="sodium", severity="critical", title="Significant sodium abnormality", detail=f"Na {na:.0f} mmol/L.", action="Assess cause and correction plan.", supporting=[], source=LOCAL, rule_id="LYTE-NA"))
    if ctx.lab("creatinine") is None and (n_anticoag or ctx.f("ckd") == "present" or (ctx.procedure and ctx.procedure["esc_risk"] != "low")):
        out.investigations.append(Investigation(id="inv-creatinine", test="Serum creatinine (with unit) / eGFR", classification="indicated", reason="Needed for CrCl, drug timing and risk scores.", changes_management="Anticoagulant interruption and RCRI.", timing="Before surgery", priority="routine", source=ESAIC_PREOP, rule_id="RENAL-CR"))

    # ---------------- Haematology ------------------------------------------------------
    hb = ctx.lab("hb")
    if hb is not None and hb < 13 and (ctx.sex == "M" or hb < 12):
        out.problems.append(Problem(id="p-anaemia", title="Preoperative anaemia", supporting=[f"Hb {hb:.1f} g/dL"], significance="Associated with transfusion and adverse outcomes",
                                    action="Investigate cause (iron studies); treat if time allows", consult=None, timing="Before elective surgery", postpone_elective=False, source=ESAIC_PREOP, rule_id="HEME-ANAEMIA"))
    plt = ctx.lab("plt")
    if plt is not None and plt < 100:
        sev = "critical" if plt < 50 or ctx.neuraxial_planned else "warning"
        out.alerts.append(Alert(id="thrombocytopenia", severity=sev, title="Thrombocytopenia", detail=f"Platelets {plt:.0f} x10^9/L.", action="Assess cause; relevant to neuraxial and surgical bleeding.", supporting=[], source=ESRA22, rule_id="HEME-PLT"))
    inr = ctx.lab("inr")
    if inr is not None and inr > 1.5 and ctx.neuraxial_planned:
        out.alerts.append(Alert(id="inr-neuraxial", severity="critical", title="Raised INR with neuraxial plan", detail=f"INR {inr:.2f}.", action="Neuraxial technique not appropriate until INR within guideline threshold - verify threshold.", supporting=[], source=ESRA22, rule_id="HEME-INR-NEURAX"))

    # ---------------- Infection / sepsis ------------------------------------------------
    if ctx.f("sepsis") == "present":
        out.alerts.append(Alert(id="sepsis", severity="critical", title="Sepsis", detail="Sepsis recorded.", action="Resuscitation and source control per sepsis pathway; plan critical-care disposition.", supporting=[], source=LOCAL, rule_id="INF-SEPSIS"))

    # ---------------- Airway -------------------------------------------------------------
    airway_flags = []
    if ctx.pac.prior.difficult_intubation.status == "present":
        airway_flags.append("Previous difficult intubation")
    if ctx.pac.prior.difficult_mask_ventilation.status == "present":
        airway_flags.append("Previous difficult mask ventilation")
    if ex.mallampati in (3, 4):
        airway_flags.append(f"Mallampati {ex.mallampati}")
    if ex.mouth_opening_cm is not None and ex.mouth_opening_cm < 3:
        airway_flags.append(f"Mouth opening {ex.mouth_opening_cm} cm")
    if ex.neck_movement in ("reduced", "fixed"):
        airway_flags.append(f"Neck movement {ex.neck_movement}")
    if ex.thyromental_cm is not None and ex.thyromental_cm < 6:
        airway_flags.append(f"Thyromental distance {ex.thyromental_cm} cm")
    if ex.upper_lip_bite == 3:
        airway_flags.append("Upper lip bite class 3")
    if airway_flags:
        if ctx.pac.prior.difficult_intubation.status == "present":
            _q(out, id="airway_prior_technique", trigger="Previous difficult intubation", text="What device/technique was finally successful? Are records available?", rationale="Guides airway strategy.", answer_type="text", priority=1, required=True, rule_id="AW-001", source=LOCAL)
        if a.get("airway_plan_documented") != "yes":
            out.alerts.append(Alert(id="difficult-airway", severity="critical" if len(airway_flags) >= 2 or "Previous difficult intubation" in airway_flags else "warning",
                                    title="Predictors of difficult airway", detail="; ".join(airway_flags),
                                    action="Document airway strategy (mask ventilation, laryngoscopy, SGA and front-of-neck access) and equipment.",
                                    supporting=airway_flags, source=LOCAL, rule_id="AW-ALERT"))
            _q(out, id="airway_plan_documented", trigger="Airway predictors", text="Airway plan documented (primary, backup, FONA, equipment)?", rationale="Clears the difficult-airway alert.", answer_type="yes_no_unknown", priority=1, rule_id="AW-PLAN", source=LOCAL)

    # ---------------- Functional capacity -----------------------------------------------
    if ex.climbs_two_flights == "unknown":
        _q(out, id="fc_two_flights", trigger="Functional capacity not recorded", text="Can the patient climb two flights of stairs without stopping?", rationale="Functional capacity drives further cardiac evaluation (ESC 2022).", answer_type="yes_no_unknown", priority=4, required=True, rule_id="FC-001", source=ESC22)
    elif ex.climbs_two_flights == "no" and ctx.procedure and ctx.procedure["esc_risk"] != "low":
        out.investigations.append(Investigation(id="inv-biomarkers-poorfc", test="hs-troponin and BNP/NT-proBNP", classification="consider", reason="Poor functional capacity before intermediate/high-risk surgery.",
                                                changes_management="Risk stratification and postoperative troponin surveillance baseline.", timing="Before surgery", priority="routine", source=ESC22, rule_id="FC-BIOM"))

    # ---------------- Peripheral arterial disease ---------------------------------------
    if ctx.f("peripheral_arterial_disease") == "present":
        _q(out, id="pad_symptoms", trigger="Peripheral arterial disease", text="Claudication distance, rest pain or tissue loss? Date of last revascularisation?", rationale="Severity and antiplatelet indication.", answer_type="text", priority=4, rule_id="PAD-001", source=ESC22)

    # ---------------- Scope ------------------------------------------------------------
    if ctx.f("pregnancy") == "present":
        out.alerts.append(Alert(id="scope-obstetric", severity="warning", title="Outside initial scope: pregnancy", detail="Obstetric pathway not implemented.", action="Use the obstetric anaesthesia pathway.", supporting=[], source=LOCAL, rule_id="SCOPE-OB", reviewed=True))
    if ctx.age is not None and ctx.age < 18:
        out.alerts.append(Alert(id="scope-paediatric", severity="warning", title="Outside initial scope: paediatric patient", detail="Paediatric pathway not implemented.", action="Use the paediatric pathway.", supporting=[], source=LOCAL, rule_id="SCOPE-PED", reviewed=True))

    out.questions.sort(key=lambda q: q.priority)
    return out


RULES_ENGINE_VERSION = "0.1.0"
