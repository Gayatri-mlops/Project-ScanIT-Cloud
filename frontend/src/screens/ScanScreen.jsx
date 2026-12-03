import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import ResultView from "../components/ResultView.jsx";

const SAMPLE = "INGREDIENTS: Sugar, Cocoa butter, Whey protein, Soy lecithin, Vanilla. May contain peanuts.";


// Fictional OCR fixtures, not real food labels or safety claims.
const MOCK_LABELS = [
  {id:"chocolate",name:"Chocolate bites",lines:["INGREDIENTS: Sugar, cocoa butter,", "whey protein, soy lecithin, vanilla.", "CONTAINS: Milk, soy.", "MAY CONTAIN: Peanuts."]},
  {id:"cookies",name:"Oat cookies",lines:["INGREDIENTS: Oats, wheat flour,", "butter, sugar, eggs, salt.", "CONTAINS: Wheat, milk, eggs."]},
  {id:"crackers",name:"Sesame crackers",lines:["INGREDIENTS: Rice flour, sesame seeds,", "sunflower oil, salt.", "CONTAINS: Sesame."]},
];
function mockLabelFile(sample) {
  const canvas = document.createElement("canvas");
  canvas.width = 1200; canvas.height = 800;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("Sample image could not be created.");
  ctx.fillStyle = "#e3eee7"; ctx.fillRect(0,0,1200,800);
  ctx.fillStyle = "#fff"; ctx.fillRect(60,60,1080,680);
  ctx.fillStyle = "#146c59"; ctx.fillRect(60,60,1080,130);
  ctx.fillStyle = "#fff"; ctx.font = "bold 48px Arial, sans-serif";
  ctx.fillText(sample.name.toUpperCase(),100,145);
  ctx.fillStyle = "#111"; ctx.font = "bold 30px Arial, sans-serif";
  ctx.fillText("FICTIONAL DEMO LABEL",100,255);
  ctx.font = "40px Arial, sans-serif";
  sample.lines.forEach((line,i)=>ctx.fillText(line,100,345+i*75));
  const bytes = Uint8Array.from(atob(canvas.toDataURL("image/png").split(",")[1]), c=>c.charCodeAt(0));
  return new File([bytes],`demo-${sample.id}.png`,{type:"image/png"});
}

export default function ScanScreen({ userId, account, profiles, refresh, goTo }) {
  const [profileId, setProfileId] = useState(profiles[0]?.id ?? null);
  const [mode, setMode] = useState("photo"); // photo | text
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [productName, setProductName] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [scan, setScan] = useState(null);
  const inputRef = useRef(null);
  const uploadRef = useRef(null);
  const [sampleId, setSampleId] = useState("");

  useEffect(() => {
    if (!profiles.find((p) => p.id === profileId)) setProfileId(profiles[0]?.id ?? null);
  }, [profiles, profileId]);

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  function chooseSample(sample) {
    try {
      const f = mockLabelFile(sample);
      setFile(f);
      setPreview(URL.createObjectURL(f));
      setSampleId(sample.id);
      setError(null);
    } catch(e) { setError(e); }
  }

  function pick(e) {
    const f = e.target.files?.[0];
    if (!f) return;
    setSampleId("");
    setError(null);
    e.target.value = "";
    setFile(f);
    setPreview(URL.createObjectURL(f));
  }

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const res =
        mode === "photo"
          ? await api.scanImage(userId, { profileId, file, productName: productName.trim() || undefined })
          : await api.scanText(userId, { profile_id: profileId, text, product_name: productName.trim() || undefined });
      setScan(res);
      refresh();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setSampleId("");
    setScan(null);
    setFile(null);
    setPreview("");
    setText("");
    setProductName("");
    setError(null);
  }

  if (!profiles.length) {
    return (
      <div className="empty">
        <p>Add an allergy profile first.</p>
        <button className="primary" onClick={() => goTo("profiles")}>Add profile</button>
      </div>
    );
  }

  if (scan) {
    return (
      <>
        <ResultView userId={userId} scan={scan} />
        <button className="primary big" onClick={reset}>Scan another label</button>
      </>
    );
  }

  const outOfScans = account?.usage.scans_remaining === 0;
  const ready = profileId && (mode === "photo" ? file : text.trim());

  return (
    <div className="scan">
      <section className="scan-hero">
        <span className="eyebrow">PERSONALIZED ALLERGY CHECK</span>
        <h1>Know what is in your food.</h1>
        <p>Scan an ingredient label against your selected allergy profile. Always verify the original package.</p>
      </section>

      <div className="page-heading"><span className="eyebrow">PERSONALIZED INGREDIENT CHECK</span><h2>Scan a label</h2><p className="muted">Upload a photo or enter ingredients to check your selected allergies.</p></div>
      <label className="field">
        <span>Checking for</span>
        <select value={profileId ?? ""} onChange={(e) => setProfileId(Number(e.target.value))}>
          {profiles.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} {p.relation !== "self" ? `(${p.relation})` : ""}
            </option>
          ))}
        </select>
      </label>

      <label className="field"><span>Product name (optional)</span><input value={productName} maxLength={120} onChange={e=>setProductName(e.target.value)} placeholder="e.g. Chocolate bar"/></label>
      <div className="segmented">
        <button className={mode === "photo" ? "on" : ""} onClick={() => setMode("photo")}>Photo</button>
        <button className={mode === "text" ? "on" : ""} onClick={() => setMode("text")}>Type text</button>
      </div>

      {mode === "photo" ? (
        <>
        <button type="button" className="capture" disabled={busy} onClick={() => inputRef.current?.click()}>
          {preview ? <img src={preview} alt="Selected label" /> : (
            <span>
              <span className="capture-icon" aria-hidden>📷</span>
              Tap to photograph the ingredient label
            </span>
          )}
        </button>
        <input ref={inputRef} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
        </>
      ) : (
        <>
          <textarea
            rows={7}
            placeholder="Paste or type the ingredient list…"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button className="link" onClick={() => setText(SAMPLE)}>Use a sample label</button>
        </>
      )}

      {mode === "photo" && <section className="sample-panel" aria-label="Demo images">
        <h3>Try a sample image</h3>
        <p>Choose a fictional label, then check ingredients. Uses real OCR and your selected allergy profile.</p>
        <div className="sample-grid">
          {MOCK_LABELS.map(sample=><button type="button" key={sample.id} className="sample-option" disabled={busy} aria-pressed={sampleId===sample.id} onClick={()=>chooseSample(sample)}>
            <span className="sample-paper" aria-hidden="true"><i/><i/><i/><i/></span>{sample.name}
          </button>)}
        </div>
        <button type="button" className="sample-upload" disabled={busy} onClick={()=>uploadRef.current?.click()}>Choose photo from device</button>
        <input ref={uploadRef} type="file" accept="image/*" hidden onChange={pick}/>
      </section>}

      {error && (
        <div className="alert error">
          {error.message}
          {(error.code === "scan_limit_reached") && (
            <button className="link" onClick={() => goTo("plan")}>See Premium</button>
          )}
          {error.status === 503 && <div className="small">Tip: use “Type text” until OCR is installed on the server.</div>}
        </div>
      )}

      {outOfScans ? (
        <div className="alert warn">
          You've used this week's free scan. <button className="link" onClick={() => goTo("plan")}>Upgrade for unlimited scans</button>
        </div>
      ) : (
        <button className="primary big" disabled={!ready || busy} onClick={run}>
          {busy ? "Reading label…" : "Check ingredients"}
        </button>
      )}

      <p className="disclaimer">Photos are processed once and never saved.</p>
    </div>
  );
}
