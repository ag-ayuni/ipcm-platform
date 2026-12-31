import logoUrl from "../assets/al-ayuni-logo.png";
import markUrl from "../assets/al-ayuni-mark.png";

/**
 * The Al-Ayuni company logo, used as supplied (upscaled to a higher resolution, background removed).
 *  variant="full" – the full logo with the Arabic and English names
 *  variant="mark" – the mountain and orbit only (sidebar badge)
 * On load the logo rises into view; a soft light then passes over it every few seconds.
 * Motion is switched off for people who ask their system for reduced motion.
 */
export default function BrandLogo({ variant = "full", animate = true, title = "Al-Ayuni", className = "" }) {
  const src = variant === "mark" ? markUrl : logoUrl;
  return (
    <span className={`al-logo ${variant} ${animate ? "anim" : ""} ${className}`} style={{ "--al-src": `url(${src})` }}>
      <img src={src} alt={title} draggable="false" />
    </span>
  );
}
