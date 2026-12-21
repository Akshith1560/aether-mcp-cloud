"use client";
import { MotionConfig } from "motion/react";
import { Toaster, toast } from "sonner";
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
  Terminal,
  ChevronDown,
} from "lucide-react";
import { demo } from "../lib/env";
import { request, respond, methods, type Action } from "../lib/demo";

function Panel({ title, data }: { title: string; data: unknown }) {
  const json = JSON.stringify(data, null, 2);
  async function copy() {
    try {
      await navigator.clipboard.writeText(json);
      toast.success(title + " copied");
    } catch {
      toast.error("Clipboard unavailable. Select the JSON to copy it.");
    }
  }
  return (
    <section>
      <div className="row">
        {title === "Request" ? <ArrowUpRight /> : <ArrowDownLeft />}
        <h2>{title}</h2>
        <small>JSON</small>
        {data !== null && (
          <button aria-label={"Copy " + title} onClick={copy}>
            <Copy />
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
  if (!demo)
    return (
      <main>
        <h1>Demo disabled</h1>
        <p>The live MCP endpoint is unavailable.</p>
      </main>
    );
  return (
    <MotionConfig reducedMotion={prefs.reduced ? "always" : "user"}>
      <Toaster theme="system" position="bottom-center" />
      <main>
        <GlassEffectContainer variant={prefs.glass}>
          <Layers size={28} />
          AetherMCP<span className="mode">Demo mode</span>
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
        </GlassEffectContainer>
        <div className="hero">
          <Mark minimal={prefs.staticLogo || prefs.reduced} />
          <h1>MCP Playground</h1>
          <p>Explore tool calls in a browser-only sandbox.</p>
        </div>
        <article>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              save([{ frame: input, at: Date.now() }, ...history]);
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
            <a
              className="connect-link"
              href="/connect"
              target="_blank"
              rel="noopener noreferrer"
            >
              Connect a client ↗
            </a>
            <span>JSON-RPC 2.0</span>
          </footer>
        </article>
      </main>
    </MotionConfig>
  );
}
