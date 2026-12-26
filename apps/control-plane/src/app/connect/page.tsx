"use client";
import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, Copy, Download, Layers } from "lucide-react";
import { clients, generate, type Client } from "../../lib/connect";

export default function Connect() {
  const [client, choose] = useState<Client>("OpenAI Codex");
  const [url, write] = useState("");
  const [feedback, set] = useState("");
  const result = generate(client, url);
  return (
    <main className="site-shell connect connect-page">
      <header className="site-nav connect-nav">
        <Link className="site-brand" href="/">
          <Layers size={25} aria-hidden="true" />
          <span>AetherMCP</span>
          <span className="mode">Cloud</span>
        </Link>
        <nav className="primary-nav" aria-label="Main navigation">
          <Link href="/#capabilities">Platform</Link>
          <Link href="/#playground">Playground</Link>
          <Link href="/connect" aria-current="page">Connect</Link>
        </nav>
        <Link className="back-link" href="/">
          <ArrowLeft aria-hidden="true" />
          Playground
        </Link>
      </header>

      <section className="hero connect-intro" aria-labelledby="connect-title">
        <div>
          <p className="eyebrow">AETHERMCP CLOUD <span>·</span> CLIENT SETUP</p>
          <h1 id="connect-title">Connect a <em>client</em></h1>
          <p className="hero-lead">Generate settings for your own server. This demo never contacts the endpoint.</p>
        </div>
        <div className="connect-index" aria-hidden="true">02<span>/</span>02</div>
      </section>

      <div className="connect-grid">
        <article className="connect-form-card">
          <div className="form-card-heading">
            <div>
              <p className="eyebrow">01 / CONFIGURATION</p>
              <h2>Prepare your settings</h2>
            </div>
            <span className="offline-tag"><i aria-hidden="true" /> OFFLINE GENERATOR</span>
          </div>
          <div className="field-group">
            <span className="field-label">Choose a client</span>
            <div className="clients" role="group" aria-label="Choose a client">
              {clients.map((c) => (
                <button
                  type="button"
                  key={c}
                  aria-pressed={c === client}
                  onClick={() => {
                    choose(c);
                    set("");
                  }}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>
          <div className="field-group host-group">
            <label htmlFor="host">HTTPS server URL</label>
            <input
              id="host"
              type="url"
              placeholder="https://example.com/mcp"
              autoComplete="off"
              spellCheck={false}
              value={url}
              aria-describedby="hint"
              aria-invalid={!!url && !result}
              onChange={(e) => {
                write(e.target.value);
                set("");
              }}
            />
            <p id="hint">
              {url && !result
                ? "Enter an HTTPS origin or /mcp URL without credentials, query or fragment."
                : "Use a trusted host. Do not enter a token."}
            </p>
          </div>
          {result && (
            <div className="generated-output">
              <div className="output-heading">
                <div>
                  <p className="eyebrow">02 / GENERATED TEMPLATE</p>
                  <h3>{result.file}</h3>
                </div>
                <span className="output-ready"><i aria-hidden="true" /> READY</span>
              </div>
              <pre tabIndex={0}>{result.content}</pre>
              <p className="output-note">{result.note}</p>
              <div className="actions">
                <button
                  className="run"
                  type="button"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(result.content);
                      set("Copied");
                    } catch {
                      set("Clipboard unavailable. Select the text above to copy it.");
                    }
                  }}
                >
                  <Copy aria-hidden="true" />
                  Copy
                </button>
                {result.file !== "Terminal" && (
                  <a
                    download={result.file}
                    href={"data:text/plain;charset=utf-8," + encodeURIComponent(result.content)}
                  >
                    <Download aria-hidden="true" />
                    Download
                  </a>
                )}
              </div>
              <div className="feedback-message" role="status" aria-live="polite">{feedback}</div>
            </div>
          )}
        </article>

        <aside className="connect-aside" aria-labelledby="setup-note-title">
          <div className="aside-number">AETHERMCP CLOUD <span>·</span> 02</div>
          <h2 id="setup-note-title">Your settings<br /><em>stay yours.</em></h2>
          <p>The generator runs entirely in the loaded tab. It does not probe the host, issue credentials or configure an account.</p>
          <div className="setup-steps">
            <div><span>01</span><p>Choose the client you want to configure.</p></div>
            <div><span>02</span><p>Enter the HTTPS address of a server you trust.</p></div>
            <div><span>03</span><p>Review the generated template before using it.</p></div>
          </div>
          <Link className="aside-link" href="/">
            <ArrowRight aria-hidden="true" /> Back to the playground
          </Link>
        </aside>
      </div>

      <footer className="site-footer connect-footer" role="contentinfo">
        <div className="footer-main">
          <Link className="footer-brand" href="/">
            <Layers size={25} aria-hidden="true" /> AetherMCP
          </Link>
          <p>A cloud-native Model Context Protocol platform for remote AI clients.</p>
          <span className="footer-note">Client templates are for your review before use.</span>
        </div>
        <nav className="footer-links" aria-label="Footer navigation">
          <Link href="/#capabilities">Platform</Link>
          <Link href="/#playground">Playground</Link>
          <Link href="/connect">Connect a client</Link>
        </nav>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} AetherMCP Cloud</span>
          <Link href="/">Back to playground ↑</Link>
        </div>
      </footer>
    </main>
  );
}
