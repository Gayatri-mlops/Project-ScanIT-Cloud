import { useEffect, useState } from "react";
import { api } from "../api.js";
import ResultView from "../components/ResultView.jsx";

const STATUS = { allergen_found: ["red", "Allergen flagged"], may_contain: ["amber", "Cross-contact"], possible: ["amber", "Review needed"], none_found: ["neutral", "No match found"] };
const statusOf = (s) => STATUS[s?.status] || ["neutral", "Saved scan"];
function dateOf(value) {
  if (!value) return "Date unavailable";
  const raw = String(value);
  const date = new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(raw) ? raw : raw + "Z");
  return Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleString(undefined, {month:"short", day:"numeric", year:"numeric", hour:"numeric", minute:"2-digit"});
}
function canRender(r) {
  return r && typeof r.analyzed_text === "string" && r.profile && Array.isArray(r.allergens) && Array.isArray(r.ingredients) && Array.isArray(r.matches)
    && r.allergens.every(a => a && Array.isArray(a.terms)) && r.ingredients.every(i => i && Array.isArray(i.allergens)) && r.matches.every(m => m && Number.isFinite(m.start) && Number.isFinite(m.end));
}
export default function HistoryScreen({ userId, account, profiles = [], goTo, refresh }) {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [deleting, setDeleting] = useState(null);
  const premium = account?.plan?.scan_history;
  useEffect(() => {
    let alive = true;
    setOpen(null); setError(""); setItems([]); setLoading(true);
    if (premium) api.history(userId).then(rows => {
      if (!Array.isArray(rows)) throw new Error("Unexpected history response. Please retry.");
      if (alive) setItems(rows.filter(s => s && typeof s === "object" && s.id != null && s.result && typeof s.result === "object"));
    }).catch(e => { if (alive) setError(e.message); }).finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [userId, premium, attempt]);
  const profileName = s => profiles.find(p => p.id === s.profile_id)?.name || s.result?.profile?.name || "Deleted profile";
  const titleOf = s => s.product_name || (s.source === "image" ? "Photo label scan" : "Ingredient text scan");
  async function remove(id) {
    setDeleting(id); setError("");
    try { await api.deleteScan(userId, id); setItems(xs => xs.filter(x => x.id !== id)); setOpen(null); }
    catch (e) { setError(e.message); }
    finally { setDeleting(null); }
  }
  const visible = items.filter(s => (filter === "all" || (filter === "flagged" ? s.status !== "none_found" : s.status === "none_found")) && `${titleOf(s)} ${profileName(s)} ${statusOf(s)[1]}`.toLowerCase().includes(query.toLowerCase().trim()));
  return <section className="history-page">
    <div className="page-heading"><span className="eyebrow">YOUR ACTIVITY</span><h2>History</h2><p className="muted">Review previous ingredient checks and their warnings.</p></div>
    {!account ? <div className="state-card" role="status"><h3>Loading your account…</h3><p>Waiting for your plan details.</p><button onClick={refresh}>Retry</button></div> : !premium ?
      <div className="state-card premium-state"><span className="state-symbol" aria-hidden="true">↺</span><h3>Saved scan history</h3><p>Premium keeps future scan results in one place. Free scans are not saved to history.</p><button className="primary" onClick={() => goTo("plan")}>Get Premium</button><p className="small muted">$9.99/month · simulated upgrade in this prototype</p></div> : <>
      {error && <div className="alert error" role="alert">{error} <button className="link" onClick={() => setAttempt(a => a + 1)}>Retry</button></div>}
      {open ? <><button className="back-link" onClick={() => setOpen(null)}>← Back to history</button><div className="card"><h3>{titleOf(open)}</h3><p className="small muted">{profileName(open)} · {dateOf(open.created_at)}</p><p className="small muted">Saved result at time of scan; not a new safety assessment.</p></div>{canRender(open.result) ? <ResultView key={open.id} userId={userId} scan={{scan_id:open.id,result:open.result}} readOnly /> : <div className="state-card"><h3>Older scan record</h3><p>{statusOf(open)[1]}. Full details are unavailable in this saved format.</p><p className="small muted">Check the original label again; no safety conclusion can be drawn.</p></div>}</> : loading ? <div className="state-card" role="status"><h3>Loading saved scans…</h3></div> : !error || items.length ? <>
      <div className="history-summary"><div><span>Saved scans</span><strong>{items.length}</strong></div><div><span>Flagged / review</span><strong>{items.filter(s=>s.status!=="none_found").length}</strong></div></div>
      {items.length ? <><input type="search" aria-label="Search scan history" placeholder="Search products or profiles" value={query} onChange={e=>setQuery(e.target.value)}/><div className="segmented history-filter">{[["all","All"],["flagged","Flagged"],["clear","No match"]].map(([key,label])=><button key={key} className={filter===key?"on":""} aria-pressed={filter===key} onClick={()=>setFilter(key)}>{label}</button>)}</div><ul className="history">{visible.map(s=><li key={s.id}><button className="history-item" onClick={()=>setOpen(s)}><span className="history-icon" aria-hidden="true">{s.source==="image"?"▧":"≡"}</span><span className="grow"><strong>{titleOf(s)}</strong><span className="small muted">{profileName(s)} · {dateOf(s.created_at)}</span><span className={`history-status ${statusOf(s)[0]}`}>{statusOf(s)[1]}</span></span><span className="chevron" aria-hidden="true">›</span></button><button className="delete-scan" disabled={deleting===s.id} onClick={()=>{if(window.confirm("Delete this saved scan?")) remove(s.id);}} aria-label={`Delete scan ${s.id}`}>×</button></li>)}</ul>{!visible.length&&<div className="state-card"><h3>No matching scans</h3><button onClick={()=>{setFilter("all");setQuery("");}}>Clear filters</button></div>}</> : <div className="state-card"><span className="state-symbol" aria-hidden="true">↺</span><h3>No saved scans yet</h3><p>New scans made with Premium will appear here. Earlier free scans were not saved.</p><button className="primary" onClick={()=>goTo("scan")}>Scan a label</button></div>}
      </> : null}
    </>}
  </section>;
}
