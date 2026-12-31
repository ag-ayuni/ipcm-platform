/**
 * Column resizing for every table of the app.
 *
 * Each header cell of a table gets a handle on its right edge: drag it to widen or narrow the column (the table grows or
 * shrinks with it, so the other columns keep their width and the table scrolls sideways when it is wider than the page);
 * with the keyboard, focus the handle and use ← / →. Double-click a handle to give the table back its automatic widths.
 * Widths are remembered per page and table in this browser.
 *
 * Works on any <table> with a one-row <thead> (tables marked data-no-resize are left alone). React keeps rendering the
 * tables as usual: the handles are added next to the header content and widths are set as inline styles.
 */
const MIN = 48;
const STORE = "ipcm.colw.v1";
const ATTR = "data-rz";

function load() {
  try { return JSON.parse(localStorage.getItem(STORE) || "{}"); } catch { return {}; }
}
function save(all) {
  try {
    const keys = Object.keys(all);
    if (keys.length > 300) keys.slice(0, keys.length - 300).forEach((k) => delete all[k]);   // keep the store small
    localStorage.setItem(STORE, JSON.stringify(all));
  } catch { /* storage full or blocked: widths simply are not remembered */ }
}

/** Header cells of the table when it can be resized (one header row, no merged header cells). */
function headCells(table) {
  const thead = table.tHead;
  if (!thead || thead.rows.length !== 1 || table.hasAttribute("data-no-resize")) return null;
  const cells = [...thead.rows[0].cells];
  if (!cells.length || cells.some((c) => c.colSpan > 1)) return null;
  return cells;
}

/** The <col> elements matching the header cells one to one, when the table declares a colgroup. */
function colsOf(table, n) {
  const cg = table.querySelector(":scope > colgroup");
  if (!cg) return null;
  const cols = [...cg.children].filter((c) => c.tagName === "COL" && (c.span || 1) === 1);
  return cols.length === n ? cols : undefined;          // undefined = a colgroup that does not match: leave the table alone
}

const words = (el) => (el.textContent || "").replace(/[^\p{L}\p{N} ]/gu, "").trim();   // header text without sort arrows

function keyOf(table, cells) {
  const page = window.location.pathname.replace(/\/\d+(?=\/|$)/g, "/:id");
  const sig = cells.map((c) => words(c).slice(0, 24)).join("|");
  const same = [...document.querySelectorAll("table")].filter((t) => t.tHead && words(t.tHead) === words(table.tHead));
  return `${page}#${sig}#${Math.max(0, same.indexOf(table))}`;
}

function setWidth(table, cells, cols, i, w) {
  const px = `${Math.round(w)}px`;
  if (cols) cols[i].style.width = px;
  cells[i].style.width = px;
  cells[i].style.minWidth = px;
  cells[i].style.maxWidth = px;
}

/** Fix the current widths so one column can change without the others moving. */
function freeze(table, cells, cols, widths) {
  const ws = widths || cells.map((c) => c.getBoundingClientRect().width);
  table.style.tableLayout = "fixed";
  table.style.minWidth = "0";
  ws.forEach((w, i) => setWidth(table, cells, cols, i, Math.max(MIN, w)));
  table.style.width = `${Math.round(ws.reduce((a, w) => a + Math.max(MIN, w), 0))}px`;
  table.classList.add("rz-on");
  return ws.map((w) => Math.max(MIN, w));
}

function reset(table, cells, cols) {
  table.style.tableLayout = table.style.width = table.style.minWidth = "";
  cells.forEach((c) => { c.style.width = c.style.minWidth = c.style.maxWidth = ""; });
  if (cols) cols.forEach((c) => { c.style.width = c.dataset.rzW || ""; });
  table.classList.remove("rz-on");
}

function attach(table) {
  const cells = headCells(table);
  if (!cells) return;
  const cols = colsOf(table, cells.length);
  if (cols === undefined) return;
  if (cols) cols.forEach((c) => { if (c.dataset.rzW === undefined) c.dataset.rzW = c.style.width || ""; });
  table.setAttribute(ATTR, "1");
  const key = keyOf(table, cells);
  const stored = load()[key];
  if (stored && stored.length === cells.length) freeze(table, cells, cols, stored);

  cells.forEach((th, i) => {
    if (th.querySelector(":scope > .col-resizer")) return;
    if (getComputedStyle(th).position === "static") th.style.position = "relative";
    const h = document.createElement("span");
    h.className = "col-resizer";
    h.setAttribute("role", "separator");
    h.setAttribute("aria-orientation", "vertical");
    h.setAttribute("aria-label", `Resize column ${(th.textContent || "").trim() || i + 1}`);
    h.title = "Drag to widen or narrow · double-click to reset the table";
    h.tabIndex = 0;
    const persist = () => { const all = load(); all[key] = cells.map((c) => Math.round(c.getBoundingClientRect().width)); save(all); };
    const resizeBy = (dx) => {
      const ws = table.classList.contains("rz-on") ? cells.map((c) => c.getBoundingClientRect().width) : freeze(table, cells, cols);
      const w = Math.max(MIN, ws[i] + dx);
      setWidth(table, cells, cols, i, w);
      table.style.width = `${Math.round(ws.reduce((a, x, j) => a + (j === i ? w : x), 0))}px`;
    };
    h.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const ws = table.classList.contains("rz-on") ? cells.map((c) => c.getBoundingClientRect().width) : freeze(table, cells, cols);
      const x0 = e.clientX, w0 = ws[i], t0 = ws.reduce((a, w) => a + w, 0);
      h.setPointerCapture?.(e.pointerId);
      document.body.classList.add("rz-dragging");
      const move = (ev) => {
        const w = Math.max(MIN, w0 + ev.clientX - x0);
        setWidth(table, cells, cols, i, w);
        table.style.width = `${Math.round(t0 - w0 + w)}px`;
      };
      const up = () => {
        h.removeEventListener("pointermove", move);
        h.removeEventListener("pointerup", up);
        h.removeEventListener("pointercancel", up);
        document.body.classList.remove("rz-dragging");
        persist();
      };
      h.addEventListener("pointermove", move);
      h.addEventListener("pointerup", up);
      h.addEventListener("pointercancel", up);
    });
    h.addEventListener("click", (e) => e.stopPropagation());          // never sorts the column
    h.addEventListener("dblclick", (e) => {
      e.preventDefault();
      e.stopPropagation();
      reset(table, cells, cols);
      const all = load(); delete all[key]; save(all);
    });
    h.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      resizeBy(e.key === "ArrowRight" ? 16 : -16);
      persist();
    });
    th.appendChild(h);
  });
}

let queued = false;
function scan() {
  queued = false;
  document.querySelectorAll("table").forEach((t) => {
    const cells = t.tHead?.rows[0]?.cells;
    // new tables, and tables whose header React re-rendered (a handle went missing)
    if (cells && [...cells].some((c) => !c.querySelector(":scope > .col-resizer"))) attach(t);
  });
}

export function enableColumnResize() {
  if (typeof window === "undefined" || window.__ipcmColumnResize) return;
  window.__ipcmColumnResize = true;
  const obs = new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(scan); } });
  obs.observe(document.body, { childList: true, subtree: true });
  scan();
}
