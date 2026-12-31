import { Maximize2, Minimize2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

/** Full screen for one element: the browser’s Fullscreen API, or a fixed overlay where it is not available. Esc leaves. */
export function useFullscreen() {
  const ref = useRef(null);
  const [on, setOn] = useState(false);
  useEffect(() => {
    const sync = () => setOn((v) => (document.fullscreenElement ? document.fullscreenElement === ref.current : ref.current?.classList.contains("fs-fallback") ? v : false));
    document.addEventListener("fullscreenchange", sync);
    const esc = (e) => { if (e.key === "Escape" && ref.current?.classList.contains("fs-fallback")) { ref.current.classList.remove("fs-fallback"); document.body.style.overflow = ""; setOn(false); } };
    window.addEventListener("keydown", esc);
    return () => { document.removeEventListener("fullscreenchange", sync); window.removeEventListener("keydown", esc); };
  }, []);
  const toggle = useCallback(async () => {
    const el = ref.current;
    if (!el) return;
    if (document.fullscreenElement) { await document.exitFullscreen(); return; }
    if (el.classList.contains("fs-fallback")) { el.classList.remove("fs-fallback"); document.body.style.overflow = ""; setOn(false); return; }
    try { if (el.requestFullscreen) { await el.requestFullscreen({ navigationUI: "hide" }); return; } } catch { /* fall back below */ }
    el.classList.add("fs-fallback"); document.body.style.overflow = "hidden"; setOn(true);
  }, []);
  return { ref, on, toggle };
}

export const FullscreenButton = ({ fs, label = "Full screen" }) => (
  <button className="btn sm" onClick={fs.toggle} aria-pressed={fs.on} title={fs.on ? "Exit full screen (Esc)" : label}>
    {fs.on ? <Minimize2 /> : <Maximize2 />}{fs.on ? "Exit full screen" : label}
  </button>
);

/** Click-and-drag horizontal (and vertical) scrolling with a hand cursor; links and buttons keep working. */
export function useDragScroll() {
  const [el, setEl] = useState(null);   // callback ref: attaches when the scroll area mounts (e.g. after data loads)
  useEffect(() => {
    if (!el) return;
    let down = false, moved = false, sx = 0, sy = 0, sl = 0, st = 0;
    const start = (e) => {
      if (e.button !== 0 || e.target.closest("a,button,input,select,textarea,label")) return;
      down = true; moved = false; sx = e.clientX; sy = e.clientY; sl = el.scrollLeft; st = el.scrollTop;
      el.classList.add("dragging");
    };
    const move = (e) => {
      if (!down) return;
      const dx = e.clientX - sx, dy = e.clientY - sy;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      moved = true; e.preventDefault();
      el.scrollLeft = sl - dx; el.scrollTop = st - dy;
    };
    const end = () => { if (!down) return; down = false; el.classList.remove("dragging"); };
    const click = (e) => { if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; } };
    el.addEventListener("mousedown", start);
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", end);
    el.addEventListener("click", click, true);
    return () => { el.removeEventListener("mousedown", start); window.removeEventListener("mousemove", move); window.removeEventListener("mouseup", end); el.removeEventListener("click", click, true); };
  }, [el]);
  return setEl;
}
