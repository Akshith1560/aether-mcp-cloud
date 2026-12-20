import { Canvas, useFrame, useThree } from "@react-three/fiber";
import {
  Environment,
  Lightformer,
  RoundedBox,
  OrbitControls,
} from "@react-three/drei";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Group, MathUtils } from "three";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { FpsGovernor } from "./FpsGovernor";

function Sculpture() {
  const ref = useRef<Group>(null);
  const invalidate = useThree((s) => s.invalidate);
  const [dark, setDark] = useState(false);
  const scroll = useRef({ turn: 0 });
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme:dark)");
    const theme = () => setDark(media.matches);
    theme();
    media.addEventListener("change", theme);
    gsap.registerPlugin(ScrollTrigger);
    const tween = gsap.to(scroll.current, {
      turn: 0.7,
      ease: "none",
      onUpdate: () => invalidate(),
      scrollTrigger: {
        trigger: ".hero",
        start: "top 20%",
        end: "bottom top",
        scrub: 0.3,
      },
    });
    return () => {
      media.removeEventListener("change", theme);
      tween.scrollTrigger?.kill();
      tween.kill();
    };
  }, [invalidate]);
  useFrame(({ pointer }, dt) => {
    const group = ref.current;
    if (!group) return;
    const target = pointer.x * 0.15 + scroll.current.turn;
    group.rotation.y = MathUtils.damp(
      group.rotation.y,
      target,
      9,
      Math.min(dt, 0.05),
    );
    if (Math.abs(group.rotation.y - target) > 0.001) invalidate();
  });
  return (
    <>
      <Environment resolution={256} frames={1} key={String(dark)}>
        <Lightformer
          position={[0, 4, 0]}
          rotation-x={Math.PI / 2}
          scale={[8, 6, 1]}
          intensity={dark ? 3 : 5}
        />
        <Lightformer
          position={[0, 0, -4]}
          scale={[6, 4, 1]}
          intensity={3}
          color="#80cdff"
        />
        <Lightformer
          position={[-4, 0, 0]}
          rotation-y={Math.PI / 2}
          scale={[3, 8, 1]}
          intensity={5}
        />
      </Environment>
      <directionalLight position={[4, 6, 3]} intensity={2} />
      <group ref={ref} onPointerMove={() => invalidate()}>
        {["#193cd2", "#498cff", "#a2ebff"].map((color, i) => (
          <RoundedBox
            key={color}
            args={[2.45, 0.21, 2.45]}
            radius={0.1}
            smoothness={4}
            position={[0, (i - 1) * 0.59, 0]}
          >
            <meshPhysicalMaterial
              color={color}
              metalness={0.15}
              roughness={0.14}
              clearcoat={1}
              transmission={i * 0.24}
              thickness={0.4}
              ior={1.48}
            />
          </RoundedBox>
        ))}
      </group>
      <OrbitControls
        enableZoom={false}
        enablePan={false}
        enableDamping
        minPolarAngle={0.4}
        maxPolarAngle={1.45}
      />
      <FpsGovernor />
    </>
  );
}
export default function Scene({ fallback }: { fallback: ReactNode }) {
  return (
    <Canvas
      frameloop="demand"
      dpr={[1, 1.5]}
      camera={{ position: [4, 4, 5], fov: 31 }}
      fallback={fallback}
    >
      <Sculpture />
    </Canvas>
  );
}
