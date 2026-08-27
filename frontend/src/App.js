import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import { jsPDF } from "jspdf";
import { ArrowLeft, ArrowRight, Check, CircleHelp, ClipboardCheck, Cloud, ExternalLink, FileText, LockKeyhole, RotateCcw, ShieldCheck, Sparkles, Upload, UserRound, WalletCards } from "lucide-react";
import { SignatureCanvas } from "@/components/SignatureCanvas";
import { ReadAloudButton } from "@/components/ReadAloudButton";
import { VoiceInput } from "@/components/VoiceInput";
import { GoogleSignIn, useAuthBootstrap } from "@/components/GoogleSignIn";
import { SmartInsights } from "@/components/SmartInsights";
import { downloadSummary, buildSummaryPdf } from "@/utils/pdfSummary";
import "@/App.css";

axios.defaults.withCredentials = true;
const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const DRAFT_KEY = "lendswift-demo-draft-v1";
const steps = ["Loan details", "About you", "Contact", "Work & income", "Additional person", "Documents", "Signature", "Review"];
const blank = { loanType: "", loanAmount: "", loanPurpose: "", fullName: "", dob: "", pan: "", aadhaar: "", email: "", phone: "", address: "", pin: "", employment: "", company: "", monthlyIncome: "", monthlyExpenses: "", hasAdditional: "", additionalName: "", additionalPhone: "", documents: [], signature: "", consent: false };
const money = (value) => value ? `₹${Number(value).toLocaleString("en-IN")}` : "₹0";
const demoControl = (value) => value === "timeout" ? "timeout" : value === "failure" ? "failure" : value === "already" ? "already" : "success";
const CONSENT_TEXTS = {
  en: "I understand this is a simulated demo. No real application, credit check, or decision will be made.",
  hi: "मैं समझता हूँ कि यह एक सिम्युलेटेड डेमो है। कोई असली आवेदन, क्रेडिट जाँच, या निर्णय नहीं किया जाएगा।",
};

function App() {
  const [data, setData] = useState(blank);
  const [step, setStep] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState(null);
  const [verification, setVerification] = useState({ pan: "idle", aadhaar: "idle" });
  const [demoMode, setDemoMode] = useState("success");
  const [hasDraft, setHasDraft] = useState(false);
  const [user, setUser] = useState(null);
  const [narrationLang, setNarrationLang] = useState("en");

  const bootstrapChecking = useAuthBootstrap((profile) => {
    setUser(profile);
    setData((current) => ({
      ...current,
      fullName: current.fullName || profile.name || "",
      email: current.email || profile.email || "",
    }));
    setNotice("Signed in — your name and email are prefilled");
  });

  useEffect(() => { try { const saved = JSON.parse(localStorage.getItem(DRAFT_KEY)); setHasDraft(Boolean(saved?.data)); } catch { localStorage.removeItem(DRAFT_KEY); } }, []);
  useEffect(() => { if (data.loanType || data.fullName) localStorage.setItem(DRAFT_KEY, JSON.stringify({ version: 1, data, step, savedAt: Date.now() })); }, [data, step]);
  const update = (key, value) => setData((current) => ({ ...current, [key]: value }));
  const appendField = (key) => (text) => setData((current) => ({ ...current, [key]: (current[key] ? current[key] + " " : "") + text }));
  const affordability = useMemo(() => Math.max(0, Number(data.monthlyIncome || 0) - Number(data.monthlyExpenses || 0)), [data.monthlyIncome, data.monthlyExpenses]);
  const conditional = data.loanType === "business" || Number(data.loanAmount) >= 1500000;
  const visibleSteps = conditional ? steps : steps.filter((_, index) => index !== 4);
  const actualIndex = visibleSteps.indexOf(steps[step] || steps[0]);

  const loadSample = () => { setData({ ...blank, loanType: "personal", loanAmount: "750000", loanPurpose: "Home renovation", fullName: user?.name || "Aarav Mehta", dob: "1993-08-14", pan: "ABCDE1234F", aadhaar: "123456789012", email: user?.email || "aarav@example.com", phone: "9876543210", address: "42 Green Park, Bengaluru", pin: "560001", employment: "salaried", company: "Northstar Labs", monthlyIncome: "125000", monthlyExpenses: "42000", hasAdditional: "no", documents: ["pan-card.pdf"], signature: user?.name || "Aarav Mehta", consent: true }); setNotice("Sample data loaded — synthetic values only"); setStep(1); };
  const recoverDraft = () => { try { const saved = JSON.parse(localStorage.getItem(DRAFT_KEY)); if (!saved || saved.version !== 1 || Date.now() - saved.savedAt > 1000 * 60 * 60 * 24 * 15) throw new Error(); setData({ ...blank, ...saved.data }); setStep(saved.step || 0); setHasDraft(false); setNotice("Draft restored safely"); } catch { localStorage.removeItem(DRAFT_KEY); setError("This draft is missing, stale, or incompatible. We started a fresh application."); setHasDraft(false); } };
  const clearDraft = () => { localStorage.removeItem(DRAFT_KEY); setData(blank); setStep(0); setReceipt(null); setNotice("Fresh application started"); setHasDraft(false); };

  const validate = () => {
    setError("");
    if (step === 0 && (!data.loanType || Number(data.loanAmount) < 50000)) return "Choose a loan type and amount of at least ₹50,000.";
    if (step === 1 && (!data.fullName || !data.pan || data.pan.length !== 10 || !data.aadhaar || data.aadhaar.length !== 12)) return "Enter your name, a 10-character demo PAN, and 12-digit demo Aadhaar.";
    if (step === 2 && (!data.email || !data.phone || data.phone.length !== 10 || !data.address || !data.pin || data.pin.length !== 6)) return "Enter a valid email, 10-digit phone number, address, and 6-digit PIN.";
    if (step === 3 && (!data.employment || !data.monthlyIncome || !data.monthlyExpenses)) return "Add your employment type, monthly income, and expenses.";
    if (step === 4 && conditional && (!data.hasAdditional || (data.hasAdditional === "yes" && (!data.additionalName || !data.additionalPhone)))) return "Choose whether to add a co-applicant or guarantor, then complete their details if needed.";
    if (step === 5 && !data.documents.length) return "Upload at least one synthetic demo document.";
    if (step === 6 && !data.signature) return "Add your signature before continuing.";
    if (step === 7 && !data.consent) return "Accept the demo consent to submit.";
    return "";
  };
  const next = () => { const issue = validate(); if (issue) { setError(issue); return; } setNotice("Saved just now"); if (!conditional && step === 3) setStep(5); else if (step < 7) setStep(step + 1); };
  const back = () => { setError(""); if (!conditional && step === 5) setStep(3); else if (step > 0) setStep(step - 1); };
  const verify = async (kind) => { setVerification((v) => ({ ...v, [kind]: "loading" })); try { await axios.post(`${API}/mock/verify`, { kind, value: data[kind], demo_outcome: demoControl(demoMode) }); setVerification((v) => ({ ...v, [kind]: demoMode === "already" ? "already" : "success" })); } catch (e) { setVerification((v) => ({ ...v, [kind]: "failure" })); setError(e.response?.data?.detail || "Demo verification failed. Please retry."); } };

  const submit = async () => {
    if (validate()) return;
    setBusy(true);
    try {
      const signaturePayload = typeof data.signature === "string" && data.signature.startsWith("data:image") ? data.signature : "";
      const response = await axios.post(`${API}/applications`, {
        loan_type: data.loanType, loan_amount: Number(data.loanAmount), applicant_name: data.fullName, email: data.email,
        monthly_income: Number(data.monthlyIncome), affordability, signature_data_url: signaturePayload,
        data: { ...data, signature: signaturePayload ? "[uploaded]" : data.signature },
      });
      const finalReceipt = { ...response.data };
      // Generate PDF and upload for shareable link
      try {
        const pdfBlob = buildSummaryPdf(data, response.data, affordability).output("blob");
        const form = new FormData();
        form.append("file", pdfBlob, `${response.data.reference}.pdf`);
        const pdfResponse = await axios.post(`${API}/receipts/${response.data.reference}/pdf`, form, { headers: { "Content-Type": "multipart/form-data" } });
        finalReceipt.pdf_url = pdfResponse.data.pdf_url;
      } catch {
        // Non-blocking — receipt still works without shareable link
      }
      setReceipt(finalReceipt);
      localStorage.removeItem(DRAFT_KEY);
    } catch {
      setError("The simulated submission could not be saved. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  if (bootstrapChecking) return <div className="app-shell"><div style={{ padding: 60, textAlign: "center", color: "#667892" }}>Loading…</div></div>;
  if (receipt) return <Receipt receipt={receipt} data={data} onRestart={clearDraft} />;

  return <div className="app-shell">
    <div className="demo-banner"><Sparkles size={15} /> DEMO / SIMULATION — NOT FOR REAL LOAN APPLICATIONS <span>All information stays synthetic and browser-local until simulated submission.</span></div>
    <header className="topbar">
      <div className="brand"><span className="brand-mark"><WalletCards size={18} /></span><span>Lend<span>Swift</span></span></div>
      <div className="top-actions">
        <span className="save-status"><Cloud size={15} /> Autosaved</span>
        <GoogleSignIn user={user} onUser={setUser} onLogout={() => setUser(null)} />
        <button className="ghost-btn" onClick={clearDraft} data-testid="start-over-button"><RotateCcw size={15} /> Start over</button>
      </div>
    </header>
    <main className="page">
      <section className="intro">
        <div>
          <p className="eyebrow">A calmer way to explore borrowing</p>
          <h1>Your loan story,<br /><em>step by step.</em></h1>
          <p className="intro-copy">A guided estimate for your next move. Clear steps, clear numbers, and no surprises.</p>
          <button className="sample-btn" onClick={loadSample} data-testid="load-sample-data-button"><Sparkles size={15} /> Load sample data</button>
        </div>
        <div className="trust-note"><ShieldCheck size={22} /><div><strong>Private by design</strong><span>Use only synthetic demo details. This is not a credit decision.</span></div></div>
      </section>
      {hasDraft && <div className="draft-alert"><div><strong>We found an unfinished application</strong><span>Drafts expire after 15 days and stay on this browser.</span></div><div className="alert-actions"><button onClick={recoverDraft} className="primary-small" data-testid="restore-draft-button">Restore draft</button><button onClick={clearDraft} className="text-btn" data-testid="discard-draft-button">Discard</button></div></div>}
      <div className="wizard-layout">
        <aside className="stepper">
          <div className="stepper-title">Your application <span>{actualIndex + 1} / {visibleSteps.length}</span></div>
          {visibleSteps.map((label, index) => <div className={`step-item ${index === actualIndex ? "active" : ""} ${index < actualIndex ? "done" : ""}`} key={label}><span className="step-number">{index < actualIndex ? <Check size={14} /> : index + 1}</span><span>{label}</span></div>)}
          <div className="help-panel"><CircleHelp size={18} /><strong>Need a hand?</strong><span>Everything here is simulated. You can go back and edit any answer.</span></div>
        </aside>
        <section className="form-panel">
          <div className="panel-heading"><div><p className="section-count">STEP {actualIndex + 1} OF {visibleSteps.length}</p><h2>{steps[step]}</h2></div><span className="saved-chip"><Check size={13} /> Saved</span></div>
          {error && <div className="error-box" role="alert" data-testid="form-error">{error}</div>}
          <StepContent step={step} data={data} update={update} appendField={appendField} conditional={conditional} verification={verification} verify={verify} demoMode={demoMode} setDemoMode={setDemoMode} setError={setError} />
          {step === 7 && <Review data={data} update={update} affordability={affordability} onEdit={(index) => setStep(index)} narrationLang={narrationLang} setNarrationLang={setNarrationLang} />}
          {step !== 7 && <div className="panel-divider" />}
          <div className="form-actions">
            <button className="back-btn" onClick={back} disabled={step === 0} data-testid="wizard-back-button"><ArrowLeft size={17} /> Back</button>
            {step === 7 ? <button className="next-btn" onClick={submit} disabled={busy} data-testid="submit-application-button">{busy ? "Saving simulation…" : "Submit simulation"} <Check size={17} /></button> : <button className="next-btn" onClick={next} data-testid="wizard-next-button">Continue <ArrowRight size={17} /></button>}
          </div>
        </section>
      </div>
    </main>
  </div>;
}

function Field({ label, value, onChange, type = "text", placeholder, testid, maxLength, voice }) {
  return <>
    <label className="field">
      <span>
        {label}
        {voice && <VoiceInput onTranscript={voice.onTranscript} language={voice.language} testid={voice.testid} label="Speak" />}
      </span>
      <input data-testid={testid} type={type} value={value || ""} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} maxLength={maxLength} />
    </label>
    {testid === "signature-input" && <SignatureCanvas value={value} onChange={onChange} onClear={() => onChange("")} />}
  </>;
}

function StepContent({ step, data, update, appendField, conditional, verification, verify, demoMode, setDemoMode, setError }) {
  if (step === 0) return <>
    <p className="lead">Start with the kind of borrowing you’re exploring and a comfortable amount.</p>
    <div className="loan-grid">{[["personal", "Personal", "For life’s meaningful moments", UserRound], ["home", "Home", "For a place to call yours", LockKeyhole], ["business", "Business", "For your next chapter", Sparkles]].map(([id, title, sub, Icon]) => <button className={`loan-card ${data.loanType === id ? "selected" : ""}`} key={id} onClick={() => update("loanType", id)} data-testid={`loan-type-${id}`}><span className="loan-icon"><Icon size={20} /></span><span><strong>{title}</strong><small>{sub}</small></span>{data.loanType === id && <Check className="selected-check" size={17} />}</button>)}</div>
    <div className="amount-row">
      <Field label="How much would you like?" value={data.loanAmount} onChange={(v) => update("loanAmount", v.replace(/\D/g, ""))} type="number" placeholder="750000" testid="loan-amount-input" />
      <div className="amount-hint"><span>Indicative range</span><strong>₹50,000 – ₹50,00,000</strong><small>Final terms are not calculated in this demo.</small></div>
    </div>
    <Field label="Purpose of loan (optional)" value={data.loanPurpose} onChange={(v) => update("loanPurpose", v)} placeholder="Renovating the kitchen…" testid="loan-purpose-input" maxLength={200} voice={{ onTranscript: appendField("loanPurpose"), testid: "voice-purpose-button" }} />
  </>;
  if (step === 1) return <>
    <p className="lead">Tell us who we’re helping — synthetic details are perfect here.</p>
    <div className="field-grid">
      <Field label="Full name" value={data.fullName} onChange={(v) => update("fullName", v)} placeholder="Aarav Mehta" testid="full-name-input" maxLength={80} />
      <Field label="Date of birth" value={data.dob} onChange={(v) => update("dob", v)} type="date" testid="date-of-birth-input" />
      <Field label="PAN number" value={data.pan} onChange={(v) => update("pan", v.toUpperCase())} placeholder="ABCDE1234F" testid="pan-input" maxLength={10} />
      <Field label="Aadhaar number" value={data.aadhaar} onChange={(v) => update("aadhaar", v.replace(/\D/g, ""))} placeholder="1234 5678 9012" testid="aadhaar-input" maxLength={12} />
    </div>
    <VerifyRow label="PAN verification" status={verification.pan} onVerify={() => verify("pan")} testid="pan-verify-button" />
  </>;
  if (step === 2) return <>
    <p className="lead">Where can we reach you? We’ll only use these details for this simulation.</p>
    <div className="field-grid">
      <Field label="Email address" value={data.email} onChange={(v) => update("email", v)} type="email" placeholder="you@example.com" testid="email-input" />
      <Field label="Mobile number" value={data.phone} onChange={(v) => update("phone", v.replace(/\D/g, ""))} type="tel" placeholder="9876543210" testid="phone-input" maxLength={10} />
      <Field label="Current address" value={data.address} onChange={(v) => update("address", v)} placeholder="42 Green Park, Bengaluru" testid="address-input" voice={{ onTranscript: appendField("address"), testid: "voice-address-button" }} />
      <Field label="PIN code" value={data.pin} onChange={(v) => update("pin", v.replace(/\D/g, ""))} placeholder="560001" testid="pin-input" maxLength={6} />
    </div>
    <div className="info-strip"><ShieldCheck size={17} /><span>Demo PIN behavior: <strong>560001</strong> passes · <strong>000000</strong> fails validation</span></div>
  </>;
  if (step === 3) return <>
    <p className="lead">A simple view of your monthly rhythm helps us show an indicative estimate.</p>
    <div className="field-grid">
      <label className="field"><span>Employment type</span><select value={data.employment} onChange={(e) => update("employment", e.target.value)} data-testid="employment-select"><option value="">Choose one</option><option value="salaried">Salaried</option><option value="self-employed">Self-employed</option><option value="business-owner">Business owner</option></select></label>
      <Field label="Company or business" value={data.company} onChange={(v) => update("company", v)} placeholder="Northstar Labs" testid="company-input" voice={{ onTranscript: appendField("company"), testid: "voice-company-button" }} />
      <Field label="Monthly income" value={data.monthlyIncome} onChange={(v) => update("monthlyIncome", v.replace(/\D/g, ""))} type="number" placeholder="125000" testid="monthly-income-input" />
      <Field label="Monthly expenses" value={data.monthlyExpenses} onChange={(v) => update("monthlyExpenses", v.replace(/\D/g, ""))} type="number" placeholder="42000" testid="monthly-expenses-input" />
    </div>
    <div className="estimate-card"><div><span>Indicative monthly headroom</span><strong>{money(Math.max(0, Number(data.monthlyIncome || 0) - Number(data.monthlyExpenses || 0)))}</strong></div><span className="estimate-label">Estimate only</span></div>
  </>;
  if (step === 4) return conditional ? <>
    <p className="lead">This application may benefit from an additional person on the application.</p>
    <div className="choice-row">
      <button className={data.hasAdditional === "yes" ? "choice selected" : "choice"} onClick={() => update("hasAdditional", "yes")} data-testid="additional-person-yes">Yes, add one</button>
      <button className={data.hasAdditional === "no" ? "choice selected" : "choice"} onClick={() => { update("hasAdditional", "no"); update("additionalName", ""); update("additionalPhone", ""); }} data-testid="additional-person-no">No, continue alone</button>
    </div>
    {data.hasAdditional === "yes" && <div className="field-grid">
      <Field label="Full name" value={data.additionalName} onChange={(v) => update("additionalName", v)} placeholder="Mira Mehta" testid="additional-name-input" />
      <Field label="Mobile number" value={data.additionalPhone} onChange={(v) => update("additionalPhone", v.replace(/\D/g, ""))} placeholder="9876543210" testid="additional-phone-input" maxLength={10} />
    </div>}
  </> : null;
  if (step === 5) return <>
    <p className="lead">Upload synthetic files to make the review feel complete. Nothing is stored as a real identity document.</p>
    <div className="upload-zone"><Upload size={24} /><strong>Drop a file here or choose one</strong><span>PDF, JPG or PNG · max 5 MB · demo only</span><input type="file" accept=".pdf,.jpg,.jpeg,.png" data-testid="document-upload-input" onChange={(e) => { const file = e.target.files[0]; if (!file) return; if (!/\.(pdf|jpe?g|png)$/i.test(file.name) || !["application/pdf", "image/jpeg", "image/png"].includes(file.type)) { setError("Only PDF, JPG, and PNG demo files are allowed."); e.target.value = ""; return; } if (file.size > 5 * 1024 * 1024) { setError("That file is over 5 MB. Choose a smaller demo file."); return; } update("documents", [...data.documents, file.name]); }} /></div>
    {data.documents.map((file, i) => <div className="file-row" key={`${file}-${i}`}><FileText size={17} /><span>{file}</span><button onClick={() => update("documents", data.documents.filter((_, index) => index !== i))} data-testid={`remove-document-${i}`}>Remove</button></div>)}
    <div className="demo-controls"><label>Verification demo outcome <select value={demoMode} onChange={(e) => setDemoMode(e.target.value)} data-testid="demo-outcome-select"><option value="success">Success</option><option value="failure">Failure</option><option value="timeout">Timeout</option><option value="already">Already verified</option></select></label><span>Use this control to reproduce QA paths.</span></div>
  </>;
  if (step === 6) return <>
    <p className="lead">Sign with your mouse, finger, or keyboard. A typed signature is the accessible fallback.</p>
    <Field label="Type your full name as signature" value={typeof data.signature === "string" && data.signature.startsWith("data:image") ? "" : data.signature} onChange={(v) => update("signature", v)} placeholder="Aarav Mehta" testid="signature-input" />
    <div className="signature-pad" tabIndex="0" role="textbox" aria-label="Signature preview" data-testid="signature-preview"><span>{typeof data.signature === "string" && data.signature.startsWith("data:image") ? "Drawn signature captured" : (data.signature || "Your signature preview")}</span></div>
    <button className="text-btn" onClick={() => update("signature", "")} data-testid="clear-signature-button">Clear signature</button>
    <div className="info-strip"><LockKeyhole size={17} /><span>Your signature is only part of this simulated review.</span></div>
  </>;
  return null;
}

function VerifyRow({ label, status, onVerify, testid }) {
  return <div className="verify-row"><div><ShieldCheck size={17} /><span>{label}<small>{status === "success" ? "Verified for demo" : status === "already" ? "Already verified" : status === "failure" ? "Could not verify" : "Not verified yet"}</small></span></div><button onClick={onVerify} disabled={status === "loading" || status === "success" || status === "already"} data-testid={testid}>{status === "loading" ? "Checking…" : status === "success" || status === "already" ? "Done" : status === "failure" ? "Retry" : "Verify"}</button></div>;
}

function Review({ data, update, affordability, onEdit, narrationLang, setNarrationLang }) {
  const sections = [["Loan details", `${data.loanType || "—"} · ${money(data.loanAmount)}`, 0], ["About you", data.fullName || "Not completed", 1], ["Contact", data.email || "Not completed", 2], ["Work & income", `${money(data.monthlyIncome)} monthly income`, 3], ["Documents & signature", `${data.documents.length} file · ${data.signature ? "Signed" : "Signature missing"}`, 5]];
  const consentText = CONSENT_TEXTS[narrationLang];
  const summarySpoken = `Here is your LendSwift summary. You are exploring a ${data.loanType || "loan"} of ${money(data.loanAmount)}. Applicant ${data.fullName || "not completed"}. Monthly income ${money(data.monthlyIncome)}. Indicative monthly headroom ${money(affordability)}. This is only an indicative estimate, not a pre-approval or a lending decision.`;
  const insightsPayload = {
    loan_type: data.loanType || "personal",
    loan_amount: Number(data.loanAmount || 0),
    monthly_income: Number(data.monthlyIncome || 0),
    monthly_expenses: Number(data.monthlyExpenses || 0),
    affordability: Number(affordability || 0),
    employment: data.employment || "",
    loan_purpose: data.loanPurpose || "",
  };
  return <div className="review">
    <div className="review-estimate"><div><span>Your indicative headroom</span><strong>{money(affordability)}</strong><small>This is an estimate, not pre-approval or a lending decision.</small></div><ClipboardCheck size={30} /></div>
    <div className="review-listen"><ReadAloudButton text={summarySpoken} label="Read summary aloud" testid="review-read-aloud-button" /><span>Prefer to listen? Play a spoken recap of your application.</span></div>
    <SmartInsights payload={insightsPayload} />
    {sections.map(([title, value, index]) => <div className="review-row" key={title}><div><strong>{title}</strong><span>{value}</span></div><button onClick={() => onEdit(index)} data-testid={`edit-${title.toLowerCase().replaceAll(" ", "-")}-button`}>Edit</button></div>)}
    <label className="consent"><input type="checkbox" checked={data.consent} onChange={(e) => update("consent", e.target.checked)} data-testid="consent-checkbox" /><span>{consentText}</span></label>
    <div className="consent-listen">
      <ReadAloudButton text={consentText} label={narrationLang === "hi" ? "सहमति सुनें" : "Read consent aloud"} testid="consent-read-aloud-button" />
      <div className="lang-toggle" role="tablist" aria-label="Narration language">
        <button type="button" role="tab" aria-selected={narrationLang === "en"} className={narrationLang === "en" ? "on" : ""} onClick={() => setNarrationLang("en")} data-testid="lang-en-button">English</button>
        <button type="button" role="tab" aria-selected={narrationLang === "hi"} className={narrationLang === "hi" ? "on" : ""} onClick={() => setNarrationLang("hi")} data-testid="lang-hi-button">हिंदी</button>
      </div>
      {narrationLang === "hi" && <span className="lang-note">Hindi narration uses OpenAI TTS — the voice may carry a light English accent.</span>}
    </div>
  </div>;
}

function Receipt({ receipt, data, onRestart }) {
  const firstName = data.fullName?.split(" ")[0] || "there";
  const spoken = `Simulation complete. That's a wrap, ${firstName}. Your demo reference number is ${receipt.reference.split("").join(" ")}. You explored a ${data.loanType} loan of ${money(data.loanAmount)}. Nothing was sent to a lender. Thank you for trying LendSwift.`;
  const shareUrl = receipt.pdf_url ? `${process.env.REACT_APP_BACKEND_URL}${receipt.pdf_url}` : null;
  const signatureUrl = receipt.signature_url ? `${process.env.REACT_APP_BACKEND_URL}${receipt.signature_url}` : null;
  return <div className="receipt-page"><div className="receipt-card">
    <div className="receipt-icon"><Check size={28} /></div>
    <p className="eyebrow">Simulation complete</p>
    <h1>That’s a wrap, {firstName}.</h1>
    <p className="receipt-copy">Your LendSwift demo journey has been saved as a synthetic record. Nothing was sent to a lender.</p>
    <div className="receipt-listen"><ReadAloudButton text={spoken} label="Hear your confirmation" testid="receipt-read-aloud-button" /></div>
    <div className="reference"><span>Demo reference number</span><strong data-testid="receipt-reference">{receipt.reference}</strong></div>
    <div className="receipt-details"><span>Loan type <b>{data.loanType}</b></span><span>Amount explored <b>{money(data.loanAmount)}</b></span><span>Mode <b>Simulation only</b></span></div>
    {(shareUrl || signatureUrl) && <div className="saved-artifacts" data-testid="saved-artifacts">
      <strong>Saved for later</strong>
      {shareUrl && <a href={shareUrl} target="_blank" rel="noreferrer" data-testid="shareable-receipt-link"><ExternalLink size={13} /> View your receipt PDF</a>}
      {signatureUrl && <a href={signatureUrl} target="_blank" rel="noreferrer" data-testid="shareable-signature-link"><ExternalLink size={13} /> View your signature</a>}
    </div>}
    <Timeline />
    <div className="receipt-actions">
      <button className="next-btn" onClick={() => window.print()} data-testid="print-receipt-button">Print / Save PDF</button>
      <button className="next-btn pdf-btn" onClick={() => downloadSummary(data, receipt, Math.max(0, Number(data.monthlyIncome || 0) - Number(data.monthlyExpenses || 0)))} data-testid="download-pdf-button">Download PDF</button>
      <button className="back-btn" onClick={onRestart} data-testid="new-application-button">Start a new demo</button>
    </div>
  </div></div>;
}

function Timeline() { return <div className="timeline" data-testid="demo-timeline"><div className="timeline-title">Your demo journey</div><div className="timeline-track">{["Details explored", "Information reviewed", "Synthetic record saved"].map((label, index) => <div className="timeline-event" key={label} data-testid={`timeline-event-${index + 1}`}><span><Check size={12} /></span><strong>{label}</strong><small>{index === 2 ? "Complete" : "Complete"}</small></div>)}</div></div>; }

export default App;
