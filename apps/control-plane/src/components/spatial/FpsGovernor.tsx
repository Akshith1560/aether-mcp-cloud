import { PerformanceMonitor } from "@react-three/drei";
import { useThree } from "@react-three/fiber";
export function FpsGovernor() {
  const setDpr = useThree((s) => s.setDpr);
  return (
    <PerformanceMonitor
      bounds={() => [45, 58]}
      onDecline={() => setDpr(1)}
      onFallback={() => setDpr(1)}
    />
  );
}
