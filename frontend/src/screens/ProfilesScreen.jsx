import { useState } from "react";
import { api } from "../api.js";
import AllergenPicker from "../components/AllergenPicker.jsx";

const EMPTY = { name: "", relation: "child", allergens: [], custom_terms: [] };

export default function ProfilesScreen({ userId, account, profiles, allergens, refresh, goTo }) {
  const [editing, setEditing] = useState(null); // profile object or EMPTY for new
  const plan = account?.plan;
  const canAdd = plan && profiles.length < plan.max_profiles;

  if (editing) {
    return (
      <ProfileForm
        initial={editing}
        allergens={allergens}
        customAllowed={plan?.custom_alerts}
        onCancel={() => setEditing(null)}
        onSave={async (p) => {
          if (editing.id) await api.updateProfile(userId, editing.id, p);
          else await api.createProfile(userId, p);
          await refresh();
          setEditing(null);
        }}
        onDelete={editing.id && profiles.length > 1 ? async () => {
          await api.deleteProfile(userId, editing.id);
          await refresh();
          setEditing(null);
        } : null}
      />
    );
  }

  const nameOf = (key) => allergens.find((a) => a.key === key)?.name ?? key;

  return (
    <div>
      <h2>Allergy profiles</h2>
      <ul className="profiles">
        {profiles.map((p) => (
          <li key={p.id}>
            <button className="card profile-card" onClick={() => setEditing(p)}>
              <strong>{p.name}</strong> <span className="muted small">{p.relation}</span>
              <div className="small">{p.allergens.map(nameOf).join(", ") || "No allergies selected"}</div>
              {p.custom_terms.length > 0 && <div className="small muted">Custom: {p.custom_terms.join(", ")}</div>}
            </button>
          </li>
        ))}
      </ul>
      {canAdd ? (
        <button className="primary" onClick={() => setEditing(EMPTY)}>+ Add a person</button>
      ) : (
        plan?.key === "free" && (
          <div className="alert warn">
            Premium covers you + 1 person. <button className="link" onClick={() => goTo("plan")}>Upgrade</button>
          </div>
        )
      )}
    </div>
  );
}

function ProfileForm({ initial, allergens, customAllowed, onSave, onCancel, onDelete }) {
  const [p, setP] = useState({ ...initial, custom_terms: initial.custom_terms || [] });
  const [customText, setCustomText] = useState((initial.custom_terms || []).join(", "));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const custom_terms = customAllowed ? customText.split(",").map((s) => s.trim()).filter(Boolean) : [];
      await onSave({ name: p.name, relation: p.relation, allergens: p.allergens, custom_terms });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <h2>{initial.id ? "Edit profile" : "Add a person"}</h2>
      <label className="field">
        <span>Name</span>
        <input value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} required maxLength={80} />
      </label>
      <label className="field">
        <span>Who is this?</span>
        <select value={p.relation} onChange={(e) => setP({ ...p, relation: e.target.value })}>
          <option value="self">Me</option>
          <option value="child">My child</option>
          <option value="other">Someone else</option>
        </select>
      </label>
      <div className="field">
        <span>Allergies</span>
        <AllergenPicker allergens={allergens} value={p.allergens} onChange={(a) => setP({ ...p, allergens: a })} />
      </div>
      <label className="field">
        <span>Custom alerts {customAllowed ? "(comma separated)" : "· Premium"}</span>
        <input
          value={customText}
          disabled={!customAllowed}
          placeholder="e.g. mustard, celery"
          onChange={(e) => setCustomText(e.target.value)}
        />
      </label>
      {error && <div className="alert error">{error}</div>}
      <div className="row">
        <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        <button type="button" onClick={onCancel}>Cancel</button>
        {onDelete && <button type="button" className="danger" onClick={onDelete}>Delete</button>}
      </div>
    </form>
  );
}
