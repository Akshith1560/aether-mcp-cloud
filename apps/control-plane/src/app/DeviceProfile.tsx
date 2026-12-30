"use client";
import { useSyncExternalStore, useRef, useState } from "react";

const key = "AetherMCP.preferences.v1";
function read() {
  try { return localStorage.getItem(key); } catch { return null; }
}
function subscribe(refresh: () => void) {
  window.addEventListener("storage", refresh);
  window.addEventListener(key, refresh);
  return () => {
    window.removeEventListener("storage", refresh);
    window.removeEventListener(key, refresh);
  };
}
export default function DeviceProfile() {
  const dialog = useRef<HTMLDialogElement>(null);
  const stored = useSyncExternalStore(subscribe, read, () => null);
  const [session, setSession] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  let name = "";
  let quiet = false;
  try {
    const data = JSON.parse(session ?? stored ?? "{}");
    if (typeof data?.name === "string") name = data.name.slice(0, 32);
    quiet = data?.quiet === true;
  } catch { /* Ignore malformed settings. */ }
  function save(label: string, reduce: boolean, clear = false) {
    try {
      if (clear) localStorage.removeItem(key);
      else localStorage.setItem(key, JSON.stringify({name: label, quiet: reduce}));
      setSession(null);
      window.dispatchEvent(new Event(key));
      setMessage(clear ? "Profile cleared" : "Saved on this device");
    } catch { setSession(JSON.stringify({name: label, quiet: reduce})); setMessage("Storage unavailable. Changes apply only to this session."); }

  }
  return <>
    {quiet && <style>{"html:root *,html:root *::before,html:root *::after{animation-duration:0.01ms!important;animation-iteration-count:1!important;transition-duration:0.01ms!important;scroll-behavior:auto!important}"}</style>}
    <button type="button" style={{minHeight:44,maxWidth:"100%",overflowWrap:"anywhere",whiteSpace:"normal",border:"1px solid currentColor",color:"inherit",background:"transparent",borderRadius:12,padding:"6px 12px"}} onClick={() => { setMessage(""); dialog.current?.showModal(); }}>
      {name || "Sandbox"} · Profile
    </button>
    <dialog className="device-profile" onClose={e => e.currentTarget.querySelector("form")?.reset()} ref={dialog} aria-label="AetherMCP device profile" style={{position:"fixed",inset:0,margin:"auto",boxSizing:"border-box",width:"min(350px,92vw)",maxHeight:"85dvh",overflow:"auto",padding:20,background:"#faf9f4",color:"#151515",border:"2px solid #3446ad",borderRadius:12,textAlign:"left",font:"16px/1.5 system-ui",textTransform:"none",letterSpacing:0}}>
      <form key={JSON.stringify([name,quiet])} style={{display:"grid",gap:14}} onSubmit={e => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        save(String(data.get("display") || "").trim(),data.has("quiet"));
      }}>
        <strong>AetherMCP profile</strong>
        <span>Preferences stay in this browser. No account required.</span>
        <label>Display name<input name="display" maxLength={32} defaultValue={name} style={{boxSizing:"border-box",display:"block",width:"100%",fontSize:16,minHeight:44,background:"transparent",color:"inherit",border:"1px solid currentColor",padding:8}} /></label>
        <label><input type="checkbox" name="quiet" defaultChecked={quiet}/> Reduce CSS motion</label>
        <button type="submit" style={{background:"#3446ad",color:"#faf9f4",minHeight:44}}>Save preferences</button>
        <span role="status">{message}</span>
        <button type="button" style={{minHeight:44,color:"inherit",background:"transparent"}} onClick={() => save("",false,true)}>Reset preferences</button>
        <button type="button" style={{minHeight:44,color:"inherit",background:"transparent"}} onClick={() => dialog.current?.close()}>Close</button>
      </form>
    </dialog>
  </>;
}
