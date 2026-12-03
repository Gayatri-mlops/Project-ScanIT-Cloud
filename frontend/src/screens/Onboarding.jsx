import { useState } from "react";
import { api } from "../api.js";
import AllergenPicker from "../components/AllergenPicker.jsx";

export default function Onboarding({ userId, displayName, allergens, onDone }) {
  const [name, setName] = useState(displayName || "");
  const [selected, setSelected] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.createProfile(userId, { name: name.trim(), relation: "self", allergens: selected });
      await onDone();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form className="content onboarding" onSubmit={submit}>
      <h1>Check labels in seconds</h1>
      <p className="muted">
        Snap an ingredient label and ScanIT highlights anything that matches your allergies — including hidden
        names like <em>whey</em> or <em>casein</em>.
      </p>

      <label className="field">
        <span>Your first name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} required maxLength={80} autoFocus />
      </label>

      <div className="field">
        <span>Your allergies</span>
        <AllergenPicker allergens={allergens} value={selected} onChange={setSelected} />
      </div>

      {error && <div className="alert error">{error}</div>}
      <button className="primary big" disabled={busy || !name.trim() || selected.length === 0}>
        {busy ? "Setting up…" : "Start scanning"}
      </button>
      <p className="disclaimer">
        ScanIT is a quick second check, never a replacement for reading the package label.
      </p>
    </form>
  );
}
