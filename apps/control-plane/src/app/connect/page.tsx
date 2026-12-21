"use client";
import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, Copy, Download, Layers } from "lucide-react";
import { clients, generate, type Client } from "../../lib/connect";

export default function Connect() {
  const [client, choose] = useState<Client>("OpenAI Codex");
  const [url, write] = useState("");
  const [feedback, set] = useState("");
  const result = generate(client, url);
  return (
    <main className="connect">
      <header>
        <Layers />
        AetherMCP
        <Link href="/">
          <ArrowLeft />
          Playground
        </Link>
      </header>
      <div className="hero">
        <h1>Connect a client</h1>
        <p>
          Generate settings for your own server. This demo never contacts the
          endpoint.
        </p>
      </div>
      <article>
        <div className="clients">
          {clients.map((c) => (
            <button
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
        {result && (
          <>
            <h2>{result.file}</h2>
            <pre tabIndex={0}>{result.content}</pre>
            <p>{result.note}</p>
            <div className="actions">
              <button
                className="run"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(result.content);
                    set("Copied");
                  } catch {
                    set(
                      "Clipboard unavailable. Select the text above to copy it.",
                    );
                  }
                }}
              >
                <Copy />
                Copy
              </button>
              {result.file !== "Terminal" && (
                <a
                  download={result.file}
                  href={
                    "data:text/plain;charset=utf-8," +
                    encodeURIComponent(result.content)
                  }
                >
                  <Download />
                  Download
                </a>
              )}
            </div>
          </>
        )}
        <div role="status">{feedback}</div>
      </article>
    </main>
  );
}
