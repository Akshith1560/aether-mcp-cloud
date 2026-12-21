import { useEffect, useState, useRef } from "react";
import { Search, SlidersHorizontal } from "lucide-react";
import { Dialog, IconButton, Switch, Slider } from "./Controls";
import { methods, type Action } from "../../lib/demo";

export const defaults = {
  theme: "system",
  glass: "regular" as "regular" | "clear" | "tinted",
  size: 14,
  reduced: false,
  staticLogo: false,
};
type Preferences = typeof defaults;
export function Commands({
  prefs,
  update,
  select,
}: {
  prefs: Preferences;
  update: (p: Preferences) => void;
  select: (a: Action) => void;
}) {
  const [view, set] = useState<"commands" | "settings" | null>(null);
  const [query, filter] = useState("");
  const opener = useRef<HTMLElement | null>(null);
  const close = () => set(null);
  useEffect(() => {
    if (!view && opener.current) {
      const target = opener.current;
      opener.current = null;
      if (target.isConnected) target.focus();
    }
  }, [view]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key.toLowerCase() === "k" &&
        !e.repeat
      ) {
        if (document.querySelector("[data-vaul-drawer]")) return;
        e.preventDefault();
        if (!opener.current && document.activeElement instanceof HTMLElement)
          opener.current = document.activeElement;
        filter("");
        set((v) => (v === "commands" ? null : "commands"));
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const commands = [
    ...methods.map((name) => ({
      name,
      run: () => {
        select(name);
        close();
      },
    })),
    { name: "Control Center", run: () => set("settings") },
  ].filter((item) =>
    item.name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <>
      <IconButton
        label="Search commands"
        aria-keyshortcuts="Control+k Meta+k"
        onClick={(event) => {
          opener.current = event.currentTarget;
          filter("");
          set("commands");
        }}
      >
        <Search />
      </IconButton>
      <IconButton
        label="Control Center"
        onClick={(event) => {
          opener.current = event.currentTarget;
          set("settings");
        }}
      >
        <SlidersHorizontal />
      </IconButton>
      {view === "commands" && (
        <Dialog title="Commands" close={close}>
          <input
            type="search"
            aria-label="Search tools and commands"
            placeholder="Search tools and commands"
            value={query}
            onChange={(e) => filter(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing) {
                e.preventDefault();
                commands[0]?.run();
              }
            }}
          />
          <div className="results">
            {commands.map((item) => (
              <button key={item.name} onClick={item.run}>
                {item.name}
              </button>
            ))}
            {!commands.length && <p>No matching commands.</p>}
          </div>
        </Dialog>
      )}
      {view === "settings" && (
        <Dialog title="Control Center" close={close}>
          <label>
            Theme
            <select
              value={prefs.theme}
              onChange={(e) => update({ ...prefs, theme: e.target.value })}
            >
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </label>
          <label>
            Glass appearance
            <select
              value={prefs.glass}
              onChange={(e) =>
                update({
                  ...prefs,
                  glass: e.target.value as Preferences["glass"],
                })
              }
            >
              <option value="regular">Regular</option>
              <option value="clear">Clear</option>
              <option value="tinted">Tinted</option>
            </select>
          </label>
          <Slider
            label={"JSON " + prefs.size + " px"}
            min={14}
            max={22}
            value={prefs.size}
            onChange={(e) => update({ ...prefs, size: Number(e.target.value) })}
          />
          <Switch
            label="Reduce motion"
            checked={prefs.reduced}
            onChange={(reduced) => update({ ...prefs, reduced })}
          />
          <Switch
            label="Static logo"
            checked={prefs.staticLogo}
            onChange={(staticLogo) => update({ ...prefs, staticLogo })}
          />
          <button onClick={() => update(defaults)}>Reset settings</button>
        </Dialog>
      )}
    </>
  );
}
