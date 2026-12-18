"""A4 PDF report laid out like the paper PAC: boxed title, gray section tabs, grid tables."""
from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import settings

GRAY = colors.HexColor("#D1D5DB")
TEAL = colors.HexColor("#0F766E")
NAVY = colors.HexColor("#0F172A")

ss = getSampleStyleSheet()
P = ParagraphStyle("p", parent=ss["Normal"], fontName="Helvetica", fontSize=8, leading=10)
PB = ParagraphStyle("pb", parent=P, fontName="Helvetica-Bold")
TITLE = ParagraphStyle("t", parent=P, fontSize=13, leading=16, fontName="Helvetica-Bold", textColor=NAVY)
SMALL = ParagraphStyle("s", parent=P, fontSize=6.5, leading=8, textColor=colors.HexColor("#475569"))


def _p(t, st=P):
    return Paragraph(str(t if t not in (None, "") else "&nbsp;").replace("\n", "<br/>"), st)


def _tab(title: str):
    t = Table([[_p(title, PB)]], colWidths=[40 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GRAY), ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def _grid(rows, widths):
    t = Table([[_p(c) if not hasattr(c, "wrap") else c for c in r] for r in rows], colWidths=widths)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


TRI = {"present": "+ve", "absent": "-ve", "unknown": "?"}


def _f(data, key):
    f = data.get("medical", {}).get("findings", {}).get(key)
    if not f:
        return "?"
    s = TRI.get(f.get("status"), "?")
    return s + (f" ({f['details']})" if f.get("details") else "")


def _lab(data, key):
    lv = data.get("investigations", {}).get("labs", {}).get(key)
    if not lv or lv.get("value") is None:
        return ""
    return f"{lv['value']:g} {lv.get('unit') or ''}".strip()


def render_pdf(snap: dict, report_meta: dict | None, condensed: bool = False) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=10 * mm, bottomMargin=12 * mm,
                            title="Preoperative anesthesia chart (PAC)")
    W = A4[0] - 24 * mm
    d = snap["data"]
    ev = snap["evaluation"]
    pt = snap["patient"]
    h, s, hist, pr, ex, inv, fin = d["header"], d["surgery"], d["history"], d["prior"], d["examination"], d["investigations"], d["final"]
    story = []

    status = "SIGNED REPORT v%s" % report_meta["version"] if report_meta else "DRAFT - NOT SIGNED"
    title = Table([[_p("Preoperative anesthesia chart (PAC)", TITLE), _p(f"<b>{settings.hospital_name}</b><br/>{status}", P)]], colWidths=[W * 0.62, W * 0.38])
    title.setStyle(TableStyle([("BOX", (0, 0), (0, 0), 1.2, colors.black), ("ALIGN", (1, 0), (1, 0), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story += [title, Spacer(1, 3 * mm)]
    if pt.get("synthetic"):
        story.append(_p("<font color='#B91C1C'><b>SYNTHETIC TEST PATIENT - NOT A REAL PERSON</b></font>"))

    story.append(_grid([
        [f"<b>Name:</b> {pt['full_name']}", f"<b>Age:</b> {h.get('age_years') or pt.get('age') or ''}", f"<b>Gender:</b> {pt.get('sex') or ''}",
         f"<b>Weight:</b> {h.get('weight_kg') or ''} kg", f"<b>Height:</b> {h.get('height_cm') or ''} cm"],
        [f"<b>Hosp. no:</b> {pt['hospital_number']}", f"<b>BMI:</b> {ev.get('bmi') or ''}", f"<b>Urgency:</b> {s.get('urgency') or ''}",
         f"<b>Date:</b> {(s.get('scheduled_at') or '')[:16].replace('T', ' ')}", f"<b>Duration:</b> {s.get('expected_duration_min') or ''} min"],
        [f"<b>Surgeon:</b> {s.get('surgeon')}", _p(f"<b>Procedure:</b> {s.get('procedure')}"), "", f"<b>Specialty:</b> {s.get('specialty')}", ""],
    ], [W * 0.3, W * 0.14, W * 0.16, W * 0.2, W * 0.2]))

    # History
    ops = hist.get("previous_operations", [])
    meds = hist.get("medications", [])
    n = max(3, len(ops), (len(meds) + 1) // 2)
    rows = [["<b>Previous surgery</b>", "<b>Medications</b>", "", "<b>Drug allergy</b>"]]
    for i in range(n):
        o = ops[i] if i < len(ops) else None
        m1 = meds[i] if i < len(meds) else None
        m2 = meds[i + n] if i + n < len(meds) else None
        fm = lambda m: f"{i + 1 if m is m1 else i + n + 1}. {m.get('generic') or m.get('brand')} {m.get('dose', '')} {m.get('frequency', '')}" if m else ""
        rows.append([f"{i + 1}. {o['procedure']} {o.get('year') or ''}" if o else f"{i + 1}.", fm(m1), fm(m2),
                     (TRI.get(hist['drug_allergy']['status']) + " " + hist.get("allergy_list", "")) if i == 0 else ""])
    story += [Spacer(1, 2 * mm), _tab("History"), _grid(rows, [W * 0.3, W * 0.25, W * 0.25, W * 0.2])]

    # Medical
    story += [Spacer(1, 2 * mm), _tab("Medical"), _grid([
        [f"Hypertension: {_f(d, 'hypertension')}", f"DM: {_f(d, 'diabetes')}", f"Respiratory: {_f(d, 'respiratory')}"],
        [f"Arrhythmia: {_f(d, 'arrhythmia')}", f"CNS: {_f(d, 'cns')}", f"Asthma: {_f(d, 'asthma')}"],
        [f"Cardiac: {_f(d, 'cardiac')}", f"Thyroid: {_f(d, 'thyroid')}", f"Smoking: {_f(d, 'smoking')}"],
        [f"Cardiac cath: {_f(d, 'cardiac_cath')}", f"Blood diseases: {_f(d, 'blood_diseases')}", f"Alcohol: {_f(d, 'alcohol')}"],
        [f"Musculoskeletal: {_f(d, 'musculoskeletal')}", f"GUT: {_f(d, 'gut')}", f"Pregnancy: {_f(d, 'pregnancy')}"],
        [_p("Others: " + "; ".join(f"{k.replace('_', ' ')} {TRI[v['status']]}" for k, v in d["medical"]["findings"].items()
                                  if v.get("status") == "present" and k not in ("hypertension", "diabetes", "respiratory", "arrhythmia", "cns", "asthma", "cardiac", "thyroid", "smoking", "cardiac_cath", "blood_diseases", "alcohol", "musculoskeletal", "gut", "pregnancy")) + (" " + d["medical"].get("others", ""))), "", ""],
    ], [W / 3] * 3)]

    story += [Spacer(1, 2 * mm), _tab("Prior"), _grid([[
        f"Previous GA: {TRI[pr['previous_ga']['status']]}", f"Previous regional block: {TRI[pr['previous_regional_block']['status']]}",
        f"ICU admission: {TRI[pr['icu_admission']['status']]}", f"Delay recovery: {TRI[pr['delayed_recovery']['status']]}",
        f"Difficult intubation: {TRI[pr['difficult_intubation']['status']]}"]], [W / 5] * 5)]

    bp = f"{ex.get('bp_systolic') or ''} / {ex.get('bp_diastolic') or ''} mmHg"
    story += [Spacer(1, 2 * mm), _tab("Examination"), _grid([
        [f"PR: {ex.get('pr_bpm') or ''}", f"Cardiac exam: {ex.get('cardiac_exam')}", f"Denture: {TRI[ex['denture']]}"],
        [f"BP: {bp}", f"Chest exam: {ex.get('chest_exam')}", f"Neck movement: {ex.get('neck_movement') or ''}"],
        [f"SpO2: {ex.get('spo2') or ''}%   Temp: {ex.get('temp_c') or ''}", f"Basal crackles: {TRI[ex['basal_crackles']]}", f"Mouth opening: {ex.get('mouth_opening_cm') or ''} cm"],
        [f"Two flights of stairs: {ex.get('climbs_two_flights')}", f"CFS: {ex.get('clinical_frailty_scale') or ''}", f"Others: {ex.get('others')}"],
    ], [W / 3] * 3)]

    story += [Spacer(1, 2 * mm), _tab("Investigation"), _grid([
        [f"HB: {_lab(d, 'hb')}  WBC: {_lab(d, 'wbc')}  PLT: {_lab(d, 'plt')}", f"TSH: {_lab(d, 'tsh')}", f"CXR: {inv.get('cxr')}"],
        [f"Bl. sugar: {_lab(d, 'glucose')}  HbA1c: {_lab(d, 'hba1c')}", f"ALT: {_lab(d, 'alt')}  AST: {_lab(d, 'ast')}", f"PFT: {inv.get('pft')}"],
        [f"B.urea: {_lab(d, 'urea')}  S.cr: {_lab(d, 'creatinine')}", f"Na: {_lab(d, 'na')}  K: {_lab(d, 'k')}  Ca: {_lab(d, 'ca')}", f"ECG: {inv.get('ecg')}"],
        [f"INR: {_lab(d, 'inr')}  PT: {_lab(d, 'pt')}  PTT: {_lab(d, 'aptt')}", f"Virology: {inv.get('virology')}", f"ECHO: {inv.get('echo')}  EF: {inv.get('ef_percent') or ''}"],
    ], [W / 3] * 3)]

    asa = ev["asa"]
    story += [Spacer(1, 2 * mm), _tab("Final score"), _grid([
        [f"<b>Mallampati score:</b> {ex.get('mallampati') or 'not recorded'}",
         f"<b>ASA class (confirmed):</b> {snap.get('confirmed_asa') or 'NOT CONFIRMED'}  (provisional: {asa.get('suggested_display') or 'insufficient data'})"
         + (f"<br/>Override reason: {snap.get('confirmed_asa_reason')}" if snap.get('confirmed_asa_reason') else "")],
        [f"<b>Anesthesia plan:</b> {', '.join(fin.get('anesthesia_plan') or []) or 'not selected'}" + (f" (IV sedation with {fin['iv_sedation_with']})" if fin.get('iv_sedation_with') else ""),
         "<b>Risk factors:</b> " + "; ".join(f"{i + 1}. {r}" for i, r in enumerate(fin.get("risk_factors", [])) if r)],
        [_p(f"<b>Note:</b> {fin.get('note')}"), f"<b>Planned disposition:</b> {fin.get('planned_disposition') or 'not set'} {fin.get('disposition_reason', '')}<br/>Suggested: {ev['disposition']['suggested']}"],
    ], [W / 2] * 2)]

    if not condensed:
        # Scores
        sc_rows = [["<b>Score</b>", "<b>Status</b>", "<b>Result</b>", "<b>Missing inputs</b>"]]
        for sc in ev["scores"]:
            if sc["status"] == "not_applicable":
                continue
            res = sc["total"] if sc["total"] is not None else (f"range {sc['range_min']:g}-{sc['range_max']:g}" if sc["range_min"] is not None else "-")
            sc_rows.append([sc["name"], sc["status"] + ("" if sc["reviewed"] else " (unreviewed)"), f"{res} {sc.get('category') or ''} {sc.get('probability') or ''}", ", ".join(sc["missing"])])
        story += [Spacer(1, 3 * mm), _tab("Risk scores"), _grid(sc_rows, [W * 0.28, W * 0.18, W * 0.27, W * 0.27])]

        al = [["<b>Alert</b>", "<b>Action</b>", "<b>Clinician decision</b>"]]
        for a in ev["alerts"]:
            dec = a.get("decision")
            al.append([f"[{a['severity'].upper()}] {a['title']}: {a['detail']}", a["action"],
                       f"{dec['action']}: {dec.get('reason') or ''}" + (" (STALE)" if dec and dec.get("stale") else "") if dec else "none"])
        if len(al) > 1:
            story += [Spacer(1, 3 * mm), KeepTogether([_tab("Alerts"), _grid(al, [W * 0.45, W * 0.3, W * 0.25])])]

        pb = [["<b>Problem</b>", "<b>Action / consult</b>", "<b>Timing</b>"]]
        for p in ev["problems"]:
            pb.append([p["title"] + ": " + "; ".join(p["supporting"]), f"{p['action']} {('- ' + p['consult']) if p.get('consult') else ''}", p["timing"]])
        if len(pb) > 1:
            story += [Spacer(1, 3 * mm), _tab("Optimisation"), _grid(pb, [W * 0.45, W * 0.35, W * 0.2])]

        mp = [["<b>Medication</b>", "<b>Timeline (draft - verify)</b>", "<b>Warnings / missing</b>"]]
        for p in ev["medication_plans"]:
            mp.append([p["class_label"] + ": " + (p["generic"] or ""), "<br/>".join(f"{t['label']}: {(t['at'] or '')[:16]}" for t in p["timeline"]),
                       "<br/>".join(p["warnings"] + [f"Missing: {m}" for m in p["missing"]])])
        if len(mp) > 1:
            story += [Spacer(1, 3 * mm), _tab("Antithrombotics"), _grid(mp, [W * 0.22, W * 0.4, W * 0.38])]

        inv_rows = [["<b>Investigation</b>", "<b>Classification</b>", "<b>Reason</b>"]]
        for i in ev["investigations"]:
            inv_rows.append([i["test"], i["classification"].replace("_", " "), i["reason"]])
        if len(inv_rows) > 1:
            story += [Spacer(1, 3 * mm), _tab("Investigations plan"), _grid(inv_rows, [W * 0.3, W * 0.2, W * 0.5])]

        io_rows = [["<b>Intraoperative concern</b>", "<b>Monitoring / preparation</b>"]]
        for r in ev["intraoperative"]:
            io_rows.append([f"{r['risk']} ({', '.join(r['factors'])})", "; ".join(r["monitoring"] + r["preparation"])])
        story += [Spacer(1, 3 * mm), _tab("Intraoperative"), _grid(io_rows, [W * 0.45, W * 0.55])]
        story += [Spacer(1, 2 * mm), _p("<b>Disposition rationale:</b> " + "; ".join(ev["disposition"]["reasons"]) + ". " + ev["disposition"]["note"])]
        if ev["missing_essentials"]:
            story.append(_p("<b>Outstanding / missing:</b> " + ", ".join(ev["missing_essentials"])))

    sig = Table([[_p(f"<b>Anesthetist:</b> {snap['signed_by']['full_name'] if report_meta else ''}"),
                  _p(f"<b>Signed:</b> {report_meta['signed_at'][:16] if report_meta else 'not signed'}")]], colWidths=[W * 0.6, W * 0.4])
    sig.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("LINEBEFORE", (1, 0), (1, 0), 0.8, colors.black)]))
    story += [Spacer(1, 3 * mm), sig, Spacer(1, 2 * mm)]
    foot = ("Decision support output; not clinical clearance. Signing does not replace clinical reassessment. "
            "Unreviewed rules and draft medication intervals are labelled and must be verified against current guidelines. ")
    if report_meta:
        foot += f"Report v{report_meta['version']} SHA-256 {report_meta['content_sha256'][:16]}... Engine {report_meta['engine_versions'].get('engine')}."
        if report_meta.get("amendment_reason"):
            foot += f" Amendment: {report_meta['amendment_reason']}"
    story.append(_p(foot, SMALL))
    doc.build(story)
    return buf.getvalue()
