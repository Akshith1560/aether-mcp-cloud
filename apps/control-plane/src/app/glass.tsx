"use client";
import { useEffect, useState, type ReactNode } from "react";
import { SlidersHorizontal } from "lucide-react";
import { capability } from "../lib/glass/capability";

export function SvgRefractionDefs() {
  return (
    <svg
      width="0"
      height="0"
      aria-hidden="true"
      style={{ position: "absolute" }}
    >
      <defs>
        <filter id="frost" x="0" y="0" width="100%" height="100%">
          <feTurbulence
            type="fractalNoise"
            baseFrequency=".013 .035"
            numOctaves="1"
            result="noise"
          />
          <feDisplacementMap
            in="SourceGraphic"
            in2="noise"
            scale="9"
            xChannelSelector="R"
            yChannelSelector="G"
          />
        </filter>
      </defs>
    </svg>
  );
}
export function LiquidGlassSurface({
  variant,
  children,
}: {
  variant: "regular" | "clear" | "tinted";
  children: ReactNode;
}) {
  const [tier, set] = useState("solid");
  useEffect(() => {
    const update = () => set(capability());
    const queries = [
      "(prefers-reduced-motion: reduce)",
      "(prefers-contrast: more)",
      "(prefers-reduced-transparency: reduce)",
      "(forced-colors: active)",
      "(pointer:fine)",
    ].map((value) => matchMedia(value));
    update();
    queries.forEach((q) => q.addEventListener("change", update));
    return () =>
      queries.forEach((q) => q.removeEventListener("change", update));
  }, []);
  return (
    <header
      data-glass={variant}
      data-tier={tier}
      onPointerMove={(e) => {
        if (tier !== "optical") return;
        const node = e.currentTarget;
        const x = e.clientX - node.getBoundingClientRect().left;
        node.style.setProperty("--rim", x + "px");
      }}
    >
      {children}
    </header>
  );
}

export function GlassEffectContainer({ children }: { children: ReactNode }) {
  const [variant, change] = useState<"regular" | "clear" | "tinted">("regular");
  return (
    <>
      <SvgRefractionDefs />
      <LiquidGlassSurface variant={variant}>
        {children}
        <label className="material" title="Glass appearance">
          <SlidersHorizontal />
          <select
            aria-label="Glass appearance"
            value={variant}
            onChange={(e) => change(e.target.value as typeof variant)}
          >
            <option value="regular">Regular</option>
            <option value="clear">Clear</option>
            <option value="tinted">Tinted</option>
          </select>
        </label>
      </LiquidGlassSurface>
    </>
  );
}
