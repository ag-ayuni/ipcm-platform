import { useId } from "react";

/**
 * IPCM product mark — Integrated Project Controls & Constraint Management.
 * A look-ahead in a tile: three schedule bars, a dependency, the dashed "today" line and a cleared-constraint check.
 * The animation says "in control": the tile settles with a firm press, a control frame is traced around it, the bars
 * slide in and lock into place, the check is stamped; then a monitoring scan passes over the plan every few seconds.
 * All motion stops for people who ask their system for reduced motion.
 */
export default function IpcmLogo({ size = 44, animate = true, title = "IPCM", className = "" }) {
  const u = useId().replace(/:/g, "");
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} role="img" aria-label={title} className={`ipcm-logo ${animate ? "anim" : ""} ${className}`}>
      <title>{title}</title>
      <defs>
        <linearGradient id={`g${u}`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#0A4F9E" /><stop offset=".55" stopColor="#006FBA" /><stop offset="1" stopColor="#00A3B4" /></linearGradient>
        <linearGradient id={`s${u}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".22" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
      </defs>
      <rect className="ip-tile" x="2" y="2" width="60" height="60" rx="16" fill={`url(#g${u})`} />
      <rect x="2" y="2" width="60" height="30" rx="16" fill={`url(#s${u})`} />
      <linearGradient id={`c${u}`} x1="0" x2="1"><stop offset="0" stopColor="#fff" stopOpacity="0" /><stop offset=".5" stopColor="#fff" stopOpacity=".55" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
      <rect className="ip-scan" x="6" y="8" width="10" height="48" fill={`url(#c${u})`} />
      <line className="ip-today" x1="36" y1="9" x2="36" y2="55" stroke="#fff" strokeOpacity=".55" strokeWidth="1.6" strokeDasharray="2.4 2.6" strokeLinecap="round" />
      <rect className="ip-bar b1" x="11" y="15" width="21" height="7.5" rx="3.75" fill="#fff" />
      <rect className="ip-bar b2" x="19" y="28" width="25" height="7.5" rx="3.75" fill="#fff" fillOpacity=".92" />
      <rect className="ip-bar b3" x="27" y="41" width="16" height="7.5" rx="3.75" fill="#fff" fillOpacity=".85" />
      <path className="ip-link" d="M32 18.75h3.5a2 2 0 0 1 2 2v7.2" fill="none" stroke="#fff" strokeOpacity=".8" strokeWidth="1.5" strokeLinecap="round" />
      <circle className="ip-ring" cx="49.5" cy="46.5" r="8.5" fill="none" stroke="#fff" strokeWidth="1.5" />
      <rect className="ip-frame" x="2.75" y="2.75" width="58.5" height="58.5" rx="15.5" fill="none" stroke="#fff" strokeOpacity=".7" strokeWidth="1.5" pathLength="100" />
      <g className="ip-badge">
        <circle cx="49.5" cy="46.5" r="8.5" fill="#fff" />
        <path className="ip-check" d="M45.6 46.7l2.7 2.7 5.2-5.6" fill="none" stroke="#12A150" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </svg>
  );
}

/** Product name block used next to the mark. */
export const IPCM_NAME = "IPCM";
export const IPCM_FULL = "Integrated Project Controls & Constraint Management";
