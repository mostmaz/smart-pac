"use client";
import { useState } from "react";
import { AlertOctagon, AlertTriangle, BookOpen, CheckCircle2, CircleDashed, ExternalLink, FlaskConical, HelpCircle, Info, MessageSquareText, ShieldAlert } from "lucide-react";
import type { Alert, AssessmentFull, Decision, Evaluation, Investigation, MedPlan, Problem, Question, Score, Source } from "@/lib/types";
import { cn, fmtDateTime, label } from "@/lib/utils";
import { Badge, Button, Card, CardHeader, Dialog, Input, Select, Textarea, type Tone } from "@/components/ui";

export type Decide = (target_type: string, target_id: string, action: string, reason?: string) => Promise<void>;
export type Answer = (qid: string, value: unknown) => void;

export function SourceLine({ s, reviewed }: { s: Source; reviewed?: boolean }) {
  return (
    <div className="mt-1 flex flex-wrap items-center gap-1 text-[11px] text-slate-500">
      <BookOpen className="h-3 w-3" aria-hidden />
      <span>{s.org}{s.year ? ` ${s.year}` : ""}{s.section ? ` · ${s.section}` : ""}</span>
      {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center text-teal-700 hover:underline">link<ExternalLink className="ms-0.5 h-3 w-3" /></a>}
      {!s.verified && <Badge tone="warning" className="py-0 text-[10px]">source not verified</Badge>}
      {reviewed === false && <Badge tone="unknown" className="py-0 text-[10px]">UNREVIEWED rule</Badge>}
    </div>
  );
}

function DecisionTag({ d }: { d?: Decision }) {
  if (!d) return null;
  if (d.stale) return <Badge tone="warning"><AlertTriangle className="h-3 w-3" />Decision outdated — review again</Badge>;
  return <Badge tone="done"><CheckCircle2 className="h-3 w-3" />{d.action}{d.reason ? `: ${d.reason}` : ""}</Badge>;
}

function DecideButtons({ onDecide, kind, id, actions }: { onDecide: Decide; kind: string; id: string; actions: { a: string; label: string; needsReason?: boolean; variant?: "outline" | "default" | "danger" }[] }) {
  const [pending, setPending] = useState<{ a: string; label: string } | null>(null);
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  return (
    <div className="mt-2 flex flex-wrap gap-1">
      {actions.map((x) => (
        <Button key={x.a} size="sm" variant={x.variant ?? "outline"} onClick={() => (x.needsReason ? setPending(x) : onDecide(kind, id, x.a))}>{x.label}</Button>
      ))}
      <Dialog open={!!pending} onClose={() => setPending(null)} title={`${pending?.label} — reason required`}>
        <Textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Clinical rationale (recorded in the audit trail)" aria-label="Reason" />
        {err && <p className="mt-1 text-sm text-red-700">{err}</p>}
        <div className="mt-3 flex justify-end gap-2">
          <Button variant="outline" onClick={() => setPending(null)}>Cancel</Button>
          <Button onClick={async () => {
            if (!reason.trim()) return setErr("Reason is required");
            try { await onDecide(kind, id, pending!.a, reason); setPending(null); setReason(""); setErr(""); } catch (e) { setErr((e as Error).message); }
          }}>Confirm</Button>
        </div>
      </Dialog>
    </div>
  );
}

const SEV: Record<string, { tone: Tone; Icon: typeof Info }> = { critical: { tone: "critical", Icon: AlertOctagon }, warning: { tone: "warning", Icon: AlertTriangle }, info: { tone: "info", Icon: Info } };

export function AlertCard({ a, onDecide }: { a: Alert; onDecide: Decide }) {
  const { tone, Icon } = SEV[a.severity];
  return (
    <div className={cn("rounded-lg border p-3", tone === "critical" ? "border-red-300 bg-red-50 dark:bg-red-950/40" : tone === "warning" ? "border-amber-300 bg-amber-50 dark:bg-amber-950/40" : "border-blue-200 bg-blue-50")}>
      <div className="flex items-start gap-2">
        <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", tone === "critical" ? "text-red-700" : "text-amber-700")} aria-hidden />
        <div className="min-w-0 flex-1 text-sm">
          <div className="font-semibold"><span className="sr-only">{a.severity}: </span>{a.title}</div>
          <div className="text-slate-700 dark:text-slate-300">{a.detail}</div>
          <div className="mt-1"><b>Action:</b> {a.action}</div>
          <SourceLine s={a.source} reviewed={a.reviewed} />
          <div className="mt-1"><DecisionTag d={a.decision} /></div>
          {(!a.decision || a.decision.stale) && a.requires_acknowledgement && (
            <DecideButtons onDecide={onDecide} kind="alert" id={a.id} actions={[{ a: "acknowledge", label: "Acknowledge" }, { a: "override", label: "Override", needsReason: true }]} />
          )}
        </div>
      </div>
    </div>
  );
}

export function QuestionItem({ q, onAnswer, value }: { q: Question; onAnswer: Answer; value: unknown }) {
  const v = (value ?? "") as string;
  let input: React.ReactNode;
  if (q.answer_type === "yes_no_unknown") {
    input = (
      <div className="flex gap-1" role="radiogroup" aria-label={q.text}>
        {["yes", "no", "unknown"].map((o) => <Button key={o} size="sm" role="radio" aria-checked={v === o} variant={v === o ? "default" : "outline"} onClick={() => onAnswer(q.id, o)}>{o}</Button>)}
      </div>
    );
  } else if (q.answer_type === "choice") {
    input = <Select value={v} onChange={(e) => onAnswer(q.id, e.target.value || null)} aria-label={q.text}><option value="">—</option>{q.choices.map((c) => <option key={c} value={c}>{label(c)}</option>)}</Select>;
  } else if (q.answer_type === "date") {
    input = <Input type="date" value={v} onChange={(e) => onAnswer(q.id, e.target.value || null)} aria-label={q.text} />;
  } else if (q.answer_type === "datetime") {
    input = <Input type="datetime-local" value={v ? v.slice(0, 16) : ""} onChange={(e) => onAnswer(q.id, e.target.value ? `${e.target.value}:00+03:00` : null)} aria-label={q.text} />;
  } else {
    input = <Input value={v} onChange={(e) => onAnswer(q.id, e.target.value)} aria-label={q.text} />;
  }
  return (
    <div className={cn("rounded-lg border p-3 text-sm", q.answered ? "border-slate-200 bg-white dark:bg-slate-900" : q.required ? "border-amber-300 bg-amber-50/60 dark:bg-amber-950/30" : "border-slate-200 bg-slate-50 dark:bg-slate-900")}>
      <div className="flex items-start gap-2">
        {q.answered ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-green-700" aria-label="answered" /> : <CircleDashed className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-label="unanswered" />}
        <div className="min-w-0 flex-1">
          <div className="font-medium">{q.text} {q.required && <span className="text-xs text-amber-800">(required)</span>}</div>
          <div className="text-xs text-slate-500">Because: {q.trigger} — {q.rationale}</div>
          {q.origin === "ai_suggestion" && <Badge tone="info">AI suggestion</Badge>}
          <div className="mt-2">{input}</div>
          <SourceLine s={q.source} reviewed={q.reviewed} />
        </div>
      </div>
    </div>
  );
}

const INV_TONE: Record<string, Tone> = { indicated: "warning", consider: "info", available: "done", repeat: "warning", not_routinely_indicated: "unknown" };

export function InvestigationItem({ i, onDecide }: { i: Investigation; onDecide: Decide }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2"><FlaskConical className="h-4 w-4 text-teal-700" aria-hidden /><b>{i.test}</b><Badge tone={INV_TONE[i.classification] ?? "unknown"}>{label(i.classification)}</Badge><span className="text-xs text-slate-500">{i.priority} · {i.timing}</span></div>
      <div className="mt-1">{i.reason}</div>
      <div className="text-xs text-slate-600">Would it change management? {i.changes_management}</div>
      <SourceLine s={i.source} reviewed={i.reviewed} />
      <div className="mt-1"><DecisionTag d={i.decision} /></div>
      {(!i.decision || i.decision.stale) && i.classification !== "not_routinely_indicated" && (
        <DecideButtons onDecide={onDecide} kind="investigation" id={i.id} actions={[{ a: "ordered", label: "Add to plan / ordered" }, { a: "available", label: "Already available" }, { a: "deferred", label: "Defer", needsReason: true }, { a: "not_indicated", label: "Not indicated", needsReason: true }]} />
      )}
    </div>
  );
}

export function Assistant({ ev, data, onAnswer, onDecide }: { ev: Evaluation; data: AssessmentFull["data"]; onAnswer: Answer; onDecide: Decide }) {
  const [tab, setTab] = useState<"questions" | "investigations" | "alerts" | "evidence">("alerts");
  const openQ = ev.questions.filter((q) => !q.answered).length;
  const tabs = [
    { k: "alerts", l: "Alerts", n: ev.alerts.length, icon: ShieldAlert },
    { k: "questions", l: "Questions", n: openQ, icon: MessageSquareText },
    { k: "investigations", l: "Investig.", n: ev.investigations.length, icon: FlaskConical },
    { k: "evidence", l: "Evidence", n: 0, icon: BookOpen },
  ] as const;
  const sources = Array.from(new Map([...ev.alerts, ...ev.questions, ...ev.investigations, ...ev.problems].map((x) => [x.source.title, x.source])).values());
  return (
    <div className="flex h-full flex-col">
      <div role="tablist" className="grid grid-cols-4 border-b border-slate-200 dark:border-slate-800">
        {tabs.map(({ k, l, n, icon: Icon }) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("flex h-12 flex-col items-center justify-center text-xs", tab === k ? "border-b-2 border-teal-700 font-semibold text-teal-800" : "text-slate-500")}>
            <span className="inline-flex items-center gap-1"><Icon className="h-4 w-4" />{n > 0 && <span className={cn("rounded-full px-1.5 text-[10px] text-white", k === "alerts" && ev.alerts.some((a) => a.severity === "critical") ? "bg-red-700" : "bg-slate-500")}>{n}</span>}</span>{l}
          </button>
        ))}
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {tab === "alerts" && (ev.alerts.length ? ev.alerts.map((a) => <AlertCard key={a.id} a={a} onDecide={onDecide} />) : <p className="text-sm text-slate-500">No alerts from recorded data. Unknown fields are not assumed normal.</p>)}
        {tab === "questions" && ev.questions.map((q) => <QuestionItem key={q.id} q={q} onAnswer={onAnswer} value={q.id.startsWith("last_dose_") ? data.history.medications.find((m) => `last_dose_${m.id}` === q.id)?.last_dose_at : data.answers[q.id]} />)}
        {tab === "investigations" && (ev.investigations.length ? ev.investigations.map((i) => <InvestigationItem key={i.id} i={i} onDecide={onDecide} />) : <p className="text-sm text-slate-500">No investigation suggestions. Routine testing is not suggested without an indication.</p>)}
        {tab === "evidence" && (
          <div className="space-y-2 text-sm">
            <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">No source in this build has been verified against the current published wording. Rules are labelled UNREVIEWED and are disabled in production mode.</p>
            {sources.map((s) => <div key={s.title} className="rounded-lg border p-2"><b>{s.org}</b> — {s.title} {s.year && `(${s.year})`}<SourceLine s={s} /></div>)}
          </div>
        )}
      </div>
      <p className="border-t border-slate-200 p-2 text-[10px] text-slate-500 dark:border-slate-800">AI assistant: not connected. All outputs here are deterministic rules; nothing changes patient data without your action.</p>
    </div>
  );
}

export function ScoreCard({ s }: { s: Score }) {
  const [open, setOpen] = useState(false);
  if (s.status === "not_applicable") {
    return <Card className="p-3 text-sm opacity-80"><b>{s.name}</b> <Badge tone="unknown">not applicable</Badge><div className="text-xs text-slate-500">{s.not_applicable_reason}</div></Card>;
  }
  const result = s.total != null ? String(s.total) : s.range_min != null ? `${s.range_min}–${s.range_max}` : "—";
  return (
    <Card className="p-3 text-sm">
      <div className="flex items-start justify-between gap-2">
        <div><b>{s.name}</b><div className="text-xs text-slate-500">{s.outcome} · {s.horizon}</div></div>
        <div className="text-end">
          <div className="text-xl font-semibold">{result}</div>
          {s.status === "partial" && <Badge tone="warning">possible range</Badge>}
          {s.status === "insufficient_data" && <Badge tone="unknown">insufficient data</Badge>}
          {s.status === "disabled_unreviewed" && <Badge tone="unknown">disabled (unreviewed)</Badge>}
        </div>
      </div>
      {s.category && <div className="mt-1">{s.category}</div>}
      {s.probability && <div className="text-xs">Probability: {s.probability}</div>}
      {s.missing.length > 0 && <div className="mt-1 text-xs text-amber-800"><HelpCircle className="me-1 inline h-3 w-3" />Missing: {s.missing.length > 4 ? `${s.missing.slice(0, 3).join(", ")} and ${s.missing.length - 3} more` : s.missing.join(", ")}</div>}
      {s.implications.map((i) => <div key={i} className="mt-1 text-xs text-blue-800">{i}</div>)}
      <button className="mt-1 min-h-8 text-xs font-medium text-teal-800" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Hide" : "Show"} components, limitations & references</button>
      {open && (
        <div className="mt-1 space-y-1 text-xs">
          <table className="w-full"><tbody>{s.components.map((c) => (
            <tr key={c.key} className="border-t"><td className="py-1">{c.label}</td><td>{c.value}</td><td className="text-end">{c.points == null ? <span className="text-amber-800">? ({c.min_points}–{c.max_points})</span> : c.points}</td></tr>
          ))}</tbody></table>
          {s.limitations.map((l) => <div key={l} className="text-slate-600">• {l}</div>)}
          {s.references.map((r) => <SourceLine key={r.title} s={r} reviewed={s.reviewed} />)}
        </div>
      )}
    </Card>
  );
}

export function ASACard({ ev, confirmed, reason, onConfirm }: { ev: Evaluation; confirmed: string | null; reason: string | null; onConfirm: (asa: string, reason?: string) => Promise<void> }) {
  const a = ev.asa;
  const [sel, setSel] = useState(confirmed ?? a.suggested_display ?? "");
  const [why, setWhy] = useState(reason ?? "");
  const [err, setErr] = useState("");
  const options = ["I", "II", "III", "IV", "V", "VI"].flatMap((c) => [c, c + "E"]);
  return (
    <Card>
      <CardHeader title="ASA physical status" action={confirmed ? <Badge tone="teal">Confirmed {confirmed}</Badge> : <Badge tone="warning">Not confirmed</Badge>} />
      <div className="space-y-2 p-4 text-sm">
        <div>Provisional suggestion: <b className="text-lg">{a.suggested_display ?? "insufficient data"}</b> {a.alternative && <span className="text-slate-500">(alternative: {a.alternative})</span>}</div>
        {a.definition && <div className="text-slate-600">{a.definition}</div>}
        {a.supporting.length > 0 && <ul className="list-disc ps-5 text-xs">{a.supporting.map((s) => <li key={s}>{s}</li>)}</ul>}
        {a.missing.length > 0 && <div className="text-xs text-amber-800">Missing: {a.missing.join(", ")}</div>}
        <p className="text-xs text-slate-500">{a.note}</p>
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-xs">Confirm class<Select value={sel} onChange={(e) => setSel(e.target.value)} className="w-28">{<option value="">—</option>}{options.map((o) => <option key={o}>{o}</option>)}</Select></label>
          {sel && sel !== a.suggested_display && <label className="min-w-48 flex-1 text-xs">Override reason (required)<Input value={why} onChange={(e) => setWhy(e.target.value)} /></label>}
          <Button onClick={async () => { try { setErr(""); await onConfirm(sel, why || undefined); } catch (e) { setErr((e as Error).message); } }} disabled={!sel}>Confirm ASA</Button>
        </div>
        {err && <p className="text-sm text-red-700">{err}</p>}
      </div>
    </Card>
  );
}

const OVERALL_TEXT: Record<string, [Tone, string]> = {
  unstable_urgent_specialist_review: ["critical", "Unstable / urgent specialist review"],
  optimisation_required: ["warning", "Optimisation required"],
  further_information_required: ["unknown", "Further information required"],
  no_major_unresolved_issue_identified: ["info", "No major unresolved issue identified (not a clearance)"],
};

export function OptimisationBoard({ ev, onDecide }: { ev: Evaluation; onDecide: Decide }) {
  const [tone, text] = OVERALL_TEXT[ev.overall_status] ?? ["unknown", ev.overall_status];
  return (
    <Card>
      <CardHeader title="Optimisation board" action={<Badge tone={tone}>{text}</Badge>} />
      <div className="grid gap-2 p-3 md:grid-cols-2">
        {ev.problems.length === 0 && <p className="text-sm text-slate-500">No problems generated from recorded data.</p>}
        {ev.problems.map((p: Problem) => (
          <div key={p.id} className="rounded-lg border border-slate-200 p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2"><b>{p.title}</b>{p.postpone_elective && <Badge tone="critical">consider postponing elective surgery</Badge>}</div>
            <div className="text-xs text-slate-600">{p.supporting.join("; ")}</div>
            <div className="mt-1">{p.significance}</div>
            <div className="mt-1"><b>Action:</b> {p.action}{p.consult && <> · <b>Consult:</b> {p.consult}</>} · <b>Timing:</b> {p.timing}</div>
            <SourceLine s={p.source} reviewed={p.reviewed} />
            <div className="mt-1"><DecisionTag d={p.decision} /></div>
            <DecideButtons onDecide={onDecide} kind="problem" id={p.id} actions={[{ a: "accept", label: "Pending assessment" }, { a: "ordered", label: "Ordered / in progress" }, { a: "resolved", label: "Resolved", needsReason: true }, { a: "deferred", label: "Defer", needsReason: true }]} />
          </div>
        ))}
      </div>
      <p className="px-3 pb-3 text-xs text-slate-500">A new result does not automatically resolve a problem; resolution requires a clinician decision.</p>
    </Card>
  );
}

export function MedicationPlans({ ev, onDecide }: { ev: Evaluation; onDecide: Decide }) {
  return (
    <Card>
      <CardHeader title="Medication plan" />
      <div className="space-y-3 p-3">
        {ev.medication_plans.map((p: MedPlan) => (
          <div key={p.medication_id} className="rounded-lg border border-slate-200 p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2"><b className="capitalize">{p.generic}</b><span className="text-xs text-slate-500">{p.class_label}</span>
              <Badge tone={p.status === "insufficient_data" ? "unknown" : p.status === "specialist_review" ? "critical" : "warning"}>{label(p.status)}</Badge></div>
            {p.missing.length > 0 && <div className="mt-1 text-amber-800"><HelpCircle className="me-1 inline h-4 w-4" />No timing advice until recorded: {p.missing.join("; ")}</div>}
            {p.timeline.length > 0 && (
              <ol className="relative mt-2 border-s-2 border-slate-300 ps-4">
                {p.timeline.map((t, i) => (
                  <li key={i} className="mb-2">
                    <span className={cn("absolute -start-[7px] mt-1.5 h-3 w-3 rounded-full", t.kind === "fact" ? "bg-slate-700" : t.kind === "draft" ? "bg-amber-500" : "bg-slate-300")} />
                    <div className="text-xs">{t.at ? fmtDateTime(t.at) : "—"}</div>
                    <div>{t.label} {t.kind === "draft" && <Badge tone="warning" className="text-[10px]">draft — verify</Badge>}</div>
                  </li>
                ))}
              </ol>
            )}
            {p.warnings.map((w) => <div key={w} className={cn("mt-1 text-xs", w.startsWith("UNSAFE") ? "font-semibold text-red-700" : "text-slate-700")}>• {w}</div>)}
            {p.sources.map((s) => <SourceLine key={s.title} s={s} reviewed={p.verified_intervals} />)}
            <div className="mt-1"><DecisionTag d={p.decision} /></div>
            <DecideButtons onDecide={onDecide} kind="medication_plan" id={p.medication_id} actions={[{ a: "accept", label: "Approve plan" }, { a: "modify", label: "Modify", needsReason: true }]} />
          </div>
        ))}
        {ev.medication_notes.map((n) => (
          <div key={n.medication_id} className="rounded-lg border border-slate-200 p-2 text-sm"><b className="capitalize">{n.generic}</b>: {n.note} {n.kind === "unresolved" ? <Badge tone="warning">verify</Badge> : <Badge tone="unknown">unreviewed</Badge>}</div>
        ))}
        {ev.medication_plans.length + ev.medication_notes.length === 0 && <p className="text-sm text-slate-500">No medications recorded.</p>}
      </div>
    </Card>
  );
}

export function IntraopMatrix({ ev }: { ev: Evaluation }) {
  return (
    <Card>
      <CardHeader title="Intraoperative risk & preparation" />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="bg-slate-50 text-xs dark:bg-slate-800"><tr>{["Complication", "Patient/surgery factors", "Preventive considerations", "Monitoring", "Equipment/preparation", "Level"].map((h) => <th key={h} className="px-3 py-2 text-start">{h}</th>)}</tr></thead>
          <tbody>{ev.intraoperative.map((r) => (
            <tr key={r.risk} className="border-t align-top"><td className="px-3 py-2 font-medium">{r.risk}</td><td className="px-3 py-2 text-xs">{r.factors.join(", ")}</td><td className="px-3 py-2 text-xs">{r.considerations.join("; ")}</td><td className="px-3 py-2 text-xs">{r.monitoring.join("; ")}</td><td className="px-3 py-2 text-xs">{r.preparation.join("; ")}</td><td className="px-3 py-2 text-xs text-slate-500">{r.level}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="p-3 text-xs text-slate-500">No autonomous dosing or anaesthetic technique selection.</p>
    </Card>
  );
}

const DESTS = [["routine_pacu", "Routine PACU"], ["extended_pacu", "Extended PACU"], ["ward", "Standard ward"], ["monitored_ward", "Monitored ward"], ["hdu", "HDU"], ["icu", "ICU"]];

export function DispositionCard({ ev, planned, reason, onChange }: { ev: Evaluation; planned: string | null; reason: string; onChange: (planned: string | null, reason: string) => void }) {
  const d = ev.disposition;
  return (
    <Card>
      <CardHeader title="Postoperative disposition & critical care" action={<Badge tone={["HDU", "ICU"].includes(d.suggested) ? "warning" : "info"}>Suggested: {d.suggested}</Badge>} />
      <div className="grid gap-4 p-4 text-sm md:grid-cols-2">
        <div>
          <div className="font-medium">Reasons</div>
          <ul className="list-disc ps-5">{d.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <div className="mt-2">Critical-care likelihood: <b>{d.critical_care_likelihood}</b> · Expected organ support: <b>{d.expected_organ_support}</b></div>
          {d.bed_request_consideration && <Badge tone="warning" className="mt-1">Consider ICU/HDU consult and bed reservation</Badge>}
          {d.uncertainty.length > 0 && <div className="mt-1 text-xs text-amber-800">Uncertain because missing: {d.uncertainty.join(", ")}</div>}
          <div className="mt-2 font-medium">Escalation / reassessment criteria</div>
          <ul className="list-disc ps-5 text-xs">{d.escalation_criteria.map((r) => <li key={r}>{r}</li>)}</ul>
          <p className="mt-2 text-xs text-slate-500">{d.note}</p>
        </div>
        <div>
          <div className="font-medium">Clinician plan (planned admission)</div>
          <div role="radiogroup" aria-label="Planned destination" className="mt-1 grid grid-cols-2 gap-1">
            {DESTS.map(([v, l]) => <Button key={v} size="sm" role="radio" aria-checked={planned === v} variant={planned === v ? "default" : "outline"} onClick={() => onChange(planned === v ? null : v, reason)}>{l}</Button>)}
          </div>
          <label className="mt-2 block text-xs">Rationale<Textarea rows={3} value={reason} onChange={(e) => onChange(planned, e.target.value)} /></label>
        </div>
      </div>
    </Card>
  );
}
