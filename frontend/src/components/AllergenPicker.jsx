import { useState } from "react";

// Keeps the teammate's multi-select chips while making the expanded database
// searchable. Additional categories are explicitly marked as unverified.
export default function AllergenPicker({ allergens, value, onChange }) {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const visible = allergens.filter((a) =>
    !q || a.name.toLowerCase().includes(q) ||
    (a.example_terms || []).some((term) => term.toLowerCase().includes(q))
  );
  const selected = allergens.filter((a) => value.includes(a.key));
  function toggle(key) {
    onChange(value.includes(key) ? value.filter((k) => k !== key) : [...value, key]);
  }
  return (
    <div className="allergen-picker">
      <input
        type="search"
        aria-label="Search allergies and ingredients"
        placeholder="Search milk, sesame, apple, chia…"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      {selected.length > 0 && (
        <p className="small muted">Selected: {selected.map((a) => a.name).join(", ")}</p>
      )}
      <div className="chips" role="group" aria-label="Allergies">
        {visible.map((a) => (
          <button
            type="button"
            key={a.key}
            className={`chip ${value.includes(a.key) ? "on" : ""}`}
            aria-pressed={value.includes(a.key)}
            title={`Examples: ${(a.example_terms || []).join(", ")}`}
            onClick={() => toggle(a.key)}
          >
            {value.includes(a.key) ? "✓ " : ""}{a.name}
          </button>
        ))}
      </div>
      {visible.length === 0 && <p className="small muted">No matching categories. Try another ingredient name.</p>}
      <p className="small muted">Additional reference categories are unverified. Choose only foods relevant to your profile; a match is never proof of safety.</p>
    </div>
  );
}
