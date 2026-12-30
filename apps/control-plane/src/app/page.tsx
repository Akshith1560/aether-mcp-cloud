"use client";
import DeviceProfile from "./DeviceProfile";
import Live from "./live";
import { MotionConfig } from "motion/react";
import { Toaster, toast } from "sonner";
import Link from "next/link";
import { HistorySheet, type Entry } from "../components/ui/History";
import { Mark } from "../components/spatial/Mark";
import { GlassEffectContainer } from "./glass";
import { Commands, defaults } from "../components/ui/Commands";
import { useEffect, useState } from "react";
import {
  Layers,
  Play,
  Copy,
  Check,
  ArrowUpRight,
  ArrowDownLeft,
  ArrowRight,
  Terminal,
  ChevronDown,
} from "lucide-react";
import { demo } from "../lib/env";
import { request, respond, methods, type Action } from "../lib/demo";

function Panel({ title, data }: { title: string; data: unknown }) {
  const json = JSON.stringify(data, null, 2);
  const [receipt, setReceipt] = useState<{ json: string } | null>(null);
  useEffect(() => {
    if (!receipt) return;
    const timer = window.setTimeout(() => setReceipt(null), 1600);
    return () => window.clearTimeout(timer);
  }, [receipt]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(json);
      setReceipt({ json });
      toast.success(title + " copied");
    } catch {
      setReceipt(null);
      toast.error("Clipboard unavailable. Select the JSON to copy it.");
    }
  }
  return (
    <section className="rpc-panel">
      <div className="row">
        {title === "Request" ? <ArrowUpRight /> : <ArrowDownLeft />}
        <h3>{title}</h3>
        <small>JSON</small>
        {data !== null && (
          <button className="rpc-copy" data-copied={receipt?.json === json}
            aria-label={"Copy " + title} onClick={copy}>
            {receipt?.json === json ? <Check /> : <Copy />}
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
  const [prefs, update] = useState(defaults);
  useEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = prefs.theme;
    root.dataset.motion = prefs.reduced ? "reduce" : "system";
    root.style.setProperty("--json-size", prefs.size + "px");
  }, [prefs]);
  const [action, choose] = useState<Action>("system.echo"),
    [message, write] = useState("Hello, Aether!"),
    [history, save] = useState<Entry[]>([]);
  const [last, show] = useState<ReturnType<typeof request> | null>(null);
  const input = request(action, message, history.length + 1);
  if (!demo) return <Live />;
  return (
    <MotionConfig reducedMotion={prefs.reduced ? "always" : "user"}>
      <Toaster theme="system" position="bottom-center" />
      <main className="site-shell">
        <GlassEffectContainer variant={prefs.glass}>
          <Link className="site-brand" href="/">
            <Layers size={25} aria-hidden="true" />
            <span>AetherMCP</span>
            <span className="mode">Cloud</span>
          </Link>
          <nav className="primary-nav" aria-label="Main navigation">
            <a href="#capabilities">Platform</a>
            <a href="#playground">Playground</a>
            <Link href="/connect">Connect</Link>
          </nav>
          <div className="nav-tools">
            <HistorySheet
              entries={history}
              restore={(item) => {
                show(item);
                choose(item.params?.name ?? "tools/list");
                write(item.params?.arguments.message ?? "");
              }}
            />
            <Commands
              prefs={prefs}
              update={update}
              select={(value) => {
                choose(value);
                show(null);
              }}
            />
          </div>
        </GlassEffectContainer>

        <section className="hero hero-editorial" aria-labelledby="hero-title">
          <div className="hero-copy">
            <p className="eyebrow">AETHERMCP CLOUD <span>·</span> BROWSER SANDBOX</p>
            <h1 id="hero-title"><span>MCP</span> <em>Playground</em></h1>
            <p className="hero-lead">Explore tool calls in a browser-only sandbox.</p>
            <p className="hero-note">Compose a request, inspect the JSON-RPC exchange, and try the client setup flow—all with simulated sample data.</p>
            <a className="editorial-button" href="#playground">
              Explore the playground <ArrowRight size={17} aria-hidden="true" />
            </a>
            <div className="hero-meta" aria-label="Sandbox details">
              <span><i aria-hidden="true" /> Runs in this browser</span>
              <span>JSON-RPC 2.0</span>
            </div>
          </div>
          <Mark minimal={prefs.staticLogo || prefs.reduced} />
        </section>

        <section className="capability-section" id="capabilities" aria-labelledby="capability-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">A SMALL, SAFE PLACE TO EXPLORE</p>
              <h2 id="capability-title">Everything in view.<br /><em>Nothing sent away.</em></h2>
            </div>
            <p className="section-intro">A browser-only sandbox for exploring the shape of an MCP conversation before you connect a client.</p>
          </div>
          <div className="capability-grid">
            <article className="capability-card">
              <span className="card-index">01 / TRY</span>
              <div className="card-mark" aria-hidden="true"><Terminal /></div>
              <h3>Explore tool calls</h3>
              <p>Try system.echo and tools/list with sample data in an interactive browser sandbox.</p>
              <a href="#playground">Open the request lab <ArrowRight size={15} /></a>
            </article>
            <article className="capability-card">
              <span className="card-index">02 / REVIEW</span>
              <div className="card-mark" aria-hidden="true"><Check /></div>
              <h3>Keep the exchange close</h3>
              <p>Inspect request and response frames side by side, then search or restore history in this tab.</p>
              <a href="#playground">View the workspace <ArrowRight size={15} /></a>
            </article>
            <article className="capability-card">
              <span className="card-index">03 / CONNECT</span>
              <div className="card-mark" aria-hidden="true"><Layers /></div>
              <h3>Prepare a client</h3>
              <p>Generate a settings template for your own trusted server. The demo never contacts it.</p>
              <Link href="/connect">Set up a client <ArrowRight size={15} /></Link>
            </article>
          </div>
        </section>

        <section className="playground-section" id="playground" aria-labelledby="playground-title">
          <div className="playground-heading">
            <div>
              <p className="eyebrow">01 / REQUEST WORKSPACE</p>
              <h2 id="playground-title">Make a request.<br /><em>See every frame.</em></h2>
            </div>
            <p>Choose an operation and run the local simulation. No live MCP endpoint is connected.</p>
          </div>
          <article className="workbench-card">
            <div className="workbench-topline">
              <span><i aria-hidden="true" /> LOCAL SIMULATION</span>
              <span>SESSION ONLY <b>·</b> NO CREDENTIALS</span>
            </div>
            <form
              className="request-form"
              onSubmit={(e) => {
                e.preventDefault();
                save([{ frame: input, at: Date.now() }, ...history]);
                show(input);
              }}
            >
              <label className="operation-select">
                <span className="operation-label">Operation</span>
                <Terminal aria-hidden="true" />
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
                <ChevronDown aria-hidden="true" />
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
              <button className="run" type="submit">
                <Play size={16} fill="currentColor" aria-hidden="true" />
                Run request
              </button>
            </form>
            <div className="panels">
              <Panel title="Request" data={last ?? input} />
              <Panel title="Response" data={last ? respond(last) : null} />
            </div>
            <div className="workbench-status" role="status">
              <span className="matrix-signal" aria-hidden="true" key={last?.id ?? "idle"}>
                {(last
                  ? ["0000000", "0000001", "0000010", "1000100", "0101000", "0010000", "0000000"]
                  : ["0001000", "0000100", "0000010", "1111111", "0000010", "0000100", "0001000"]
                ).join("").split("").map((dot, index) => (
                  <i key={index} data-lit={dot} style={{ animationDelay: (index % 7) * 35 + "ms" }} />
                ))}
              </span>
              {last ? (
                <>
                  <span>Request #{last.id} completed</span>
                </>
              ) : (
                <>
                  <span>Ready to run</span>
                </>
              )}
              <Link className="connect-link" href="/connect">
                Connect a client <ArrowUpRight aria-hidden="true" />
              </Link>
              <span className="protocol-label">JSON-RPC 2.0</span>
            </div>
          </article>
          <p className="workbench-caption">Responses are simulated in your browser. Use sample data only; never paste credentials or private information.</p>
        </section>

        <footer className="site-footer" role="contentinfo">
          <div className="footer-main">
            <Link className="footer-brand" href="/">
              <Layers size={25} aria-hidden="true" /> AetherMCP
            </Link>
            <p>A cloud-native Model Context Protocol platform for remote AI clients.</p>
            <span className="footer-note">This playground is a browser simulation.</span>
          <DeviceProfile />
          </div>
          <nav className="footer-links" aria-label="Footer navigation">
            <a href="#capabilities">Platform</a>
            <a href="#playground">Playground</a>
            <Link href="/connect">Connect a client</Link>
          </nav>
          <div className="footer-bottom">
            <span>© {new Date().getFullYear()} AetherMCP Cloud</span>
            <a href="#hero-title">Back to top ↑</a>
          </div>
        </footer>
      </main>
    </MotionConfig>
  );
}
