import { useEffect, useState } from "react";
import { api } from "../api.js";

function AppearanceControl() {
  const [mode,setMode] = useState(() => window.scanitGetAppearance?.() || "system");
  return <section className="card appearance-card" aria-label="Appearance">
    <h3>Appearance</h3>
    <p className="muted small">Choose a theme or follow your device settings.</p>
    <div className="appearance-options">
      {[["system","System"],["light","Light"],["dark","Dark"]].map(([key,label]) =>
        <button key={key} type="button" aria-pressed={mode===key} onClick={()=>{window.scanitSetAppearance?.(key);setMode(key);}}>{label}</button>
      )}
    </div>
  </section>;
}

export default function PlanScreen({ userId, account, refresh, onSignOut }) {
  const [plans, setPlans] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [checkout, setCheckout] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  useEffect(() => { api.plans().then(setPlans).catch(e => setError(e.message)); }, []);
  const current = account?.plan?.key;
  const usage = account?.usage;
  const premium = plans.find(p => p.key === "premium");
  async function change(pay) {
    setBusy(true); setError(""); setNotice("");
    try {
      if (pay) await api.demoCheckout(userId);
      else await api.setPlan(userId, "free");
      await refresh();
      setCheckout(false); setConfirmed(false);
      setNotice(pay ? "Demo payment successful. Premium is active. No money was charged." : "Switched to Free. Your existing saved data has not been deleted.");
    } catch(e) { setError(e.message); }
    finally { setBusy(false); }
  }
  return <div>
    <h2>Your plan</h2>
    <AppearanceControl/>
    {usage && <p className="muted">Scans this week: {usage.scans_used_this_week}{usage.scans_per_week !== null ? ` of ${usage.scans_per_week}` : " (unlimited)"}</p>}
    {error && <div className="alert error" role="alert">{error}</div>}
    {notice && <div className="card" role="status">{notice}</div>}
    {checkout && premium ? <section className="card" aria-label="Demo checkout">
      <h2>Premium checkout</h2>
      <div className="price">${premium.price_usd_month.toFixed(2)} <span className="muted small">/ month</span></div>
      <p className="alert warn">Simulation only. No real charges, bank account or card information required.</p>
      <label className="field"><span>Payment method</span><input readOnly value="Demo test card - 0000" /></label>
      <p className="muted small">Test payment method supplied by ScanIT. No real payment details are collected.</p>
      <label style={{display:"flex",gap:10,alignItems:"flex-start",margin:"16px 0"}}><input style={{width:"auto"}} type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)} /> I understand this is a simulated subscription.</label>
      <button className="primary" disabled={busy || !confirmed} onClick={()=>change(true)}>{busy ? "Processing..." : `Confirm demo payment - $${premium.price_usd_month.toFixed(2)}`}</button>
      <button type="button" disabled={busy} onClick={()=>{setCheckout(false);setConfirmed(false);}}>Cancel</button>
    </section> : <div className="plans">{plans.map(p=><div key={p.key} className={`card plan ${p.key===current?"current":""}`}>
      <h3>{p.name}</h3><div className="price">${p.price_usd_month.toFixed(2)}<span className="small muted"> / month</span></div>
      <ul>{p.features.map(f=><li key={f}>{f}</li>)}</ul>
      {p.key===current ? <span className="muted small">Current plan</span> : <button className="primary" disabled={busy} onClick={()=>{if(p.key==="premium"){setCheckout(true);setConfirmed(false);setNotice("");setError("");}else change(false);}}>{p.key==="premium"?"Upgrade to Premium":current==="premium"?"Cancel subscription":"Switch to Free"}</button>}
    </div>)}</div>}
    <p className="disclaimer">Prototype only: no real billing or recurring payments.</p>
    <button className="link danger" onClick={onSignOut}>Log out</button>
  </div>;
}

