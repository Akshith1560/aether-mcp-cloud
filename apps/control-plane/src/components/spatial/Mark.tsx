"use client";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { Rotate3D, X } from "lucide-react";
function Plates() {
  return (
    <div className="plates" aria-hidden="true">
      <i />
      <i />
      <i />
    </div>
  );
}
const Scene = dynamic(() => import("./Scene"), { ssr: false, loading: Plates });
export function Mark({ minimal }: { minimal: boolean }) {
  const [active, setActive] = useState(false);
  const [enabled, enable] = useState(false);
  const [failed, fail] = useState(false);
  useEffect(() => {
    const query = matchMedia(
      "(prefers-reduced-motion: no-preference) and (prefers-contrast: no-preference)",
    );
    const update = () => {
      enable(
        query.matches &&
          navigator.hardwareConcurrency >= 4 &&
          "WebGL2RenderingContext" in window,
      );
      if (!query.matches) setActive(false);
    };
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return (
    <div className="mark">
      {!minimal && active && !failed ? (
        <Scene fallback={<Plates />} />
      ) : (
        <Plates />
      )}
      {!minimal && enabled && !failed && (
        <button
          type="button"
          title={active ? "Show static logo" : "Rotate logo in 3D"}
          aria-label={active ? "Show static logo" : "Rotate logo in 3D"}
          onClick={() => {
            if (!active) {
              const gl = document
                .createElement("canvas")
                .getContext("webgl2", { failIfMajorPerformanceCaveat: true });
              if (!gl) {
                fail(true);
                return;
              }
              gl.getExtension("WEBGL_lose_context")?.loseContext();
            }
            setActive(!active);
          }}
        >
          {active ? <X /> : <Rotate3D />}
        </button>
      )}
      {failed && <small role="status">3D unavailable</small>}
    </div>
  );
}
