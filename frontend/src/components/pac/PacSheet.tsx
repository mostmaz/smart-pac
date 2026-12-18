"use client";
/**
 * Digital version of the hospital's paper Preoperative Anesthesia Chart (PAC).
 * Section order, labels and grid layout follow the printed form; expanded
 * clinical fields sit inside the same sections, under "More…" where needed.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import type { Finding, Medication, PACData, Patient, Tri } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Cell, NumIn, SectionTab, TriToggle, TxtIn, YNU } from "./fields";

export type Setter = (path: string, value: unknown) => void;

const EMPTY_F: Finding = { status: "unknown", details: "", active: true };

function F({ data, set, k, label }: { data: PACData; set: Setter; k: string; label: string }) {
  const f = data.medical.findings[k] ?? EMPTY_F;
  return (
    <Cell label={label + ":"}>
      {f.status === "present" && <TxtIn label={`${label} details`} placeholder="details / control" value={f.details} onChange={(v) => set(`medical.findings.${k}`, { ...f, details: v })} />}
      <TriToggle label={label} value={f.status} onChange={(v) => set(`medical.findings.${k}`, { ...f, status: v })} />
    </Cell>
  );
}

export function TitleBlock({ patient }: { patient: Patient }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="pac-title px-5 py-2 text-lg font-medium">Preoperative anesthesia chart (PAC)</div>
      <div className="text-end text-xs leading-tight text-slate-600">
        <div className="text-base font-bold text-teal-700">Demo Hospital</div>
        {patient.synthetic && <div className="font-semibold text-red-700">SYNTHETIC TEST PATIENT</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Stage 1 */
export function HeaderSection({ data, set, patient }: { data: PACData; set: Setter; patient: Patient }) {
  const h = data.header;
  const bmi = h.weight_kg && h.height_cm ? (h.weight_kg / (h.height_cm / 100) ** 2).toFixed(1) : "—";
  return (
    <div className="pac-grid mt-4" style={{ gridTemplateColumns: "2.2fr 1fr 1.1fr 1.1fr 1.1fr" }}>
      <Cell label="Name:"><span className="text-[#1e3a8a]">{patient.full_name}</span></Cell>
      <Cell label="Age:"><NumIn label="Age" value={h.age_years} onChange={(v) => set("header.age_years", v)} min={0} max={120} /></Cell>
      <Cell label="Gender:"><span className={cn("rounded px-1", patient.sex === "F" && "ring-1 ring-black")}>F</span><span className={cn("rounded px-1", patient.sex === "M" && "ring-1 ring-black")}>M</span></Cell>
      <Cell label="Weight:"><NumIn label="Weight" unit="kg" value={h.weight_kg} onChange={(v) => set("header.weight_kg", v)} /></Cell>
      <Cell label="Height:"><NumIn label="Height" unit="cm" value={h.height_cm} onChange={(v) => set("header.height_cm", v)} /></Cell>
      <Cell label="Surgeon:"><TxtIn label="Surgeon" value={data.surgery.surgeon} onChange={(v) => set("surgery.surgeon", v)} /></Cell>
      <Cell label="Procedure:" span={3}><ProcedurePicker data={data} set={set} /></Cell>
      <Cell label="BMI:"><span className="text-[#1e3a8a]">{bmi}</span></Cell>
    </div>
  );
}

function ProcedurePicker({ data, set }: { data: PACData; set: Setter }) {
  const [open, setOpen] = useState(false);
  const q = data.surgery.procedure;
  const { data: res } = useQuery({ queryKey: ["procedures", q], queryFn: () => api<{ items: any[] }>(`/api/procedures?q=${encodeURIComponent(q)}`), enabled: open });
  return (
    <div className="relative w-full">
      <input aria-label="Procedure" value={q} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={(e) => { set("surgery.procedure", e.target.value); set("surgery.procedure_code", null); }} />
      {data.surgery.procedure && !data.surgery.procedure_code && <span className="absolute end-0 top-1 text-[10px] text-amber-700">not linked to catalogue</span>}
      {open && res && res.items.length > 0 && (
        <ul className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border bg-white text-sm shadow-lg">
          {res.items.map((p) => (
            <li key={p.code}>
              <button type="button" className="w-full px-3 py-2 text-start hover:bg-teal-50" onMouseDown={() => { set("surgery.procedure", p.name); set("surgery.procedure_code", p.code); set("surgery.specialty", p.specialty); }}>
                {p.name} <span className="text-xs text-slate-500">· {p.specialty} · ESC {p.esc_risk} · bleeding {p.bleeding_risk}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function SurgeryDetails({ data, set }: { data: PACData; set: Setter }) {
  const s = data.surgery;
  const local = s.scheduled_at ? s.scheduled_at.slice(0, 16) : "";
  const toggle = (arr: string[], v: string) => (arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);
  return (
    <div className="pac-grid mt-2" style={{ gridTemplateColumns: "repeat(4, 1fr)" }}>
      <Cell label="Specialty:"><TxtIn label="Specialty" value={s.specialty} onChange={(v) => set("surgery.specialty", v)} /></Cell>
      <Cell label="Indication:" span={2}><TxtIn label="Indication" value={s.indication} onChange={(v) => set("surgery.indication", v)} /></Cell>
      <Cell label="Urgency:">
        <select aria-label="Urgency" value={s.urgency ?? ""} onChange={(e) => set("surgery.urgency", e.target.value || null)}>
          <option value="">? unknown</option><option value="elective">Elective</option><option value="time_sensitive">Time-sensitive</option><option value="urgent">Urgent</option><option value="emergency">Emergency</option>
        </select>
      </Cell>
      <Cell label="Date/time:" span={2}>
        <input type="datetime-local" aria-label="Scheduled date and time" value={local}
          onChange={(e) => set("surgery.scheduled_at", e.target.value ? `${e.target.value}:00+03:00` : null)} />
        <span className="lbl text-xs">Asia/Baghdad (+03:00)</span>
      </Cell>
      <Cell label="Duration:"><NumIn label="Expected duration" unit="min" value={s.expected_duration_min} onChange={(v) => set("surgery.expected_duration_min", v)} /></Cell>
      <Cell label="Blood loss:"><NumIn label="Expected blood loss" unit="mL" value={s.expected_blood_loss_ml} onChange={(v) => set("surgery.expected_blood_loss_ml", v)} /></Cell>
      <Cell label="Position:"><TxtIn label="Position" value={s.position} onChange={(v) => set("surgery.position", v)} /></Cell>
      <Cell label="Anticipated:" span={3}>
        {["GA", "spinal", "epidural", "USNB", "IV_sedation"].map((a) => (
          <label key={a} className="inline-flex min-h-8 items-center gap-1 text-xs">
            <input type="checkbox" className="h-4 w-4" checked={s.anticipated_anesthesia.includes(a)} onChange={() => set("surgery.anticipated_anesthesia", toggle(s.anticipated_anesthesia, a))} />{a.replace("_", " ")}
          </label>
        ))}
      </Cell>
    </div>
  );
}

/* ------------------------------------------------------------------ Stage 2: History / Medical / Prior */
export function HistorySection({ data, set, showMeds = true }: { data: PACData; set: Setter; showMeds?: boolean }) {
  const ops = data.history.previous_operations;
  const rows = Math.max(3, ops.length);
  const meds = data.history.medications;
  const allergy = data.history.drug_allergy;
  const setOp = (i: number, patch: Partial<PACData["history"]["previous_operations"][number]>) => {
    const blank = { procedure: "", year: null, anesthesia: "", complications: "" };
    const next = Array.from({ length: Math.max(ops.length, i + 1) }, (_, j) => ops[j] ?? blank);
    next[i] = { ...next[i], ...patch };
    set("history.previous_operations", next);
  };
  return (
    <>
      <SectionTab id="sec-history">History</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: showMeds ? "1.2fr 1fr 1fr 0.9fr" : "1.5fr 1fr" }}>
        <Cell className="font-medium">Previous surgery</Cell>
        {showMeds && <Cell className="font-medium" span={2}>Medications</Cell>}
        <Cell className="font-medium">Drug allergy <TriToggle label="Drug allergy" value={allergy.status} onChange={(v) => set("history.drug_allergy", { ...allergy, status: v })} /></Cell>
        {Array.from({ length: rows }).map((_, i) => {
          const o = ops[i];
          return [
            <Cell key={`o${i}`} label={`${i + 1}.`}>
              <TxtIn label={`Previous surgery ${i + 1}`} value={o?.procedure} onChange={(v) => setOp(i, { procedure: v })} />
              <input aria-label={`Year of surgery ${i + 1}`} type="number" placeholder="year" className="!w-16" value={o?.year ?? ""} onChange={(e) => setOp(i, { year: e.target.value ? Number(e.target.value) : null })} />
            </Cell>,
            showMeds && <Cell key={`m${i}`} label={`${i + 1}.`}><span className="truncate text-[#1e3a8a]">{meds[i] ? `${meds[i].generic || meds[i].brand} ${meds[i].dose}` : ""}</span></Cell>,
            showMeds && <Cell key={`n${i}`} label={`${i + 1 + rows}.`}><span className="truncate text-[#1e3a8a]">{meds[i + rows] ? `${meds[i + rows].generic || meds[i + rows].brand} ${meds[i + rows].dose}` : ""}</span></Cell>,
            <Cell key={`a${i}`}>{i === 0 && allergy.status === "present" && <TxtIn label="Allergy list" placeholder="drug: reaction" value={data.history.allergy_list} onChange={(v) => set("history.allergy_list", v)} />}</Cell>,
          ];
        })}
      </div>
      {showMeds && <p className="mt-1 text-xs text-slate-500">Medications are edited in stage 3 (Medication reconciliation).</p>}
    </>
  );
}

const MEDICAL_PAPER: [string, string][][] = [
  [["hypertension", "Hypertension"], ["diabetes", "DM"], ["respiratory", "Respiratory"]],
  [["arrhythmia", "Arrhythmia"], ["cns", "CNS"], ["asthma", "Asthma"]],
  [["cardiac", "Cardiac"], ["thyroid", "Thyroid"], ["smoking", "Smoking"]],
  [["cardiac_cath", "Cardiac cath"], ["blood_diseases", "Blood diseases"], ["alcohol", "Alcohol"]],
  [["musculoskeletal", "Musculoskeletal"], ["gut", "GUT"], ["pregnancy", "Pregnancy"]],
];

const MEDICAL_EXPANDED: { group: string; items: [string, string][] }[] = [
  { group: "Cardiovascular", items: [["ischemic_heart_disease", "Ischaemic heart disease"], ["unstable_angina", "Unstable angina"], ["myocardial_infarction", "Previous MI"], ["pci_stent", "PCI / stent"], ["cabg", "CABG"], ["heart_failure", "Heart failure"], ["atrial_fibrillation", "Atrial fibrillation"], ["valvular_disease", "Valvular disease"], ["aortic_stenosis", "Aortic stenosis"], ["cardiomyopathy", "Cardiomyopathy"], ["pulmonary_hypertension", "Pulmonary hypertension"], ["pacemaker_icd", "Pacemaker / ICD"], ["peripheral_arterial_disease", "Peripheral arterial disease"]] },
  { group: "Respiratory", items: [["copd", "COPD"], ["osa", "OSA"], ["chest_infection", "Chest infection (last month)"], ["interstitial_lung_disease", "ILD"], ["home_oxygen", "Home oxygen"], ["pulmonary_embolism", "Previous PE"], ["chronic_respiratory_failure", "Chronic respiratory failure"]] },
  { group: "Endocrine", items: [["diabetes_on_insulin", "Diabetes on insulin"], ["adrenal_insufficiency", "Adrenal insufficiency"], ["chronic_steroids", "Chronic steroids"], ["obesity", "Obesity"]] },
  { group: "Neurological", items: [["stroke_tia", "Stroke / TIA"], ["epilepsy", "Epilepsy"], ["neuromuscular_disease", "Neuromuscular disease"], ["dementia", "Dementia / cognitive impairment"]] },
  { group: "Renal / hepatic", items: [["ckd", "CKD"], ["aki", "AKI"], ["dialysis", "Dialysis"], ["cirrhosis", "Cirrhosis / liver disease"], ["portal_hypertension", "Portal hypertension"]] },
  { group: "Haematology", items: [["anemia", "Anaemia"], ["thrombocytopenia", "Thrombocytopenia"], ["coagulation_disorder", "Coagulation disorder"], ["dvt_history", "DVT history"], ["thrombophilia", "Thrombophilia"], ["bleeding_history", "Bleeding history"]] },
  { group: "Other", items: [["active_cancer", "Active cancer"], ["immunosuppression", "Immunosuppression"], ["active_infection", "Active infection"], ["sepsis", "Sepsis"], ["frailty", "Frailty"], ["malnutrition", "Malnutrition"]] },
];

export function MedicalSection({ data, set, expand }: { data: PACData; set: Setter; expand?: boolean }) {
  const [more, setMore] = useState(!!expand);
  const nPresent = MEDICAL_EXPANDED.flatMap((g) => g.items).filter(([k]) => data.medical.findings[k]?.status === "present").length;
  return (
    <>
      <SectionTab id="sec-medical">Medical</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
        {MEDICAL_PAPER.flat().map(([k, l]) => <F key={k} data={data} set={set} k={k} label={l} />)}
        <Cell label="Others:" span={3}><TxtIn label="Other medical history" value={data.medical.others} onChange={(v) => set("medical.others", v)} /></Cell>
      </div>
      <button type="button" className="no-print mt-1 inline-flex min-h-9 items-center gap-1 text-sm font-medium text-teal-800" onClick={() => setMore(!more)} aria-expanded={more}>
        {more ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />} Detailed conditions {nPresent > 0 && `(${nPresent} positive)`}
      </button>
      {more && MEDICAL_EXPANDED.map((g) => (
        <div key={g.group} className="mt-2">
          <div className="text-xs font-semibold text-slate-600">{g.group}</div>
          <div className="pac-grid" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
            {g.items.map(([k, l]) => <F key={k} data={data} set={set} k={k} label={l} />)}
            {Array.from({ length: (3 - (g.items.length % 3)) % 3 }).map((_, i) => <Cell key={i} />)}
          </div>
        </div>
      ))}
    </>
  );
}

const PRIOR_PAPER: [string, string][] = [["previous_ga", "Previous GA"], ["previous_regional_block", "Previous regional block"], ["icu_admission", "ICU admission"], ["delayed_recovery", "Delay recovery"], ["difficult_intubation", "Difficult intubation"]];
const PRIOR_MORE: [string, string][] = [["difficult_mask_ventilation", "Difficult mask ventilation"], ["ponv_history", "PONV / motion sickness"], ["transfusion_history", "Transfusion"], ["family_anesthesia_complication", "Family anaesthesia complication"], ["malignant_hyperthermia", "Malignant hyperthermia"], ["prolonged_nm_block", "Prolonged NM block"]];

export function PriorSection({ data, set }: { data: PACData; set: Setter }) {
  const cell = ([k, l]: [string, string]) => (
    <Cell key={k} label={l + ":"} className="flex-wrap"><TriToggle label={l} value={data.prior[k]?.status ?? "unknown"} onChange={(v) => set(`prior.${k}`, { ...(data.prior[k] ?? EMPTY_F), status: v })} /></Cell>
  );
  return (
    <>
      <SectionTab id="sec-prior">Prior</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "repeat(5, 1fr)" }}>{PRIOR_PAPER.map(cell)}</div>
      <div className="pac-grid mt-1" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>{PRIOR_MORE.map(cell)}</div>
    </>
  );
}

/* ------------------------------------------------------------------ Stage 3: medications */
export function MedicationEditor({ data, set }: { data: PACData; set: Setter }) {
  const meds = data.history.medications;
  const [q, setQ] = useState("");
  const { data: hits } = useQuery({ queryKey: ["meds", q], queryFn: () => api<any[]>(`/api/medications?q=${encodeURIComponent(q)}`), enabled: q.length >= 2 });
  const add = (m: Partial<Medication>) => {
    set("history.medications", [...meds, { id: `m${Date.now().toString(36)}`, generic: "", brand: "", drug_class: "", dose: "", route: "", frequency: "", indication: "", duration: "", last_dose_at: null, verified: false, ...m }]);
    setQ("");
  };
  const upd = (i: number, patch: Partial<Medication>) => set("history.medications", meds.map((m, j) => (j === i ? { ...m, ...patch } : m)));
  return (
    <>
      <SectionTab id="sec-meds">Medications</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "1.4fr 0.8fr 0.8fr 1.2fr 1.4fr 0.5fr" }}>
        {["Drug (generic / brand)", "Dose", "Frequency", "Indication", "Last dose (date/time)", ""].map((h) => <Cell key={h} className="font-medium">{h}</Cell>)}
        {meds.map((m, i) => [
          <Cell key={`g${i}`} label={`${i + 1}.`}><span className="text-[#1e3a8a]">{m.generic || "?"}{m.brand && <span className="text-xs text-slate-500"> ({m.brand})</span>}</span>{!m.drug_class && <span className="text-[10px] text-amber-700">unresolved</span>}</Cell>,
          <Cell key={`d${i}`}><TxtIn label="Dose" value={m.dose} onChange={(v) => upd(i, { dose: v })} /></Cell>,
          <Cell key={`f${i}`}><TxtIn label="Frequency" value={m.frequency} onChange={(v) => upd(i, { frequency: v })} /></Cell>,
          <Cell key={`i${i}`}><TxtIn label="Indication" value={m.indication} onChange={(v) => upd(i, { indication: v })} /></Cell>,
          <Cell key={`l${i}`}><input type="datetime-local" aria-label="Last dose" value={m.last_dose_at?.slice(0, 16) ?? ""} onChange={(e) => upd(i, { last_dose_at: e.target.value ? `${e.target.value}:00+03:00` : null })} /></Cell>,
          <Cell key={`x${i}`}><button type="button" aria-label="Remove medication" className="flex h-8 w-8 items-center justify-center text-red-700" onClick={() => set("history.medications", meds.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></button></Cell>,
        ])}
        <Cell span={6}>
          <div className="relative w-full">
            <div className="flex items-center gap-2"><Plus className="h-4 w-4 text-teal-700" /><input aria-label="Add medication" placeholder="Add medication — type generic or brand (e.g. Plavix, Eliquis, Mounjaro)" value={q} onChange={(e) => setQ(e.target.value)} /></div>
            {q.length >= 2 && (
              <ul className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border bg-white text-sm shadow-lg">
                {hits?.map((h) => (
                  <li key={h.generic}><button type="button" className="w-full px-3 py-2 text-start hover:bg-teal-50" onClick={() => add({ generic: h.generic, brand: h.brands.find((b: string) => b.toLowerCase().includes(q.toLowerCase())) ?? "", drug_class: h.drug_class, verified: true })}>
                    <b>{h.generic}</b> <span className="text-xs text-slate-500">{h.brands.join(", ")} · {h.class_label}</span></button></li>
                ))}
                <li><button type="button" className="w-full px-3 py-2 text-start text-amber-800 hover:bg-amber-50" onClick={() => add({ generic: q })}>Add “{q}” as unverified free text</button></li>
              </ul>
            )}
          </div>
        </Cell>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ Stage 4: examination */
export function ExaminationSection({ data, set }: { data: PACData; set: Setter }) {
  const e = data.examination;
  const s = (k: string) => (v: unknown) => set(`examination.${k}`, v);
  return (
    <>
      <SectionTab id="sec-exam">Examination</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "1fr 1fr 1fr" }}>
        <Cell label="PR:"><NumIn label="Pulse rate" unit="/min" value={e.pr_bpm} onChange={s("pr_bpm")} /></Cell>
        <Cell label="Cardiac exam:"><TxtIn label="Cardiac exam" value={e.cardiac_exam} onChange={s("cardiac_exam")} /></Cell>
        <Cell label="Denture:"><TriToggle label="Denture" value={e.denture} onChange={s("denture")} /></Cell>
        <Cell label="BP:"><NumIn label="Systolic BP" value={e.bp_systolic} onChange={s("bp_systolic")} /> / <NumIn label="Diastolic BP" unit="mmHg" value={e.bp_diastolic} onChange={s("bp_diastolic")} /></Cell>
        <Cell label="Chest exam:"><TxtIn label="Chest exam" value={e.chest_exam} onChange={s("chest_exam")} /></Cell>
        <Cell label="Neck movement:">
          <select aria-label="Neck movement" value={e.neck_movement ?? ""} onChange={(ev) => set("examination.neck_movement", ev.target.value || null)}><option value="">?</option><option value="normal">normal</option><option value="reduced">reduced</option><option value="fixed">fixed</option></select>
        </Cell>
        <Cell label="SpO2:"><NumIn label="SpO2" unit="%" value={e.spo2} onChange={s("spo2")} /><span className="lbl text-xs">on O2</span><YNU label="On oxygen" value={e.on_oxygen} onChange={s("on_oxygen")} /></Cell>
        <Cell label="Basal crackles:"><TriToggle label="Basal crackles" value={e.basal_crackles} onChange={s("basal_crackles")} /></Cell>
        <Cell label="Mouth opening:"><NumIn label="Mouth opening" unit="cm" value={e.mouth_opening_cm} onChange={s("mouth_opening_cm")} /></Cell>
        <Cell label="Temp:"><NumIn label="Temperature" unit="°C" value={e.temp_c} onChange={s("temp_c")} /></Cell>
        <Cell label="Oedema:"><TriToggle label="Peripheral oedema" value={e.peripheral_edema} onChange={s("peripheral_edema")} /></Cell>
        <Cell label="Mallampati:">
          {[1, 2, 3, 4].map((m) => (
            <button key={m} type="button" aria-pressed={e.mallampati === m} onClick={() => set("examination.mallampati", e.mallampati === m ? null : m)}
              className={cn("h-8 w-9 rounded border text-sm font-semibold", e.mallampati === m ? "border-black bg-black text-white" : "border-slate-400")}>{["I", "II", "III", "IV"][m - 1]}</button>
          ))}
        </Cell>
        <Cell label="Others:" span={3}><TxtIn label="Other examination" value={e.others} onChange={s("others")} /></Cell>
      </div>
      <div className="mt-2 text-xs font-semibold text-slate-600">Airway (assess mask ventilation, laryngoscopy, SGA and front-of-neck access separately — not Mallampati alone)</div>
      <div className="pac-grid" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
        <Cell label="Thyromental:"><NumIn label="Thyromental distance" unit="cm" value={e.thyromental_cm} onChange={s("thyromental_cm")} /></Cell>
        <Cell label="Neck circ.:"><NumIn label="Neck circumference" unit="cm" value={e.neck_circumference_cm} onChange={s("neck_circumference_cm")} /></Cell>
        <Cell label="Upper lip bite:"><select aria-label="Upper lip bite" value={e.upper_lip_bite ?? ""} onChange={(ev) => set("examination.upper_lip_bite", ev.target.value ? Number(ev.target.value) : null)}><option value="">?</option><option value="1">Class 1</option><option value="2">Class 2</option><option value="3">Class 3</option></select></Cell>
        <Cell label="Loose teeth:"><TriToggle label="Loose teeth" value={e.loose_teeth} onChange={s("loose_teeth")} /></Cell>
        <Cell label="Beard:"><TriToggle label="Beard" value={e.beard} onChange={s("beard")} /></Cell>
        <Cell label="GCS:"><NumIn label="GCS" value={e.gcs} onChange={s("gcs")} min={3} max={15} /></Cell>
      </div>
    </>
  );
}

const DASI: [string, string][] = [
  ["self_care", "Take care of self (eat, dress, bathe, toilet)"], ["walk_indoors", "Walk indoors"], ["walk_blocks", "Walk 1–2 blocks on level ground"],
  ["climb_stairs", "Climb a flight of stairs / walk uphill"], ["run", "Run a short distance"], ["light_housework", "Light housework"],
  ["moderate_housework", "Moderate housework"], ["heavy_housework", "Heavy housework"], ["yardwork", "Yard work"], ["sexual_relations", "Sexual relations"],
  ["moderate_recreation", "Moderate recreation (dancing, doubles tennis)"], ["strenuous_sports", "Strenuous sports (swimming, football)"],
];

export function FunctionalSection({ data, set }: { data: PACData; set: Setter }) {
  const e = data.examination;
  const [showDasi, setShowDasi] = useState(Object.keys(e.dasi_answers ?? {}).length > 0);
  return (
    <>
      <SectionTab id="sec-fc">Functional capacity</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "1.4fr 1.2fr 1fr" }}>
        <Cell label="Climbs 2 flights without stopping:"><YNU label="Climbs two flights" value={e.climbs_two_flights} onChange={(v) => set("examination.climbs_two_flights", v)} /></Cell>
        <Cell label="Exertional chest pain / dyspnoea:"><TriToggle label="Exertional symptoms" value={e.exertional_symptoms} onChange={(v) => set("examination.exertional_symptoms", v)} /></Cell>
        <Cell label="Clinical Frailty Scale:">
          <select aria-label="Clinical Frailty Scale" value={e.clinical_frailty_scale ?? ""} onChange={(ev) => set("examination.clinical_frailty_scale", ev.target.value ? Number(ev.target.value) : null)}>
            <option value="">?</option>{[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </Cell>
      </div>
      <button type="button" className="mt-1 inline-flex min-h-9 items-center gap-1 text-sm font-medium text-teal-800" onClick={() => setShowDasi(!showDasi)} aria-expanded={showDasi}>
        {showDasi ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />} DASI questionnaire
      </button>
      {showDasi && (
        <div className="pac-grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
          {DASI.map(([k, l]) => <Cell key={k} label={l}><YNU label={l} value={e.dasi_answers?.[k] ?? "unknown"} onChange={(v) => set(`examination.dasi_answers.${k}`, v)} /></Cell>)}
        </div>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ Stage 5: investigations */
const UNITS: Record<string, string[]> = {
  hb: ["g/dL", "g/L"], wbc: ["10^9/L"], plt: ["10^9/L"], glucose: ["mmol/L", "mg/dL"], hba1c: ["%"], urea: ["mmol/L", "mg/dL BUN", "mg/dL urea"],
  creatinine: ["umol/L", "mg/dL"], na: ["mmol/L"], k: ["mmol/L"], ca: ["mmol/L", "mg/dL"], inr: ["ratio"], pt: ["s"], aptt: ["s"], alt: ["U/L"], ast: ["U/L"], tsh: ["mIU/L"],
};

function Lab({ data, set, k, label }: { data: PACData; set: Setter; k: string; label: string }) {
  const lv = data.investigations.labs[k] ?? { value: null, unit: null, verified: true };
  const units = UNITS[k];
  return (
    <span className="inline-flex min-w-0 flex-1 items-center gap-1">
      <span className="lbl">{label}:</span>
      <input type="number" step="any" aria-label={label} value={lv.value ?? ""} className="!w-[4.5rem]"
        onChange={(e) => set(`investigations.labs.${k}`, { ...lv, value: e.target.value === "" ? null : Number(e.target.value), unit: lv.unit ?? (units.length === 1 ? units[0] : null) })} />
      {units.length > 1 ? (
        <select aria-label={`${label} unit`} className={cn("!w-[5.5rem] text-xs", lv.value != null && !lv.unit && "!bg-amber-100")} value={lv.unit ?? ""} onChange={(e) => set(`investigations.labs.${k}`, { ...lv, unit: e.target.value || null })}>
          <option value="">unit?</option>{units.map((u) => <option key={u}>{u}</option>)}
        </select>
      ) : <span className="lbl text-[10px]">{units[0]}</span>}
    </span>
  );
}

export function InvestigationSection({ data, set }: { data: PACData; set: Setter }) {
  const i = data.investigations;
  const t = (k: "cxr" | "pft" | "ecg" | "echo" | "virology", l: string) => <TxtIn label={l} value={i[k]} onChange={(v) => set(`investigations.${k}`, v)} />;
  return (
    <>
      <SectionTab id="sec-inv">Investigation</SectionTab>
      <div className="pac-grid" style={{ gridTemplateColumns: "1.7fr 1.3fr 1fr" }}>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="hb" label="HB" /><Lab data={data} set={set} k="wbc" label="WBC" /><Lab data={data} set={set} k="plt" label="PLT" /></Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="tsh" label="TSH" /></Cell>
        <Cell label="CXR:">{t("cxr", "CXR")}</Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="glucose" label="BL.Sugar" /><Lab data={data} set={set} k="hba1c" label="HbA1c" /></Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="alt" label="ALT" /><Lab data={data} set={set} k="ast" label="AST" /></Cell>
        <Cell label="PFT:">{t("pft", "PFT")}</Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="urea" label="B.urea" /><Lab data={data} set={set} k="creatinine" label="S.cr" /></Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="na" label="NA" /><Lab data={data} set={set} k="k" label="K" /><Lab data={data} set={set} k="ca" label="ca" /></Cell>
        <Cell label="ECG:">{t("ecg", "ECG")}</Cell>
        <Cell className="flex-wrap"><Lab data={data} set={set} k="inr" label="INR" /><Lab data={data} set={set} k="pt" label="PT" /><Lab data={data} set={set} k="aptt" label="PTT" /></Cell>
        <Cell label="Virology:">{t("virology", "Virology")}</Cell>
        <Cell label="ECHO:">{t("echo", "Echo")}<span className="lbl">EF:</span><NumIn label="Ejection fraction" unit="%" value={i.ef_percent} onChange={(v) => set("investigations.ef_percent", v)} /></Cell>
      </div>
      <p className="mt-1 text-xs text-slate-500">Values without a unit, or outside a plausible range, are not used in any calculation until corrected.</p>
    </>
  );
}

/* ------------------------------------------------------------------ Final score (paper footer) */
export function FinalScoreSection({ data, set, provisionalAsa, confirmedAsa }: { data: PACData; set: Setter; provisionalAsa: string | null; confirmedAsa: string | null }) {
  const f = data.final;
  const m = data.examination.mallampati;
  const toggle = (v: string) => set("final.anesthesia_plan", f.anesthesia_plan.includes(v) ? f.anesthesia_plan.filter((x) => x !== v) : [...f.anesthesia_plan, v]);
  const asaN = (confirmedAsa ?? "").replace("E", "");
  return (
    <>
      <div className="mt-4 grid items-stretch gap-0" style={{ gridTemplateColumns: "160px 1fr" }}>
        <div className="pac-title flex items-center justify-center bg-slate-300 text-base font-bold">Final score</div>
        <div className="pac-grid ms-1" style={{ gridTemplateColumns: "1.2fr repeat(4, 1fr)" }}>
          <Cell label="Mallampati score:" />
          {["I", "II", "III", "IV"].map((r, i) => <Cell key={r} className={cn("justify-center font-semibold", m === i + 1 && "bg-black text-white")}>{r}</Cell>)}
          <Cell label="ASA class:"><span className="text-[10px] text-slate-500">{provisionalAsa ? `prov. ${provisionalAsa}` : ""}</span></Cell>
          {["I", "II", "III", "IV"].map((r, i) => <Cell key={r} className={cn("justify-center font-semibold", asaN === r && "bg-black text-white")}>{i + 1}</Cell>)}
        </div>
      </div>
      <div className="pac-grid mt-2" style={{ gridTemplateColumns: "1fr" }}>
        <Cell label="Anesthesia plan:" className="flex-wrap">
          {[["GA", "GA"], ["spinal", "Spinal"], ["epidural", "Epidural"], ["USNB", "USNB"], ["IV_sedation", "IV sedation"]].map(([v, l]) => (
            <label key={v} className="inline-flex min-h-8 items-center gap-1.5 pe-3"><input type="checkbox" className="h-5 w-5 accent-black" checked={f.anesthesia_plan.includes(v)} onChange={() => toggle(v)} />{l}</label>
          ))}
          {f.anesthesia_plan.includes("IV_sedation") && <><span className="lbl">, with</span><TxtIn label="IV sedation with" value={f.iv_sedation_with} onChange={(v) => set("final.iv_sedation_with", v)} /></>}
        </Cell>
        <Cell label="Risk factors:" className="flex-wrap">
          {f.risk_factors.map((r, i) => (
            <span key={i} className="inline-flex min-w-[150px] flex-1 items-center gap-1"><span className="lbl">{i + 1}.</span>
              <TxtIn label={`Risk factor ${i + 1}`} value={r} onChange={(v) => set("final.risk_factors", f.risk_factors.map((x, j) => (j === i ? v : x)))} /></span>
          ))}
        </Cell>
        <Cell label="Note:"><textarea aria-label="Note" rows={3} className="w-full resize-y border-none bg-transparent text-sm text-[#1e3a8a] focus:outline-teal-700" value={f.note} onChange={(e) => set("final.note", e.target.value)} /></Cell>
      </div>
    </>
  );
}

export function useTriLabel(t: Tri) {
  return t === "present" ? "+ve" : t === "absent" ? "−ve" : "?";
}
