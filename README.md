# Smart PAC

Clinical decision support for preoperative anaesthesia assessment. It digitises the hospital's paper
**Preoperative Anesthesia Chart (PAC)** and extends it with adaptive questions, risk calculators,
medication and antithrombotic checks, a provisional ASA suggestion, an optimisation board,
intraoperative and disposition planning, and a signed, versioned report.

> **PROTOTYPE, NOT CLINICALLY VALIDATED.** This is decision support, not clinical clearance, prescribing
> or ICU admission. No guideline source has been verified against current published wording, and every
> rule is marked *unreviewed*. Use synthetic patients only. Independent anaesthesiologist review,
> clinical safety testing and regulatory review (including applicable Iraqi healthcare and medical-device
> regulations) are required before any clinical use.

---

## 1. Quick start (development)

Requirements: Python 3.12+, Node 22, PostgreSQL 16.

```bash
# Database
createuser -P smartpac            # password: smartpac (dev only)
createdb -O smartpac smartpac
createdb -O smartpac smartpac_test

# Backend
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed      # demo users + 15 synthetic patients
.venv/bin/uvicorn app.main:app --port 8000

# Frontend (second terminal)
cd frontend
npm ci
echo 'NEXT_PUBLIC_API_BASE=http://localhost:8000' > .env.local
npm run build && npx next start -p 3000
```

Open http://localhost:3000. Demo accounts (development only; the seed refuses to run in production):

| Username | Role | Can |
|---|---|---|
| `anesth` | anesthesiologist | edit, decide, confirm ASA, **sign** |
| `resident` | resident | edit, decide, confirm ASA |
| `nurse` | nurse | edit data only |
| `admin` | admin | edit, audit log |

Password for all: `demo-password`.

### Docker Compose (local / hospital LAN)

```bash
SMARTPAC_SECRET_KEY=$(openssl rand -hex 32) POSTGRES_PASSWORD=$(openssl rand -hex 16) docker compose up --build
docker compose exec api python -m app.seed   # demo data only, never in production
```

`docker compose config` validates. The images have **not been built and run** in the development
environment (no Docker daemon was available there). Test them before you rely on them.

### Demo deploy on Render (synthetic data only)

`render.yaml` is a Render Blueprint: one free web service (`Dockerfile.render`: Next.js serves the
UI and proxies `/api/*` to FastAPI inside the same container) and one free PostgreSQL database.
In Render choose **New → Blueprint**, pick this repository and apply. On first start the container runs
migrations and seeds the demo users and synthetic patients (`SMARTPAC_SEED_DEMO=true`).
This deployment is reachable from the public internet: never enter real patient data in it.
Free services sleep when idle, and Render's free databases expire after a limited period.

## 2. Tests

```bash
cd backend && .venv/bin/pytest -q          # 75 tests: calculators, 15 synthetic cases, API acceptance
node e2e/smoke.cjs /tmp/shots              # browser end-to-end (needs API :8000 + web :3000, seeded)
```

The end-to-end test covers login, autosave, a difficult-airway alert raised and then cleared,
ASA confirmation, signing, the read-only lock after signing, the PDF, Arabic RTL, and the mobile
layout with the assistant as a bottom sheet.

## 3. Architecture

```
structured PAC data ──► deterministic engine (backend/app/clinical)
                          ├─ calculators.py   validated scores; unknown ≠ normal, partial = range
                          ├─ rules.py         alerts, adaptive questions, investigations, problems
                          ├─ medications.py   catalogue (generic/brand), antithrombotic timeline
                          ├─ asa.py           provisional ASA with supporting/missing factors
                          └─ perioperative.py intraoperative matrix, qualitative disposition
                       ──► clinician decisions (acknowledge/override/accept…, fingerprinted)
                       ──► signed report (immutable snapshot + SHA-256 + engine versions)
```

* **Backend:** FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, ReportLab (PDF).
* **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4, TanStack Query, React Hook Form + Zod.
* **The deterministic engine runs with no AI connectivity.** The LLM layer (spec §3, phase 5) is not
  built yet. The assistant panel says "AI assistant: not connected".
* **Stale-decision detection:** every alert, problem, investigation and medication plan has a
  fingerprint of its inputs. A clinician decision records the fingerprint it was made against. If the
  inputs change (for example the surgery date moves), the decision shows as *outdated – review again*,
  and signing is blocked until it is reviewed.
* **Immutability:** `signed_reports` and `audit_logs` are append-only, enforced by PostgreSQL triggers.
  Amendments create version *n+1* with `supersedes_id` and a required reason.
* **Production gate:** with `SMARTPAC_ENV=production`, unreviewed rules, calculators and draft
  medication intervals are suppressed and shown as *disabled (unreviewed)*.

### Deviations from the specification
| Spec | Deviation | Reason |
|---|---|---|
| shadcn/ui | Hand-written shadcn-style primitives in `frontend/src/components/ui` | The shadcn registry was unreachable from the build environment. They can be swapped for the CLI-generated components later. |
| pgvector evidence retrieval | Not implemented | Phase 5 (AI assistant) not started |
| PAC content as separate tables per entity | Stored as validated JSONB (`Assessment.data`, schema in `schemas_pac.py`); users, patients, assessments, decisions, reports and audit are relational | Faster iteration on the form; every write is validated by Pydantic |
| OCR | Not implemented | Optional in spec |

## 4. Implementation status

Legend: ✅ implemented and tested · 🟡 implemented, **unreviewed / draft** (disabled in production) · ⬜ placeholder / not started

| Area | Status | Notes |
|---|---|---|
| Auth, roles, session expiry, audit log | ✅ | JWT (60 min), bcrypt; server-side role checks |
| Patient CRUD, repeated assessments | ✅ | |
| Paper-form PAC (all sections of the hospital chart) | ✅ | Same layout and labels; `+ve / −ve / ?` tri-state |
| 10-stage workflow, autosave, resume, revision conflicts, unsaved warning | ✅ | |
| Rapid → comprehensive auto-expansion | ✅ | Rapid mode never suppresses questions |
| Unit conversion + plausibility checks (creatinine mg/dL ↔ µmol/L etc.) | ✅ | Values without a unit are not used |
| BMI, Cockcroft-Gault | ✅ | Arithmetic checked against the published formula |
| RCRI, STOP-Bang, Apfel, ARISCAT, DASI, CFS | 🟡 | Tested to spec definitions; **not yet clinically reviewed** |
| Gupta MICA, SORT, Caprini | ⬜ | Coefficients/licensing must be verified before entry |
| Adaptive questions (PCI, CABG, HF, valve, DM, COPD/asthma, CKD, airway, DAPT, LMWH, SGLT2, GLP-1…) | 🟡 | |
| Safety alerts (ACS, decompensated HF, severe AS, arrhythmia, hypoxaemia, electrolytes, sepsis, coagulopathy, airway, neuraxial timing) | 🟡 | Thresholds marked *Local policy* need local definition |
| Antithrombotic timeline (surgical and neuraxial, CrCl-dependent DOAC) | 🟡 | **Interval values are unverified drafts.** Refuses advice when required inputs are missing |
| Medication catalogue + brand aliases (incl. misspelt handwritten names) | 🟡 | Fuzzy matches stay *unverified* |
| Procedure catalogue (ESC risk, bleeding, RCRI, ARISCAT incision) | 🟡 | 26 starter procedures |
| Provisional ASA + confirm/override with reason | 🟡 | |
| Optimisation board, intraoperative matrix, disposition | 🟡 | Qualitative only; no numerical ICU probability |
| Signing, amendments, A4 PDF + one-page summary | ✅ | Consultation-letter drafts ⬜ |
| English / Arabic RTL | ✅ (starter) | Arabic strings need clinical-language review |
| AI assistant (LLM, RAG, prompt versioning) | ⬜ | Phase 5 |
| Encrypted storage/backups, retention/export policy | ⬜ | Deployment-level (phase 8) |

## 5. User guide (short)

1. **Patients → Register patient** opens a new PAC. *Use synthetic data only in development.*
2. Work through the 10 stages, or open **Full chart** to see the whole form like the paper chart.
   Everything autosaves. **Save & exit** returns to the dashboard, and the PAC reopens at the same stage.
3. The **right-hand assistant** shows Alerts, Questions, Investigations and Evidence. Answer questions in
   place. Alerts need *Acknowledge* or *Override* (overrides require a reason, which is audited).
4. **Stage 7:** check the score cards. A *possible range* means inputs are missing. Confirm the ASA
   class; a different class from the suggestion needs a reason.
5. **Stage 10:** review the findings and plan side by side, then **Review & sign**. Signing is
   blocked while critical alerts are unacknowledged or decisions are outdated. Signed reports are
   read-only; use *Reopen for amendment* to create a new version.

## 6. Maintenance

* **Adding or changing a rule:** edit `backend/app/clinical/rules.py`. Give it a `rule_id` and a
  source dict, and add a synthetic case or test. Set `reviewed=True` only after documented clinical
  sign-off. Bump `RULES_ENGINE_VERSION`; versions are stored in every signed report.
* **Verifying a source:** set `"verified": True` on the source dict after checking the current
  wording, section and class/level. Record who verified it and when in your governance log.
* **Medication intervals:** `DRAFT_INTERVALS` in `medications.py`. Set `verified: True` per drug only
  after checking against the current ESAIC/ESRA and ESC text.
* **Schema changes:** `alembic revision --autogenerate -m "..."`, then `alembic upgrade head`.
* **Production checklist:** `SMARTPAC_ENV=production`, a strong `SMARTPAC_SECRET_KEY`, TLS in front
  of both services, encrypted database volume and backups, no seed data, restricted CORS origins.

## 7. Synthetic test cases

`backend/app/synthetic.py` contains the 15 cases from spec §21 (healthy minor, controlled HTN/DM,
CABG/PAD on DAPT for URS, recent DES after ACS, unstable angina, apixaban + spinal, severe HF,
COPD + hypoxaemia, severe AS, septic laparotomy, CKD on dabigatran, obesity/OSA/difficult airway,
missing data, creatinine units, neuraxial conflict), each with expected outputs checked by
`tests/test_synthetic_cases.py`. No real patient identifiers are used anywhere.
