import "./scanit-presentation.css";
import { Component, useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Onboarding from "./screens/Onboarding.jsx";
import ScanScreen from "./screens/ScanScreen.jsx";
import HistoryScreen from "./screens/HistoryScreen.jsx";
import ProfilesScreen from "./screens/ProfilesScreen.jsx";
import ReferenceScreen from "./screens/ReferenceScreen.jsx";
import PlanScreen from "./screens/PlanScreen.jsx";

const TABS = [
  { key: "scan", label: "Scan", icon: "scan" },
  { key: "history", label: "History", icon: "history" },
  { key: "profiles", label: "Profiles", icon: "profiles" },
  { key: "reference", label: "Database", icon: "database" },
  { key: "plan", label: "Plan", icon: "plan" },
];
const ICONS = {scan:"M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3M7 12h10",history:"M3 12a9 9 0 1 1 3 6.7M3 5v7h7m2-5v5l4 2",profiles:"M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m16 0v-2a4 4 0 0 0-3-3.9M14 3.2a4 4 0 0 1 0 7.6M10 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z",database:"M4 6c0-2 3.6-3 8-3s8 1 8 3-3.6 3-8 3-8-1-8-3Zm0 0v12c0 2 3.6 3 8 3s8-1 8-3V6M4 12c0 2 3.6 3 8 3s8-1 8-3",plan:"M12 3l2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9L12 3Z"};
function TabIcon({name}) { return <svg viewBox="0 0 24 24" width="23" height="23" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={ICONS[name]}/></svg>; }
class ScreenBoundary extends Component {
  state = {failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed ? <div className="state-card" role="alert"><h3>This screen couldn't load</h3><p>Your saved data has not been changed. Retry or use another tab.</p><button className="primary" onClick={()=>this.setState({failed:false})}>Retry screen</button></div> : this.props.children;}
}


export default function App() {
  const [userId, setUserId] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  useEffect(() => {
    try { localStorage.removeItem("scanit.userId"); } catch {}
    let live = true;
    let currentId = null;
    async function checkSession() {
      try {
        const res = await fetch("/auth/session", {cache:"no-store", credentials:"same-origin"});
        if (res.status === 401) { window.location.replace("/auth/login"); return; }
        if (!res.ok) throw new Error("Session check failed");
        const data = await res.json();
        if (!live) return;
        if (currentId !== null && currentId !== data.user_id) { window.location.replace("/"); return; }
        currentId = data.user_id;
        setUserId(data.user_id); setAuthReady(true);
      } catch { /* Retry on focus or the next interval. */ }
    }
    checkSession();
    const timer = setInterval(checkSession, 15000);
    window.addEventListener("focus", checkSession);
    const onPageShow = event => { if (event.persisted) window.location.reload(); else checkSession(); };
    window.addEventListener("pageshow", onPageShow);
    return () => { live=false; clearInterval(timer); window.removeEventListener("focus", checkSession); window.removeEventListener("pageshow", onPageShow); };
  }, []);

  const [account, setAccount] = useState(null); // { user, plan, usage }
  const [profiles, setProfiles] = useState([]);
  const [allergens, setAllergens] = useState([]);
  const [tab, setTab] = useState("scan");
  const [error, setError] = useState("");
  useEffect(() => { window.scrollTo(0, 0); }, [tab]);

  const loadAllergens = useCallback(() => {
    api
      .allergens()
      .then((list) => {
        setAllergens(list);
        setError("");
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (authReady) loadAllergens();
  }, [loadAllergens, authReady]);

  function retry() {
    loadAllergens();
    refresh();
  }

  const refresh = useCallback(async () => {
    if (!userId) return;
    try {
      const [acct, profs] = await Promise.all([api.getUser(userId), api.profiles(userId)]);
      setAccount(acct);
      setProfiles(profs);
      setError("");
    } catch (e) {
      if (e.status === 404) window.location.replace("/auth/login");
      else setError(e.message);
    }
  }, [userId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function signOut() {
    try {
      const res = await fetch("/auth/logout", {method:"POST", credentials:"same-origin", cache:"no-store"});
      if (res.ok || res.status === 401) window.location.replace("/auth/login");
      else setError("Could not log out. Please retry.");
    } catch { setError("Could not log out. Please retry."); }
  }

  if (!authReady || !userId || !account) {
    return <Shell><main className="content">
      {error ? <ErrorBanner message={error} onRetry={retry}/> : <p className="muted">Loading your account...</p>}
      <button className="link" onClick={()=>window.location.reload()}>Reload</button>
    </main></Shell>;
  }

  if (profiles.length === 0) {
    return <Shell account={account} userId={userId} refresh={refresh} goTo={setTab}>
      {error && <ErrorBanner message={error} onRetry={retry}/>}
      <Onboarding userId={userId} displayName={account.user.display_name} allergens={allergens} onDone={refresh}/>
    </Shell>;
  }

  const shared = { userId, account, profiles, allergens, refresh, goTo: setTab };

  return (
    <Shell account={account} userId={userId} refresh={refresh} goTo={setTab}>
      {error && <ErrorBanner message={error} onRetry={retry} />}
      <main className="content"><ScreenBoundary key={`${userId}-${tab}`}>
        {tab === "scan" && <ScanScreen {...shared} />}
        {tab === "history" && <HistoryScreen {...shared} />}
        {tab === "profiles" && <ProfilesScreen {...shared} />}
        {tab === "reference" && <ReferenceScreen />}
        {tab === "plan" && <PlanScreen {...shared} onSignOut={signOut} />}
      </ScreenBoundary></main>
      <nav className="tabbar">
        {TABS.map((t) => (
          <button key={t.key} className={tab === t.key ? "active" : ""} aria-current={tab === t.key ? "page" : undefined} onClick={() => setTab(t.key)}>
            <span className="tab-icon"><TabIcon name={t.icon}/></span>
            {t.label}
          </button>
        ))}
      </nav>
    </Shell>
  );
}


function Shell({ account, userId, refresh, goTo, children }) {
  const [adminOpen, setAdminOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [adminError, setAdminError] = useState("");
  const [busy, setBusy] = useState(false);
  const active = account?.plan?.key === "admin";

  function closeAdmin() {
    setAdminOpen(false);
    setPassword("");
    setAdminError("");
  }

  useEffect(() => { closeAdmin(); }, [userId]);

  async function changeAdmin(event, plan) {
    event.preventDefault();
    setBusy(true);
    setAdminError("");
    try {
      if (plan) await api.setPlan(userId, plan);
      else await api.enableAdminTest(userId, password);
      await refresh();
      closeAdmin();
    } catch(e) {
      setAdminError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <svg className="brand-logo" viewBox="0 0 64 64" width="36" height="36" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#146c59"/><path d="M14 22v-6a2 2 0 0 1 2-2h6M42 14h6a2 2 0 0 1 2 2v6M50 42v6a2 2 0 0 1-2 2h-6M22 50h-6a2 2 0 0 1-2-2v-6" stroke="#fff" strokeWidth="4" fill="none" strokeLinecap="round"/><path d="M22 33l7 7 13-15" stroke="#fff" strokeWidth="5" fill="none" strokeLinecap="round" strokeLinejoin="round"/></svg>
          <span>ScanIT<small>ALLERGY LABEL CHECK</small></span>
        </div>
        {account && (
          <div className="admin-header-actions">
            <button type="button" className="account-profile" title={account.user.display_name} onClick={() => goTo?.("profiles")}>
              <span className="profile-copy"><strong>{account.user.display_name}</strong><small>My profiles</small></span>
              <span className="profile-avatar" aria-hidden="true">{account.user.display_name.trim().split(/\s+/).slice(0,2).map(word=>word[0]).join("").toUpperCase() || "U"}</span>
            </button>

            <span className={`plan-pill ${account.plan.key}`}>
              {account.plan.name}
              {account.usage.scans_remaining !== null && ` · ${account.usage.scans_remaining} left`}
            </span>
            <button type="button"
              className={`admin-test-button ${active ? "is-active" : ""}`}
              onClick={() => {setAdminError("");setAdminOpen(true);}}>
              {active ? "Admin Active" : "Admin Test"}
            </button>
          </div>
        )}
      </header>

      {adminOpen && account && (
        <div className="admin-overlay" onClick={busy ? undefined : closeAdmin}>
          <section className="card admin-dialog" role="dialog" aria-modal="true" aria-label="Admin Test" onClick={e=>e.stopPropagation()}>
            <div className="row-between">
              <h2>{active ? "Admin Test active" : "Admin Test"}</h2>
              <button type="button" className="link" disabled={busy} onClick={closeAdmin}>Close</button>
            </div>
            <p className="muted">Local prototype testing only. Unlimited scans and saved history; no payment.</p>
            {adminError && <div className="alert error" role="alert">{adminError}</div>}
            {active ? (
              <div className="admin-exit-actions">
                <button disabled={busy} onClick={e=>changeAdmin(e,"free")}>Exit to Free</button>
                <p className="muted small">Exit to Free, then use the Plan tab to upgrade through demo checkout.</p>
              </div>
            ) : (
              <form onSubmit={e=>changeAdmin(e)}>
                <label className="field">
                  <span>Admin password</span>
                  <input type="password" autoFocus autoComplete="off"
                    value={password}
                    onChange={e=>setPassword(e.target.value)}
                    required maxLength={256}/>
                </label>
                <button className="primary" disabled={busy || !password} type="submit">
                  {busy ? "Activating..." : "Activate Admin Test"}
                </button>
              </form>
            )}
          </section>
        </div>
      )}
      <form action="/auth/logout" method="post" style={{display:"flex",justifyContent:"flex-end",padding:"6px 16px"}}>
        <button type="submit" className="link" style={{color:"#16866b",fontWeight:600}}>Log out</button>
      </form>
      {children}
    </div>
  );
}

function ErrorBanner({ message, onRetry }) {
  return (
    <div className="alert error row-between">
      <span>{message}</span>
      <button className="link" onClick={onRetry}>Retry</button>
    </div>
  );
}
