"use client";
import { useState } from "react";
import { connect, type Tool } from "../lib/live";
import "./live.css";

export default function Live() {
  const [client, setClient] = useState<ReturnType<typeof connect>>();
  const [tools, setTools] = useState<Tool[]>([]);
  const [index, choose] = useState(0);
  const [args, edit] = useState("{}");
  const [reply, show] = useState<unknown>(null);
  const [status, update] = useState("Disconnected");
  const [busy, wait] = useState(false);
  const tool = tools[index];
  function reset() {
    setClient(undefined); setTools([]); choose(0); edit("{}"); show(null); update("Disconnected");
  }
  return <main className="site-shell live">
    <header><strong>AetherMCP Cloud</strong><span role="status">{status}</span></header>
    <h1>Live <em>playground</em></h1>
    <p>Requests run on this server. Your key stays in memory until you disconnect or reload.</p>
    {!client ? <form className="workbench-card" onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const next = connect(String(new FormData(form).get("token")).trim());
      form.reset(); wait(true); update("Connecting…");
      try {
        const catalog = await next.list();
        setTools(catalog); setClient(next); update(catalog.length + " tools available");
      } catch { update("Connection failed. Check the key and server."); }
      finally { wait(false); }
    }}>
      <label>Bearer key<input name="token" type="password" required autoComplete="off" maxLength={4096} /></label>
      <button className="editorial-button" disabled={busy}>Connect</button>
    </form> : <>
      <button disabled={busy} onClick={reset}>Disconnect</button>
      {tool && <div className="live-grid">
        <form className="workbench-card" onSubmit={async event => {
          event.preventDefault(); show(null);
          let input;
          try {
            input = JSON.parse(args);
            if (!input || typeof input !== "object" || Array.isArray(input)) throw Error();
          } catch { update("Enter a JSON object."); return; }
          wait(true); update("Running…");
          try {
            const result = await client.call(tool.name, input);
            show(result); update(result.isError ? "Tool returned an error" : "Request complete");
          } catch { update("Request failed. Reconnect or check permissions."); }
          finally { wait(false); }
        }}>
          <label>Tool<select disabled={busy} value={index} onChange={event => {
            choose(Number(event.target.value)); edit("{}"); show(null); update("Connected");
          }}>{tools.map((item,i) => <option value={i} key={item.name}>{item.name}</option>)}</select></label>
          <p>{tool.description}</p>
          <details><summary>Input schema</summary><pre>{JSON.stringify(tool.inputSchema,null,2)}</pre></details>
          <label>Arguments (JSON)<textarea spellCheck={false} disabled={busy} value={args} onChange={e => edit(e.target.value)} /></label>
          <button className="editorial-button" disabled={busy}>Run tool</button>
        </form>
        <section className="workbench-card"><h2>Response</h2><pre>{reply ? JSON.stringify(reply,null,2) : "Run a tool to see its response."}</pre></section>
      </div>}
    </>}
  </main>;
}
