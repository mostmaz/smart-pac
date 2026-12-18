// End-to-end smoke test. Requires backend on :8000 (seeded) and frontend on :3000.
// Run: node e2e/smoke.cjs [screenshotDir]
const { chromium, devices } = require("playwright");
const out = process.argv[2] || "e2e-shots";
const fs = require("fs");
fs.mkdirSync(out, { recursive: true });
const ok = (c, m) => { if (!c) { throw new Error("FAIL: " + m); } console.log("ok -", m); };

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1440, height: 950 } });
  const errors = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.goto("http://localhost:3000/login");
  await p.fill("input[autocomplete=username]", "anesth");
  await p.fill("input[type=password]", "demo-password");
  await p.click('button:has-text("Sign in")');
  await p.waitForSelector("text=Assessments");
  // Fresh synthetic patient + assessment for each run, copying the healthy-minor seed case.
  const API = "http://localhost:8000";
  const tok = (await (await fetch(`${API}/api/auth/login`, { method: "POST", body: new URLSearchParams({ username: "anesth", password: "demo-password" }) })).json()).access_token;
  const H = { Authorization: `Bearer ${tok}`, "Content-Type": "application/json" };
  const dash = await (await fetch(`${API}/api/dashboard`, { headers: H })).json();
  const src = dash.rows.find((r) => r.patient.full_name === "SYN Healthy Minor");
  const srcData = (await (await fetch(`${API}/api/assessments/${src.id}`, { headers: H })).json()).data;
  // earlier runs may have edited the source case: reset the fields this test exercises
  srcData.examination.mallampati = 1; srcData.examination.mouth_opening_cm = null; delete srcData.answers.airway_plan_documented;
  const pt = await (await fetch(`${API}/api/patients`, { method: "POST", headers: H, body: JSON.stringify({ hospital_number: `E2E-${Date.now()}`, full_name: "SYN E2E Patient", sex: "F", date_of_birth: "1994-03-02" }) })).json();
  let as = await (await fetch(`${API}/api/assessments`, { method: "POST", headers: H, body: JSON.stringify({ patient_id: pt.id }) })).json();
  as = await (await fetch(`${API}/api/assessments/${as.id}`, { method: "PUT", headers: H, body: JSON.stringify({ data: srcData, revision: as.revision }) })).json();
  await p.goto(`http://localhost:3000/assessments/${as.id}`);
  await p.waitForSelector('nav[aria-label="Assessment stages"]');
  await p.waitForSelector("text=Preoperative anesthesia chart");

  // Stage 1: edit weight -> autosave
  const w = p.getByLabel("Weight", { exact: true });
  await w.fill("64");
  await p.waitForSelector("text=Saved", { timeout: 8000 });
  ok(true, "autosave after editing weight");

  // Stage 4: airway
  await p.click('nav[aria-label="Assessment stages"] button:has-text("4")');
  await p.getByRole("button", { name: "IV", exact: true }).click();
  await p.getByLabel("Mouth opening").fill("2.5");
  await p.waitForSelector("text=Saved", { timeout: 8000 });
  await p.waitForSelector("text=Predictors of difficult airway");
  ok(true, "Mallampati IV + mouth opening 2.5 cm raises difficult-airway alert");
  await p.screenshot({ path: `${out}/airway-alert.png` });

  // Answer the airway-plan adaptive question in the assistant
  await p.getByRole("tab", { name: /Questions/ }).click();
  const q = p.locator("div.rounded-lg", { hasText: "Airway plan documented" }).first();
  await q.getByRole("radio", { name: "yes" }).click();
  await p.waitForSelector("text=Predictors of difficult airway", { state: "detached", timeout: 8000 }).catch(() => {});
  ok(!(await p.locator("text=Predictors of difficult airway").count()), "documenting an airway plan clears the alert");

  // Stage 7: confirm ASA
  await p.click('nav[aria-label="Assessment stages"] button:has-text("7")');
  await p.click('button:has-text("Confirm ASA")');
  await p.waitForSelector("text=Confirmed I");
  ok(true, "ASA confirmed");

  // Stage 10: sign
  await p.click('nav[aria-label="Assessment stages"] button:has-text("10")');
  await p.click('button:has-text("Review & sign")');
  await p.check('input[type=checkbox] >> nth=-1');
  await p.click('button:has-text("Sign report")');
  await p.waitForSelector("text=Signed — read only");
  ok(true, "report signed; assessment read-only");
  await p.screenshot({ path: `${out}/signed.png`, fullPage: true });
  ok((await p.getByLabel("Weight", { exact: true }).count()) === 0 || (await p.locator("fieldset[disabled]").count()) === 1, "form disabled after signing");

  // PDF
  const [popup] = await Promise.all([p.waitForEvent("popup"), p.click('button:has-text("A4 PDF")')]);
  ok(!!popup, "PDF opened");

  // Mobile + RTL
  const m = await b.newPage({ ...devices["iPhone 13"] });
  await m.goto("http://localhost:3000/login");
  await m.fill("input[autocomplete=username]", "anesth");
  await m.fill("input[type=password]", "demo-password");
  await m.click('button:has-text("Sign in")');
  await m.waitForSelector('h1:has-text("Dashboard")');
  await m.click('button[aria-label="Language"]');
  await m.waitForTimeout(400);
  ok((await m.evaluate(() => document.documentElement.dir)) === "rtl", "Arabic switches layout to RTL");
  await m.screenshot({ path: `${out}/mobile-rtl.png` });
  await m.click('button[aria-label="Language"]');

  // mobile assessment view: single-column chart, assistant as a bottom sheet
  await m.goto("http://localhost:3000/");
  await m.click('a:has-text("SYN CABG PAD URS")');
  await m.waitForSelector('nav[aria-label="Assessment stages"]');
  await m.click('nav[aria-label="Assessment stages"] button:has-text("2")');
  await m.waitForTimeout(500);
  await m.screenshot({ path: `${out}/mobile-pac.png` });
  await m.click('button[aria-label="Toggle clinical assistant"]');
  await m.waitForTimeout(300);
  ok(await m.locator('[role=tablist]').isVisible(), "mobile assistant opens as a bottom sheet");
  await m.screenshot({ path: `${out}/mobile-assistant.png` });

  ok(errors.length === 0, "no page errors " + errors.join("; "));
  await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
