"use client";
import { Mark } from "../components/spatial/Mark";
import { GlassEffectContainer } from "./glass";
import { useState } from "react";
import {
  Layers,
  Play,
  Copy,
  Check,
  ArrowUpRight,
  ArrowDownLeft,
  History,
  X,
  Terminal,
  ChevronDown,
} from "lucide-react";
import { demo } from "../lib/env";
import { request, respond, methods, type Action } from "../lib/demo";

function Panel({ title, data }: { title: string; data: unknown }) {
  const [status, set] = useState("");
  const json = JSON.stringify(data, null, 2);
  async function copy() {
    try {
      await navigator.clipboard.writeText(json);
      set("Copied");
    } catch {
      set("Select text to copy");
    }
    setTimeout(() => set(""), 1800);
  }
  return (
    <section>
      <div className="row">
        {title === "Request" ? <ArrowUpRight /> : <ArrowDownLeft />}
        <h2>{title}</h2>
        <small>JSON</small>
        {data !== null && (
          <button aria-label={"Copy " + title} onClick={copy}>
            {status || <Copy />}
          </button>
        )}
      </div>
      {data === null ? (
        <p>Run a request to see its response.</p>
      ) : (
        <pre tabIndex={0}>
          {json.split(/("(?:[^"\\]|\\.)*")/g).map((part, i, parts) => (
            <span
              key={i}
              className={
                i % 2 ? (parts[i + 1]?.startsWith(":") ? "key" : "str") : ""
              }
            >
              {part}
            </span>
          ))}
        </pre>
      )}
    </section>
  );
}
export default function Home() {
  const [action, choose] = useState<Action>("system.echo"),
    [message, write] = useState("Hello, Aether!"),
    [history, save] = useState<ReturnType<typeof request>[]>([]),
    [open, toggle] = useState(false);
  const [last, show] = useState<ReturnType<typeof request> | null>(null);
  const input = request(action, message, history.length + 1);
  if (!demo)
    return (
      <main>
        <h1>Demo disabled</h1>
        <p>The live MCP endpoint is unavailable.</p>
      </main>
    );
  return (
    <main>
      <GlassEffectContainer>
        <Layers size={28} />
        AetherMCP<span className="mode">Demo mode</span>
        <button
          aria-expanded={open}
          onClick={() => toggle(!open)}
          aria-label="Request history"
        >
          {open ? <X /> : <History />}
          <span>History</span>
        </button>
      </GlassEffectContainer>
      {open && (
        <aside>
          <h2>Request history</h2>
          {!history.length && <p>No requests yet.</p>}
          {history
            .map((item) => (
              <button
                key={item.id}
                onClick={() => {
                  show(item);
                  choose(item.params?.name ?? "tools/list");
                  write(item.params?.arguments.message ?? "");
                  toggle(false);
                }}
              >
                #{item.id} · {item.params?.name ?? item.method}
              </button>
            ))
            .reverse()}
        </aside>
      )}
      <div className="hero">
        <Mark />
        <h1>MCP Playground</h1>
        <p>Explore tool calls in a browser-only sandbox.</p>
      </div>
      <article>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save([...history, input]);
            show(input);
          }}
        >
          <label>
            <Terminal />
            <select
              aria-label="Operation"
              value={action}
              onChange={(e) => {
                choose(e.target.value as Action);
                show(null);
              }}
            >
              {methods.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            <ChevronDown />
          </label>
          {action === "system.echo" && (
            <input
              aria-label="Message"
              value={message}
              maxLength={512}
              onChange={(e) => {
                write(e.target.value);
                show(null);
              }}
            />
          )}
          <button className="run">
            <Play size={16} fill="currentColor" />
            Run request
          </button>
        </form>
        <div className="panels">
          <Panel title="Request" data={last ?? input} />
          <Panel title="Response" data={last ? respond(last) : null} />
        </div>
        <footer role="status">
          {last ? (
            <>
              <Check />
              Request #{last.id} completed
            </>
          ) : (
            "Ready to run"
          )}
          <span>JSON-RPC 2.0</span>
        </footer>
      </article>
    </main>
  );
}
