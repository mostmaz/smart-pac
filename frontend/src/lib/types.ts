export type Tri = "present" | "absent" | "unknown";
export interface Finding { status: Tri; severity?: string | null; control?: string | null; details: string; active: boolean }
export interface Medication { id: string; generic: string; brand: string; drug_class: string; dose: string; route: string; frequency: string; indication: string; duration: string; last_dose_at: string | null; verified: boolean }
export interface LabValue { value: number | null; unit: string | null; taken_at?: string | null; verified: boolean }

export interface PACData {
  schema_version: 1;
  header: { age_years: number | null; weight_kg: number | null; height_cm: number | null };
  surgery: { surgeon: string; specialty: string; procedure: string; procedure_code: string | null; indication: string; scheduled_at: string | null; timezone: string; urgency: string | null; expected_duration_min: number | null; expected_blood_loss_ml: number | null; position: string; anticipated_anesthesia: string[] };
  history: { previous_operations: { procedure: string; year: number | null; anesthesia: string; complications: string }[]; medications: Medication[]; drug_allergy: Finding; allergy_list: string };
  medical: { findings: Record<string, Finding>; others: string };
  prior: Record<string, Finding>;
  examination: Record<string, any>;
  investigations: { labs: Record<string, LabValue>; virology: string; cxr: string; pft: string; ecg: string; echo: string; ef_percent: number | null; planned: unknown[] };
  final: { anesthesia_plan: string[]; iv_sedation_with: string; risk_factors: string[]; note: string; planned_disposition: string | null; disposition_reason: string };
  answers: Record<string, any>;
}

export interface Source { org: string; title: string; year?: number; section?: string; url?: string; journal?: string; verified: boolean }
export interface Decision { id: string; action: string; reason: string | null; stale?: boolean; created_at: string }
export interface Alert { id: string; severity: "critical" | "warning" | "info"; title: string; detail: string; action: string; supporting: string[]; source: Source; rule_id: string; reviewed: boolean; requires_acknowledgement: boolean; fingerprint: string; decision?: Decision }
export interface Question { id: string; trigger: string; text: string; rationale: string; answer_type: string; choices: string[]; priority: number; required: boolean; source: Source; rule_id: string; reviewed: boolean; origin: string; answered: boolean; answer: any }
export interface Investigation { id: string; test: string; classification: string; reason: string; changes_management: string; timing: string; priority: string; source: Source; rule_id: string; reviewed: boolean; decision?: Decision }
export interface Problem { id: string; title: string; supporting: string[]; significance: string; action: string; consult: string | null; timing: string; postpone_elective: boolean; source: Source; reviewed: boolean; decision?: Decision }
export interface Score { id: string; name: string; version: string; outcome: string; horizon: string; status: string; components: { key: string; label: string; value: string; points: number | null; min_points: number; max_points: number }[]; total: number | null; range_min: number | null; range_max: number | null; category: string | null; probability: string | null; missing: string[]; limitations: string[]; implications: string[]; not_applicable_reason: string | null; references: Source[]; reviewed: boolean }
export interface MedPlan { medication_id: string; generic: string | null; drug_class: string; class_label: string; status: string; missing: string[]; warnings: string[]; timeline: { label: string; at: string | null; kind: string }[]; sources: Source[]; verified_intervals: boolean; decision?: Decision }
export interface Evaluation {
  engine_versions: Record<string, string | number>; production_mode: boolean; suppressed_unreviewed: number; bmi: number | null; procedure: any;
  scores: Score[]; alerts: Alert[]; questions: Question[]; investigations: Investigation[]; problems: Problem[];
  medication_plans: MedPlan[]; medication_notes: { medication_id: string; generic: string; note: string; kind: string }[];
  asa: { suggested: string | null; suggested_display: string | null; alternative: string | null; definition: string | null; supporting: string[]; missing: string[]; status: string; note: string; emergency_modifier: boolean };
  intraoperative: { risk: string; factors: string[]; considerations: string[]; monitoring: string[]; preparation: string[]; level: string }[];
  disposition: { suggested: string; reasons: string[]; critical_care_likelihood: string; expected_organ_support: string; bed_request_consideration: boolean; uncertainty: string[]; escalation_criteria: string[]; note: string };
  overall_status: string; unresolved_critical: number; required_questions_open: number; missing_essentials: string[]; lab_problems: string[]; expand_to_comprehensive: boolean; disclaimer: string;
}
export interface Patient { id: string; hospital_number: string; full_name: string; date_of_birth: string | null; sex: "F" | "M" | null; age: number | null; synthetic: boolean }
export interface AssessmentFull {
  id: string; patient_id: string; status: string; mode: string; current_stage: number; revision: number; confirmed_asa: string | null; confirmed_asa_reason: string | null;
  patient: Patient; data: PACData; evaluation: Evaluation; decisions: Decision[];
}
export interface Row {
  id: string; patient: Patient; status: string; procedure: string; surgeon: string; specialty: string; scheduled_at: string | null; urgency: string | null;
  confirmed_asa: string | null; provisional_asa: string | null; overall_status: string; unresolved_critical: number; open_questions: number; pending_investigations: number;
  optimisation_items: number; suggested_disposition: string; planned_disposition: string | null; updated_at: string; medication_deadlines: { generic: string; timeline: { label: string; at: string }[] }[];
}
