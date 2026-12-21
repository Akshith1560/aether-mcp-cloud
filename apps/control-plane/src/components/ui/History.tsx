import { useState } from "react";
import { Drawer } from "vaul";
import { History, X } from "lucide-react";
import { motion } from "motion/react";
import { appear } from "../../lib/presets";
import { countRequests, timestamp } from "../../lib/format";
import type { request } from "../../lib/demo";
export type Frame = ReturnType<typeof request>;
export type Entry = { frame: Frame; at: number };
export function HistorySheet({
  entries,
  restore,
}: {
  entries: Entry[];
  restore: (frame: Frame) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, filter] = useState("");
  const [now, setNow] = useState(0);
  const [limit, more] = useState(30);
  const matches = entries.filter(({ frame }) =>
    [
      frame.id,
      frame.params?.name ?? frame.method,
      frame.params?.arguments.message,
    ]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  return (
    <Drawer.Root
      open={open}
      onOpenChange={(v) => {
        if (v) {
          setNow(Date.now());
          filter("");
          more(30);
        }
        setOpen(v);
      }}
      autoFocus
    >
      <Drawer.Trigger aria-label="Request history">
        <History />
        <span>History</span>
      </Drawer.Trigger>
      <Drawer.Portal>
        <Drawer.Overlay className="veil" />
        <Drawer.Content className="sheet">
          <Drawer.Handle />
          <div className="sheet-heading">
            <Drawer.Title>Request history</Drawer.Title>
            <Drawer.Close aria-label="Close history">
              <X />
            </Drawer.Close>
          </div>
          <Drawer.Description>
            {countRequests(entries.length)} in this tab. Choose one to restore
            it.
          </Drawer.Description>
          <input
            type="search"
            aria-label="Search history"
            value={query}
            placeholder="Search by tool, message or ID"
            onChange={(e) => {
              filter(e.target.value);
              more(30);
            }}
          />
          <motion.div {...appear} className="results">
            {!matches.length && (
              <p>
                {entries.length ? "No matching requests." : "No requests yet."}
              </p>
            )}
            {matches.slice(0, limit).map(({ frame, at }) => (
              <button
                key={frame.id}
                onClick={() => {
                  restore(frame);
                  setOpen(false);
                }}
              >
                <span>
                  #{frame.id} · {frame.params?.name ?? frame.method}
                </span>
                <time dateTime={new Date(at).toISOString()}>
                  {timestamp(at, now)}
                </time>
              </button>
            ))}
            {matches.length > limit && (
              <button onClick={() => more(limit + 30)}>Show more</button>
            )}
          </motion.div>
        </Drawer.Content>
      </Drawer.Portal>
    </Drawer.Root>
  );
}
