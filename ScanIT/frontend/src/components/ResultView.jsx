import { useState } from "react";
import { api } from "../api.js";
import HighlightedText from "./HighlightedText.jsx";

const LEVEL_TEXT = {
  contains: "Contains",
  may_contain: "May contain",
  possible: "Possible — OCR may have misread",
};

const STATUS_ICON = { allergen_found: "⚠", may_contain: "!", possible: "?", none_found: "?" };

export default function ResultView({ userId, scan, onUpdated, readOnly = false }) {
  const [result, setResult] = useState(scan.result);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(scan.result.analyzed_text);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function submitFix() {
    setBusy(true);
    setError("");
    try {
      const res = await api.correct(userId, {
        profile_id: result.profile.id,
        ocr_text: result.original_text,
        corrected_text: draft,
        scan_id: scan.scan_id,
      });
      setResult(res.result);
      setEditing(false);
      setNote(
        res.pairs_logged.length
          ? `Thanks! Logged ${res.pairs_logged.map((p) => `"${p.wrong}" → "${p.right}"`).join(", ")} to improve future scans.`
          : "Re-checked with your corrected text."
      );
      onUpdated?.(res.result);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="result">
      <div className={`status-banner ${result.status}`} role="status">
        <span className="status-icon" aria-hidden>{STATUS_ICON[result.status]}</span>
        <div>
          <strong>{result.status_label}</strong>
          <div className="muted small">Profile: {result.profile.name}</div>
        </div>
      </div>

      {result.allergens.length > 0 && (
        <ul className="allergen-list">
          {result.allergens.map((a) => (
            <li key={a.key} className={a.level}>
              <strong>{a.name}</strong> <span className="level">{LEVEL_TEXT[a.level]}</span>
              <div className="small">Found: {a.terms.join(", ")}{a.from_original_text ? " (in original scan text)" : ""}</div>
            </li>
          ))}
        </ul>
      )}

      {result.corrections_applied?.length > 0 && (
        <p className="small muted">
          Auto-fixed known misreads: {result.corrections_applied.map((c) => `${c.wrong} → ${c.right}`).join(", ")}
        </p>
      )}

      <section className="card">
        <h3>Ingredients</h3>
        <ul className="ingredients">
          {result.ingredients.map((i) => (
            <li key={i.start} className={i.level || ""}>
              {i.text}
              {i.allergens.length > 0 && <span className="tag">{i.allergens.join(", ")}</span>}
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <div className="row-between">
          <h3>What we read</h3>
          {!readOnly && !editing && (
            <button className="link" onClick={() => setEditing(true)}>Fix text</button>
          )}
        </div>
        {editing ? (
          <>
            <p className="small muted">Correct any words the scanner got wrong. We only save the word fixes — never your photo.</p>
            <textarea rows={6} value={draft} onChange={(e) => setDraft(e.target.value)} />
            <div className="row">
              <button className="primary" disabled={busy || !draft.trim()} onClick={submitFix}>
                {busy ? "Checking…" : "Re-check"}
              </button>
              <button onClick={() => { setEditing(false); setDraft(result.analyzed_text); }}>Cancel</button>
            </div>
          </>
        ) : (
          <HighlightedText text={result.analyzed_text} matches={result.matches} />
        )}
        {note && <div className="alert ok">{note}</div>}
        {error && <div className="alert error">{error}</div>}
      </section>

      <p className="disclaimer">{result.disclaimer}</p>
    </div>
  );
}
