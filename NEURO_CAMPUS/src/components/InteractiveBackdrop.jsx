// src/components/InteractiveBackdrop.jsx
// Subtle dot grid + a soft light that follows the pointer. Pure CSS vars, no canvas.
import { useEffect, useRef } from "react";

export default function InteractiveBackdrop() {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0, tx = innerWidth / 2, ty = innerHeight / 3, x = tx, y = ty;
    const move = (e) => { tx = e.clientX; ty = e.clientY; if (!raf) raf = requestAnimationFrame(tick); };
    const tick = () => {
      x += (tx - x) * 0.12; y += (ty - y) * 0.12;          // eased follow
      el.style.setProperty("--mx", `${x}px`);
      el.style.setProperty("--my", `${y}px`);
      raf = Math.abs(tx - x) + Math.abs(ty - y) > 0.5 ? requestAnimationFrame(tick) : 0;
    };
    addEventListener("pointermove", move, { passive: true });
    return () => { removeEventListener("pointermove", move); cancelAnimationFrame(raf); };
  }, []);

  return <div ref={ref} className="nc-backdrop" aria-hidden="true" />;
}
