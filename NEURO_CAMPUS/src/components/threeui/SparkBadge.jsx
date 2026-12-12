// ThreeUI SparkBadge (MIT, github.com/MengTo/threeui) – src/shaders/spark-badge/SparkBadge.tsx
// Ported to JSX. Keeps iframe mounted so the badge never blanks out, and pauses via controls when tab is hidden.
import { useEffect, useRef, useState } from "react";
import "./spark-badge.css";

export function SparkBadge({
  className = "",
  sourceUrl = "/spark-badge.html",
  speed = 1, particleAmount = 1, rainAmount = 1, turbulence = 1, spread = 1,
}) {
  const frameRef = useRef(null);
  const [ready, setReady] = useState(false);
  const [visible, setVisible] = useState(() =>
    typeof document === "undefined" ? true : document.visibilityState !== "hidden"
  );

  useEffect(() => {
    const sync = () => setVisible(document.visibilityState !== "hidden");
    document.addEventListener("visibilitychange", sync);
    return () => document.removeEventListener("visibilitychange", sync);
  }, []);

  useEffect(() => {
    if (!ready) return;
    frameRef.current?.contentWindow?.postMessage(
      {
        type: "spark-badge-controls",
        controls: { speed: visible ? speed : 0, particleAmount, rainAmount, turbulence, spread },
      },
      "*"
    );
  }, [ready, visible, speed, particleAmount, rainAmount, turbulence, spread]);

  return (
    <div
      className={`spark-badge${className ? ` ${className}` : ""}`}
      data-state={!visible ? "paused" : ready ? "ready" : "loading"}
      data-variant="badge"
    >
      <iframe
        ref={frameRef}
        className={`spark-badge__frame${ready ? " is-ready" : ""}`}
        aria-label="Animated SVVV credential badge"
        src={sourceUrl}
        sandbox="allow-scripts"
        loading="eager"
        onLoad={() => setReady(true)}
      />
    </div>
  );
}

export default SparkBadge;
