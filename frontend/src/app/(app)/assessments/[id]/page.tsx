"use client";
import { use, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import { AlertOctagon, ChevronLeft, ChevronRight, CloudOff, FileDown, FileText, Loader2, LogOut, PanelRightClose, PanelRightOpen, Save, Lock, Check, Printer } from "lucide-react";
import { api, ApiError, getUser, openPdf } from "@/lib/api";
import type { AssessmentFull, PACData } from "@/lib/types";
import { cn, fmtDateTime, label } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Dialog, Textarea } from "@/components/ui";
import { OverallBadge, UrgencyBadge } from "@/components/StatusBadges";
import { ExaminationSection, FinalScoreSection, FunctionalSection, HeaderSection, HistorySection, InvestigationSection, MedicalSection, MedicationEditor, PriorSection, SurgeryDetails, TitleBlock } from "@/components/pac/PacSheet";
import { AlertCard, ASACard, Assistant, DispositionCard, IntraopMatrix, InvestigationItem, MedicationPlans, OptimisationBoard, QuestionItem, ScoreCard } from "@/components/pac/Clinical";

const STAGES = [
  "Patient & surgery", "Medical history", "Medications", "Examination & airway", "Investigations",
  "Adaptive questions", "Risk assessment", "Optimisation & medication plan", "Intraop & disposition", "Final report & approval",
];

function setPath<T>(obj: T, path: string, value: unknown): T {
  const next = structuredClone(obj) as any;
  const keys = path.split(".");
  let cur = next;
  for (const k of keys.slice(0, -1)) {
    if (cur[k] == null || typeof cur[k] !== "object") cur[k] = {};
    cur = cur[k];
  }
  cur[keys[keys.length - 1]] = value;
  return next;
}

type SaveState = "saved" | "dirty" | "saving" | "error" | "conflict";

export default function AssessmentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const qc = useQueryClient();
  const [a, setA] = useState<AssessmentFull | null>(null);
  const [data, setData] = useState<PACData | null>(null);
  const [stage, setStage] = useState(1);
  const [fullChart, setFullChart] = useState(false);
  const [save, setSave] = useState<SaveState>("saved");
  const [err, setErr] = useState("");
  const [assistantOpen, setAssistantOpen] = useState(false);
  const editSeq = useRef(0);
  const savedSeq = useRef(0);
  const aRef = useRef<AssessmentFull | null>(null);
  const dataRef = useRef<PACData | null>(null);
  aRef.current = a;
  dataRef.current = data;

  const load = useCallback(async () => {
    const r = await api<AssessmentFull>(`/api/assessments/${id}`);
    setA(r);
    setData(r.data);
    setStage(r.current_stage || 1);
    setSave("saved");
  }, [id]);
  useEffect(() => { load().catch((e) => setErr(e.message)); }, [load]);

  const signed = a?.status === "signed";

  const doSave = useCallback(async (stageOverride?: number) => {
    const cur = aRef.current, d = dataRef.current;
    if (!cur || !d || cur.status === "signed") return;
    const seq = editSeq.current;
    setSave("saving");
    try {
      const r = await api<AssessmentFull>(`/api/assessments/${id}`, { method: "PUT", json: { data: d, revision: cur.revision, current_stage: stageOverride } });
      savedSeq.current = seq;
      setA(r);
      if (editSeq.current === seq) { setData(r.data); setSave("saved"); } else setSave("dirty");
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (e) {
      if (e instanceof ApiError && e.code === "revision_conflict") setSave("conflict");
      else { setSave("error"); setErr(e instanceof ApiError ? `${e.message}` : "Network error — changes kept locally, retrying on next edit"); }
    }
  }, [id, qc]);

  // Debounced autosave
  useEffect(() => {
    if (save !== "dirty") return;
    const t = setTimeout(() => doSave(), 1200);
    return () => clearTimeout(t);
  }, [save, data, doSave]);

  // Unsaved-change warning
  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => { if (save === "dirty" || save === "saving" || save === "error") { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [save]);

  const set = useCallback((path: string, value: unknown) => {
    if (aRef.current?.status === "signed") return;
    editSeq.current++;
    setData((d) => (d ? setPath(d, path, value) : d));
    setSave("dirty");
  }, []);

  const onAnswer = useCallback((qid: string, value: unknown) => {
    const d = dataRef.current;
    if (!d) return;
    if (qid.startsWith("last_dose_")) {
      const mid = qid.slice("last_dose_".length);
      set("history.medications", d.history.medications.map((m) => (m.id === mid ? { ...m, last_dose_at: value as string } : m)));
    } else if (qid === "surgery_urgency") set("surgery.urgency", value);
    else if (qid === "fc_two_flights") set("examination.climbs_two_flights", value ?? "unknown");
    else set(`answers.${qid}`, value);
  }, [set]);

  const flush = async () => { if (save === "dirty" || save === "error") await doSave(); };

  const onDecide = useCallback(async (target_type: string, target_id: string, action: string, reason?: string) => {
    await flush();
    const r = await api<AssessmentFull>(`/api/assessments/${id}/decisions`, { method: "POST", json: { target_type, target_id, action, reason } });
    setA(r);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, save]);

  const confirmAsa = async (asa: string, reason?: string) => {
    await flush();
    setA(await api<AssessmentFull>(`/api/assessments/${id}/asa`, { method: "POST", json: { asa, reason } }));
  };

  const go = (s: number) => {
    const n = Math.min(10, Math.max(1, s));
    setStage(n);
    setFullChart(false);
    if (!signed) doSave(n);
    window.scrollTo({ top: 0 });
  };

  if (err && !a) return <p className="p-6 text-red-700">{err}</p>;
  if (!a || !data) return <div className="flex items-center gap-2 p-6"><Loader2 className="h-4 w-4 animate-spin" />Loading assessment…</div>;
  const ev = a.evaluation;
  const crit = ev.alerts.filter((x) => x.severity === "critical" && (!x.decision || x.decision.stale));
  const antithrombotics = ev.medication_plans.map((p) => p.generic).filter(Boolean);
  const majors = Object.entries(data.medical.findings).filter(([, f]) => f.status === "present" && f.active).map(([k]) => label(k));

  return (
    <div className="flex min-h-[calc(100vh-5rem)]">
      <div className="min-w-0 flex-1">
        {/* Persistent patient summary */}
        <div className="no-print z-20 border-b md:sticky md:top-14 border-slate-200 bg-white/95 px-4 py-2 backdrop-blur dark:border-slate-800 dark:bg-slate-950/95">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <Link href={`/patients/${a.patient.id}`} className="font-semibold hover:underline">{a.patient.full_name}</Link>
            <span className="font-mono text-xs">{a.patient.hospital_number}</span>
            <span>{data.header.age_years ?? a.patient.age ?? "?"} y · {a.patient.sex ?? "?"} · BMI {ev.bmi ?? "?"}</span>
            <span className="truncate">{data.surgery.procedure || "procedure ?"}</span>
            <UrgencyBadge u={data.surgery.urgency} />
            <Badge tone={a.confirmed_asa ? "teal" : "unknown"}>ASA {a.confirmed_asa ?? `${ev.asa.suggested_display ?? "?"} (prov.)`}</Badge>
            <Badge tone={data.history.drug_allergy.status === "present" ? "critical" : data.history.drug_allergy.status === "absent" ? "unknown" : "warning"}>Allergy {data.history.drug_allergy.status === "present" ? data.history.allergy_list || "+ve" : data.history.drug_allergy.status === "absent" ? "−ve" : "unknown"}</Badge>
            {antithrombotics.length > 0 && <Badge tone="warning">Antithrombotics: {antithrombotics.join(", ")}</Badge>}
            {crit.length > 0 && <Badge tone="critical"><AlertOctagon className="h-3 w-3" />{crit.length} critical</Badge>}
            <OverallBadge s={ev.overall_status} />
            <span className="ms-auto flex items-center gap-2 text-xs">
              {signed ? <Badge tone="done"><Lock className="h-3 w-3" />Signed — read only</Badge>
                : save === "saved" ? <span className="flex items-center gap-1 text-green-700"><Check className="h-3 w-3" />Saved</span>
                : save === "saving" ? <span className="flex items-center gap-1"><Loader2 className="h-3 w-3 animate-spin" />Saving…</span>
                : save === "dirty" ? <span className="text-slate-500">Unsaved changes</span>
                : save === "conflict" ? <span className="text-red-700">Changed elsewhere — <button className="underline" onClick={load}>reload</button></span>
                : <span className="flex items-center gap-1 text-red-700"><CloudOff className="h-3 w-3" />{err}</span>}
            </span>
          </div>
          {(majors.length > 0 || ev.missing_essentials.length > 0) && (
            <div className="mt-1 flex flex-wrap gap-x-3 text-xs text-slate-600">
              {majors.length > 0 && <span><b>Conditions:</b> {majors.slice(0, 8).join(", ")}{majors.length > 8 && "…"}</span>}
              {ev.missing_essentials.length > 0 && <span className="text-amber-800"><b>Missing:</b> {ev.missing_essentials.join(", ")}</span>}
            </div>
          )}
          {/* Stepper */}
          <nav aria-label="Assessment stages" className="mt-2 flex gap-1 overflow-x-auto pb-1">
            {STAGES.map((s, i) => (
              <button key={s} onClick={() => go(i + 1)} aria-current={stage === i + 1 && !fullChart ? "step" : undefined}
                className={cn("flex h-10 shrink-0 items-center gap-1.5 rounded-lg border px-2.5 text-xs", stage === i + 1 && !fullChart ? "border-teal-700 bg-teal-700 text-white" : "border-slate-200 bg-white hover:border-teal-600 dark:bg-slate-900 dark:border-slate-700")}>
                <span className="font-semibold">{i + 1}</span><span className="hidden md:inline">{s}</span>
              </button>
            ))}
            <button onClick={() => setFullChart(true)} className={cn("flex h-10 shrink-0 items-center gap-1 rounded-lg border px-2.5 text-xs", fullChart ? "border-navy bg-[#0F172A] text-white" : "border-slate-300")}><FileText className="h-3.5 w-3.5" />Full chart</button>
          </nav>
        </div>

        {ev.expand_to_comprehensive && a.mode === "rapid" && (
          <div className="no-print mx-4 mt-3 rounded-lg border border-blue-200 bg-blue-50 p-2 text-xs text-blue-900">Expanded to comprehensive assessment because of significant disease, antithrombotics, abnormal findings or high-risk surgery. Rapid mode never suppresses required questions.</div>
        )}

        {/* Signed: all inputs locked. Stage 10 locks its own form so report/amend buttons stay usable. */}
        <fieldset disabled={signed && (fullChart || stage !== 10)} className="p-4">
          {fullChart ? (
            <div className="pac-sheet mx-auto max-w-5xl rounded-lg p-5">
              <TitleBlock patient={a.patient} />
              <HeaderSection data={data} set={set} patient={a.patient} />
              <HistorySection data={data} set={set} />
              <MedicalSection data={data} set={set} />
              <PriorSection data={data} set={set} />
              <ExaminationSection data={data} set={set} />
              <InvestigationSection data={data} set={set} />
              <FinalScoreSection data={data} set={set} provisionalAsa={ev.asa.suggested_display} confirmedAsa={a.confirmed_asa} />
              <div className="mt-3 flex justify-between border-t pt-2 text-sm"><span>Anesthetist: {a.status === "signed" ? getUser()?.full_name : "________________"}</span><span>Date: {fmtDateTime(new Date().toISOString())}</span></div>
              <div className="no-print mt-3 flex justify-end"><Button variant="outline" onClick={() => window.print()}><Printer className="h-4 w-4" />Print chart</Button></div>
            </div>
          ) : (
            <StageContent stage={stage} a={a} data={data} set={set} onAnswer={onAnswer} onDecide={onDecide} confirmAsa={confirmAsa} reload={load} flush={flush} />
          )}
        </fieldset>

        <div className="no-print sticky bottom-0 z-10 flex items-center gap-1 border-t sm:gap-2 border-slate-200 bg-white p-2 dark:border-slate-800 dark:bg-slate-950">
          <Button variant="outline" onClick={() => go(stage - 1)} disabled={stage === 1} aria-label="Previous stage"><ChevronLeft className="h-4 w-4" /><span className="hidden sm:inline">Previous</span></Button>
          <Button variant="secondary" onClick={() => doSave()} disabled={signed} aria-label="Save"><Save className="h-4 w-4" /><span className="hidden sm:inline">Save</span></Button>
          <Link href="/" onClick={(e) => { if (save !== "saved" && !confirm("Unsaved changes will be saved first. Continue?")) e.preventDefault(); else doSave(); }}>
            <Button variant="ghost" aria-label="Save and exit"><LogOut className="h-4 w-4" /><span className="hidden sm:inline">Save & exit</span></Button>
          </Link>
          <Button variant="ghost" className="ms-auto xl:hidden" onClick={() => setAssistantOpen(!assistantOpen)} aria-label="Toggle clinical assistant">{assistantOpen ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}<span className="hidden sm:inline">Assistant</span></Button>
          <Button className="xl:ms-auto" onClick={() => go(stage + 1)} disabled={stage === 10} aria-label="Next stage"><span className="hidden sm:inline">Next</span><ChevronRight className="h-4 w-4" /></Button>
        </div>
      </div>

      {/* Right clinical assistant panel */}
      {/* Desktop (xl+): sticky right column, always visible. Smaller screens: bottom sheet toggled from the footer. */}
      <aside className={cn("no-print shrink-0 flex-col border-s border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950",
        "xl:sticky xl:top-14 xl:z-auto xl:flex xl:h-[calc(100vh-3.5rem)] xl:w-[380px] xl:rounded-none xl:shadow-none",
        assistantOpen ? "fixed inset-x-0 bottom-0 z-40 flex h-[70vh] rounded-t-2xl shadow-2xl xl:inset-auto" : "hidden")}>
        <Assistant ev={ev} data={data} onAnswer={onAnswer} onDecide={onDecide} />
      </aside>
    </div>
  );
}

function StageContent({ stage, a, data, set, onAnswer, onDecide, confirmAsa, reload, flush }: {
  stage: number; a: AssessmentFull; data: PACData; set: (p: string, v: unknown) => void; onAnswer: (q: string, v: unknown) => void;
  onDecide: (t: string, id: string, act: string, r?: string) => Promise<void>; confirmAsa: (asa: string, r?: string) => Promise<void>; reload: () => Promise<void>; flush: () => Promise<void>;
}) {
  const ev = a.evaluation;
  const sheet = (children: React.ReactNode) => <div className="pac-sheet mx-auto max-w-5xl rounded-lg p-5">{children}</div>;
  const alertsFor = (ids: string[]) => ev.alerts.filter((x) => ids.some((p) => x.id.startsWith(p)));
  const inline = (ids: string[]) => { const l = alertsFor(ids); return l.length ? <div className="no-print mx-auto mt-3 max-w-5xl space-y-2">{l.map((x) => <AlertCard key={x.id} a={x} onDecide={onDecide} />)}</div> : null; };
  switch (stage) {
    case 1:
      return <>{sheet(<><TitleBlock patient={a.patient} /><HeaderSection data={data} set={set} patient={a.patient} /><SurgeryDetails data={data} set={set} /></>)}
        {ev.procedure && <Card className="mx-auto mt-3 max-w-5xl p-3 text-sm"><b>Procedure classification (not overall patient risk):</b> ESC surgical risk {ev.procedure.esc_risk} · bleeding risk {ev.procedure.bleeding_risk} · fluid shifts {ev.procedure.fluid_shift} · RCRI high-risk surgery {ev.procedure.rcri_high_risk ? "yes" : "no"} <Badge tone="warning">catalogue unreviewed</Badge></Card>}
        {inline(["scope-"])}</>;
    case 2:
      return <>{sheet(<><HistorySection data={data} set={set} showMeds={false} /><MedicalSection data={data} set={set} expand={a.mode === "comprehensive" || ev.expand_to_comprehensive} /><PriorSection data={data} set={set} /></>)}{inline(["acs-", "hf-", "as-", "sepsis"])}</>;
    case 3:
      return <>{sheet(<MedicationEditor data={data} set={set} />)}<div className="mx-auto mt-3 max-w-5xl"><MedicationPlans ev={ev} onDecide={onDecide} /></div>{inline(["dapt", "triple", "neuraxial-timing"])}</>;
    case 4:
      return <>{sheet(<><ExaminationSection data={data} set={set} /><FunctionalSection data={data} set={set} /></>)}{inline(["difficult-airway", "hypoxaemia", "hr-abnormal"])}</>;
    case 5:
      return <>{sheet(<InvestigationSection data={data} set={set} />)}
        <div className="mx-auto mt-3 max-w-5xl space-y-2">{ev.lab_problems.map((p) => <div key={p} className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-sm text-amber-900">{p}</div>)}
          <Card><CardHeader title="Suggested investigations" /><div className="space-y-2 p-3">{ev.investigations.length ? ev.investigations.map((i) => <InvestigationItem key={i.id} i={i} onDecide={onDecide} />) : <p className="text-sm text-slate-500">None suggested from recorded data.</p>}</div></Card></div></>;
    case 6:
      return <div className="mx-auto max-w-4xl space-y-2"><h2 className="text-lg font-semibold">Adaptive questions <span className="text-sm font-normal text-slate-500">(ordered: immediate safety → surgical timing → medications → score inputs → supplementary)</span></h2>
        {ev.questions.map((q) => <QuestionItem key={q.id} q={q} onAnswer={onAnswer} value={q.id.startsWith("last_dose_") ? data.history.medications.find((m) => `last_dose_${m.id}` === q.id)?.last_dose_at : data.answers[q.id]} />)}
        {ev.questions.length === 0 && <p className="text-slate-500">No additional questions triggered.</p>}</div>;
    case 7:
      return <div className="mx-auto max-w-6xl space-y-3">
        <p className="text-xs text-slate-500">Unknown inputs are never scored as normal: partial scores show the possible range. Disparate scores are not averaged into an overall risk.</p>
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{ev.scores.map((s) => <ScoreCard key={s.id} s={s} />)}</div>
        <ASACard ev={ev} confirmed={a.confirmed_asa} reason={a.confirmed_asa_reason} onConfirm={confirmAsa} /></div>;
    case 8:
      return <div className="mx-auto max-w-6xl space-y-3"><OptimisationBoard ev={ev} onDecide={onDecide} /><MedicationPlans ev={ev} onDecide={onDecide} /></div>;
    case 9:
      return <div className="mx-auto max-w-6xl space-y-3"><IntraopMatrix ev={ev} /><DispositionCard ev={ev} planned={data.final.planned_disposition} reason={data.final.disposition_reason} onChange={(p, r) => { set("final.planned_disposition", p); set("final.disposition_reason", r); }} /></div>;
    default:
      return <FinalStage a={a} data={data} set={set} reload={reload} flush={flush} confirmAsa={confirmAsa} onDecide={onDecide} />;
  }
}

function FinalStage({ a, data, set, reload, flush, confirmAsa, onDecide }: { a: AssessmentFull; data: PACData; set: (p: string, v: unknown) => void; reload: () => Promise<void>; flush: () => Promise<void>; confirmAsa: (asa: string, r?: string) => Promise<void>; onDecide: (t: string, id: string, act: string, r?: string) => Promise<void> }) {
  const ev = a.evaluation;
  const [open, setOpen] = useState(false);
  const [attest, setAttest] = useState(false);
  const [amend, setAmend] = useState("");
  const [err, setErr] = useState("");
  const [reports, setReports] = useState<any[]>([]);
  useEffect(() => { api<any[]>(`/api/assessments/${a.id}/reports`).then(setReports); }, [a.id, a.status]);
  const blockers = [
    !a.confirmed_asa && "ASA not confirmed",
    ...ev.alerts.filter((x) => x.severity === "critical" && x.requires_acknowledgement && (!x.decision || x.decision.stale)).map((x) => `Critical alert not acknowledged: ${x.title}`),
    ...[...ev.alerts, ...ev.problems].filter((x) => x.decision?.stale).map((x) => `Outdated decision: ${x.title}`),
  ].filter(Boolean) as string[];
  const user = getUser();
  return (
    <div className="space-y-3">
      <fieldset disabled={a.status === "signed"} className="pac-sheet mx-auto max-w-5xl rounded-lg p-5"><FinalScoreSection data={data} set={set} provisionalAsa={ev.asa.suggested_display} confirmedAsa={a.confirmed_asa} /></fieldset>
      <div className="mx-auto grid max-w-6xl gap-3 lg:grid-cols-2">
        <Card><CardHeader title="Structured findings" />
          <div className="space-y-1 p-4 text-sm">
            <div><b>Surgery:</b> {data.surgery.procedure} · {label(data.surgery.urgency)} · {fmtDateTime(data.surgery.scheduled_at)}</div>
            <div><b>Conditions:</b> {Object.entries(data.medical.findings).filter(([, f]) => f.status === "present").map(([k]) => label(k)).join(", ") || "none recorded positive"}</div>
            <div><b>Medications:</b> {data.history.medications.map((m) => m.generic || m.brand).join(", ") || "none"}</div>
            <div><b>Allergy:</b> {data.history.drug_allergy.status} {data.history.allergy_list}</div>
            <div><b>Exam:</b> PR {data.examination.pr_bpm ?? "?"}, BP {data.examination.bp_systolic ?? "?"}/{data.examination.bp_diastolic ?? "?"}, SpO2 {data.examination.spo2 ?? "?"}%, Mallampati {data.examination.mallampati ?? "?"}</div>
            <div><b>Functional capacity:</b> 2 flights {data.examination.climbs_two_flights}; CFS {data.examination.clinical_frailty_scale ?? "?"}</div>
            <div><b>Labs:</b> {Object.entries(data.investigations.labs).filter(([, v]) => v.value != null).map(([k, v]) => `${k} ${v.value} ${v.unit ?? "(no unit)"}`).join(", ") || "none"}</div>
            {ev.missing_essentials.length > 0 && <div className="text-amber-800"><b>Missing:</b> {ev.missing_essentials.join(", ")}</div>}
          </div>
        </Card>
        <Card><CardHeader title="Assessment & plan" />
          <div className="space-y-1 p-4 text-sm">
            <div><b>ASA:</b> {a.confirmed_asa ?? "not confirmed"} (provisional {ev.asa.suggested_display ?? "?"})</div>
            <div><b>Scores:</b> {ev.scores.filter((s) => s.status === "complete").map((s) => `${s.name} ${s.total}${s.category ? ` (${s.category})` : ""}`).join("; ") || "none complete"}</div>
            <div><b>Optimisation:</b> <OverallBadge s={ev.overall_status} /> {ev.problems.map((p) => p.title).join(", ")}</div>
            <div><b>Medication plan:</b> {ev.medication_plans.map((p) => `${p.generic}: ${label(p.status)}`).join("; ") || "—"}</div>
            <div><b>Disposition:</b> planned {data.final.planned_disposition ?? "not set"} · suggested {ev.disposition.suggested}</div>
            <div><b>Unresolved alerts:</b> {ev.alerts.filter((x) => !x.decision || x.decision.stale).length}</div>
          </div>
        </Card>
      </div>
      {!a.confirmed_asa && a.status !== "signed" && <div className="mx-auto max-w-6xl"><ASACard ev={ev} confirmed={a.confirmed_asa} reason={a.confirmed_asa_reason} onConfirm={confirmAsa} /></div>}
      {ev.alerts.filter((x) => x.severity === "critical" && (!x.decision || x.decision.stale)).length > 0 && (
        <div className="mx-auto max-w-6xl space-y-2">{ev.alerts.filter((x) => x.severity === "critical" && (!x.decision || x.decision.stale)).map((x) => <AlertCard key={x.id} a={x} onDecide={onDecide} />)}</div>
      )}
      <Card className="mx-auto max-w-6xl">
        <CardHeader title="Approval & reports" />
        <div className="flex flex-wrap items-center gap-2 p-4">
          <Button variant="outline" onClick={async () => { await flush(); await openPdf(`/api/assessments/${a.id}/preview.pdf`); }}><FileDown className="h-4 w-4" />Draft PDF</Button>
          {a.status !== "signed" ? (
            <Button onClick={() => setOpen(true)} disabled={user?.role !== "anesthesiologist"}><Lock className="h-4 w-4" />Review & sign</Button>
          ) : (
            <Button variant="outline" onClick={async () => { await api(`/api/assessments/${a.id}/amend`, { method: "POST" }); await reload(); }}>Reopen for amendment</Button>
          )}
          {user?.role !== "anesthesiologist" && <span className="text-xs text-slate-500">Only anaesthesiologists can sign.</span>}
        </div>
        {reports.length > 0 && (
          <ul className="divide-y border-t text-sm">{reports.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center gap-2 px-4 py-2">
              <Badge tone="done">v{r.version}</Badge><span>{fmtDateTime(r.signed_at)}</span>{r.amendment_reason && <span className="text-xs text-slate-500">Amendment: {r.amendment_reason}</span>}
              <span className="font-mono text-[10px] text-slate-400">sha256 {r.content_sha256.slice(0, 12)}…</span>
              <Button size="sm" variant="outline" className="ms-auto" onClick={() => openPdf(`/api/reports/${r.id}/pdf`)}>A4 PDF</Button>
              <Button size="sm" variant="outline" onClick={() => openPdf(`/api/reports/${r.id}/pdf?condensed=true`)}>One-page summary</Button>
            </li>))}
          </ul>
        )}
      </Card>
      <Dialog open={open} onClose={() => setOpen(false)} title="Clinician approval">
        {blockers.length > 0 ? (
          <div className="space-y-1 text-sm"><p className="font-medium text-red-700">Cannot sign yet:</p><ul className="list-disc ps-5">{blockers.map((b) => <li key={b}>{b}</li>)}</ul></div>
        ) : (
          <div className="space-y-3 text-sm">
            {reports.length > 0 && <label className="block">Amendment reason (required)<Textarea rows={2} value={amend} onChange={(e) => setAmend(e.target.value)} /></label>}
            <label className="flex items-start gap-2"><input type="checkbox" className="mt-1 h-5 w-5" checked={attest} onChange={(e) => setAttest(e.target.checked)} />
              <span>I have reviewed this assessment, the alerts and all proposed plans. I understand this is decision support, that it is not clinical clearance, and that signing does not replace clinical reassessment.</span></label>
          </div>
        )}
        {err && <p className="mt-2 text-sm text-red-700">{err}</p>}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
          {blockers.length === 0 && <Button disabled={!attest} onClick={async () => {
            try { await flush(); await api(`/api/assessments/${a.id}/sign`, { method: "POST", json: { attestation: attest, amendment_reason: amend || null } }); setOpen(false); await reload(); }
            catch (e) { setErr((e as Error).message); }
          }}>Sign report</Button>}
        </div>
      </Dialog>
    </div>
  );
}
