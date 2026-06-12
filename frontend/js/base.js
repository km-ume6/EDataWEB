/** Base path when hosted under IIS virtual dir (e.g. /E-Data). */
function denshiDetectBase() {
  const meta = document.querySelector('meta[name="denshi-base"]');
  if (meta?.content) {
    return meta.content.replace(/\/$/, "");
  }
  let p = location.pathname.replace(/\/$/, "");
  if (p.endsWith("/lot")) return p.slice(0, -4);
  if (p.endsWith("/process")) return p.slice(0, -8);
  return p === "/" ? "" : p;
}

function denshiBase() {
  if (typeof window.DENSHI_BASE === "string") return window.DENSHI_BASE;
  window.DENSHI_BASE = denshiDetectBase();
  return window.DENSHI_BASE;
}

function denshiUrl(path) {
  const base = denshiBase();
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}
