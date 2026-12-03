/** Renders label text with allergen matches highlighted by level. */
export default function HighlightedText({ text, matches }) {
  const parts = [];
  let cursor = 0;
  const sorted = [...matches].sort((a, b) => a.start - b.start);
  for (const m of sorted) {
    if (m.start < cursor) continue; // overlapping match (two allergens on one word): keep the first
    if (m.start > cursor) parts.push(text.slice(cursor, m.start));
    parts.push(
      <mark key={`${m.start}-${m.allergen}`} className={`hl ${m.level}`} title={`${m.allergen_name} · ${m.term}`}>
        {text.slice(m.start, m.end)}
      </mark>
    );
    cursor = m.end;
  }
  parts.push(text.slice(cursor));
  return <p className="label-text">{parts}</p>;
}
