/**
 * Sorting for every list table of the app (6.23).
 *
 * Click a column heading to sort the rows by it (▲ ascending), again for descending (▼), a third time to go back to the
 * list's own order. Numbers, amounts (1.67 M, 142 K), percentages and dates (20-Jan-27, 30 Dec 2026) sort by value, text
 * alphabetically with numbers in it in order (C-0002 before C-0010); empty cells go last. Keyboard: focus a heading
 * (Tab) and press Enter or Space. The choice is remembered for the page while the browser tab is open.
 *
 * Works on any <table> with a one-row <thead> and a <tbody>. Left alone: tables marked data-no-sort, the user guide's
 * tables, heading cells that are empty, hold a checkbox or a button (a list sorted by the server across its pages keeps
 * its own ▲▼ buttons; its other columns sort the rows on the page). An expandable row's detail row (tr.act-children, or
 * tr[data-child-of]) moves with its row. React keeps rendering the rows: only their order in the table changes, and it is
 * applied again whenever React adds or removes rows.
 */
const STORE = "ipcm.sort.v1";
const MONTHS = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
const state = new WeakMap();            // table → { col, dir, orig: Map(row → index) , obs }

const load = () => { try { return JSON.parse(sessionStorage.getItem(STORE) || "{}"); } catch { return {}; } };
const save = (all) => { try { sessionStorage.setItem(STORE, JSON.stringify(all)); } catch { /* not remembered */ } };
const text = (el) => (el?.textContent || "").replace(/[▲▼↕]/g, "").replace(/\s+/g, " ").trim();

function headCells(table) {
  const thead = table.tHead;
  if (!thead || thead.rows.length !== 1 || !table.tBodies.length || table.hasAttribute("data-no-sort") || table.closest(".g-table, .g-body, [data-no-sort]")) return null;
  const cells = [...thead.rows[0].cells];
  if (!cells.length || cells.some((c) => c.colSpan > 1)) return null;
  return cells;
}
const sortable = (th) => !th.hasAttribute("data-no-sort") && !th.querySelector("button, input, select") && text(th).length > 0;

function keyOf(table, cells) {
  const page = window.location.pathname.replace(/\/\d+(?=\/|$)/g, "/:id");
  return `${page}#${cells.map((c) => text(c).slice(0, 20)).join("|")}`;
}

/* ---- values ------------------------------------------------------------------------------------------------- */
function asDate(s) {
  let m = s.match(/^(\d{1,2})[- ]([A-Za-z]{3})[a-z]*[- ,]+(\d{2,4})(?:[, ]+(\d{1,2}):(\d{2}))?/);
  if (m && MONTHS[m[2].toLowerCase()] != null) {
    const y = m[3].length === 2 ? 2000 + Number(m[3]) : Number(m[3]);
    return Date.UTC(y, MONTHS[m[2].toLowerCase()], Number(m[1]), Number(m[4] || 0), Number(m[5] || 0));
  }
  m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m) return Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  m = s.match(/^([A-Za-z]{3,9}) (\d{4})$/);                                       // "December 2026"
  if (m && MONTHS[m[1].slice(0, 3).toLowerCase()] != null) return Date.UTC(Number(m[2]), MONTHS[m[1].slice(0, 3).toLowerCase()], 1);
  return null;
}
function asNumber(s) {
  const m = s.replace(/,/g, "").match(/^[^\d\-+.]{0,4}([-+]?\d*\.?\d+)\s*(%|k|m|bn|b)?\b/i);
  if (!m) return null;
  const n = Number(m[1]);
  const u = (m[2] || "").toLowerCase();
  return n * (u === "k" ? 1e3 : u === "m" ? 1e6 : u === "b" || u === "bn" ? 1e9 : 1);
}
const EMPTY = /^(—|-|–|n\/a|none|not set)?$/i;

function cellValue(row, i) {
  const cell = row.cells[i];
  if (!cell) return "";
  return cell.dataset.sort != null ? cell.dataset.sort : text(cell);
}

/** Decides once per sort how the column compares: dates, numbers or text. */
function kindOf(values) {
  const v = values.filter((x) => !EMPTY.test(x));
  if (!v.length) return "text";
  const dates = v.filter((x) => asDate(x) != null).length;
  if (dates / v.length >= 0.6) return "date";
  const nums = v.filter((x) => asNumber(x) != null && !/^[A-Za-z]/.test(x)).length;
  return nums / v.length >= 0.6 ? "number" : "text";
}
const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });

/* ---- rows ------------------------------------------------------------------------------------------------- */
/** Rows grouped with their detail rows: [{ head, rows: [head, …children] }]. */
function groups(body) {
  const rows = [...body.rows];
  const byKey = new Map(rows.filter((r) => r.dataset.rowKey).map((r) => [r.dataset.rowKey, r]));
  const out = [], index = new Map();
  for (const r of rows) {
    const parentKey = r.dataset.childOf;
    if (parentKey && byKey.has(parentKey)) continue;                 // placed with its parent below
    if (!parentKey && r.classList.contains("act-children") && out.length) { out[out.length - 1].rows.push(r); continue; }
    const g = { head: r, rows: [r] };
    out.push(g); index.set(r, g);
  }
  for (const r of rows) {
    const g = r.dataset.childOf && index.get(byKey.get(r.dataset.childOf));
    if (g) g.rows.push(r);
  }
  return out;
}

function apply(table) {
  const st = state.get(table);
  const body = table.tBodies[0];
  if (!st || !body) return;
  const gs = groups(body);
  gs.forEach((g) => { if (!st.orig.has(g.head)) st.orig.set(g.head, st.seq++); });
  let order;
  if (st.col == null) order = [...gs].sort((a, b) => st.orig.get(a.head) - st.orig.get(b.head));
  else {
    const vals = gs.map((g) => cellValue(g.head, st.col));
    const kind = kindOf(vals);
    const key = (s) => (EMPTY.test(s) ? null : kind === "date" ? asDate(s) : kind === "number" ? asNumber(s) : s);
    const keyed = gs.map((g, i) => ({ g, k: key(vals[i]), o: st.orig.get(g.head) }));
    keyed.sort((a, b) => {
      if (a.k == null || b.k == null) return a.k == null && b.k == null ? a.o - b.o : a.k == null ? 1 : -1;     // empty last
      const c = kind === "text" ? collator.compare(a.k, b.k) : a.k - b.k;
      return (c || a.o - b.o) * (c ? st.dir : 1);
    });
    order = keyed.map((x) => x.g);
  }
  const flat = order.flatMap((g) => g.rows);
  if (flat.every((r, i) => body.rows[i] === r)) return;               // already in that order
  st.obs.disconnect();
  const frag = document.createDocumentFragment();
  flat.forEach((r) => frag.appendChild(r));
  body.appendChild(frag);
  st.obs.observe(body, { childList: true });
}

function paint(table, cells) {
  const st = state.get(table);
  cells.forEach((th, i) => {
    const ic = th.querySelector(":scope > .ts-ic");
    if (!ic) return;
    const on = st.col === i;
    th.setAttribute("aria-sort", on ? (st.dir > 0 ? "ascending" : "descending") : "none");
    ic.textContent = on ? (st.dir > 0 ? "▲" : "▼") : "↕";
    ic.classList.toggle("on", on);
  });
}

function attach(table) {
  const cells = headCells(table);
  if (!cells) return;
  const sig = cells.map(text).join("|");
  if (table.dataset.ts === sig && cells.every((c) => !sortable(c) || c.querySelector(":scope > .ts-ic"))) return;
  table.dataset.ts = sig;
  let st = state.get(table);
  if (!st) {
    st = { col: null, dir: 1, orig: new Map(), seq: 0, key: keyOf(table, cells) };
    st.obs = new MutationObserver(() => requestAnimationFrame(() => apply(table)));
    state.set(table, st);
    const saved = load()[st.key];
    if (saved && saved.col < cells.length) { st.col = saved.col; st.dir = saved.dir; }
    st.obs.observe(table.tBodies[0], { childList: true });
  }
  cells.forEach((th, i) => {
    if (!sortable(th) || th.querySelector(":scope > .ts-ic")) return;
    th.classList.add("ts-th");
    th.tabIndex = 0;
    th.title = th.title || "Sort by this column — click again to reverse, a third time for the original order";
    const ic = document.createElement("span");
    ic.className = "ts-ic"; ic.setAttribute("aria-hidden", "true");
    th.appendChild(ic);
    const go = () => {
      const s = state.get(table);
      if (s.col !== i) { s.col = i; s.dir = 1; } else if (s.dir === 1) s.dir = -1; else { s.col = null; s.dir = 1; }
      const all = load(); if (s.col == null) delete all[s.key]; else all[s.key] = { col: s.col, dir: s.dir }; save(all);
      paint(table, cells); apply(table);
    };
    th.addEventListener("click", (e) => { if (e.target.closest(".col-resizer, a, button, input")) return; go(); });
    th.addEventListener("keydown", (e) => { if (e.target === th && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); go(); } });
  });
  paint(table, cells);
  if (st.col != null) apply(table);
}

function scan(root = document) {
  root.querySelectorAll("table").forEach(attach);
}

export function enableTableSort() {
  let queued = false;
  const run = () => { queued = false; scan(); };
  const obs = new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(run); } });
  obs.observe(document.body, { childList: true, subtree: true });
  scan();
}
