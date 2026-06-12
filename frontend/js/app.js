const API = denshiBase();

const FORMAT_STORAGE_KEY = "denshi_format_code";

let formatsCache = [];
let selectedFormatCode = null;

function toast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "toast" + (isError ? " error-bg" : "");
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 4000);
}

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail));
  }
  if (res.headers.get("content-type")?.includes("application/json")) {
    return res.json();
  }
  return res;
}

function formatQuery() {
  return selectedFormatCode ? `?format_code=${encodeURIComponent(selectedFormatCode)}` : "";
}

function readInitialFormat() {
  const fromUrl = new URLSearchParams(location.search).get("format");
  if (fromUrl) return fromUrl;
  return localStorage.getItem(FORMAT_STORAGE_KEY) || "";
}

function setSelectedFormat(code, { pushUrl = true } = {}) {
  if (!code || !formatsCache.some((f) => f.code === code)) return;
  selectedFormatCode = code;
  localStorage.setItem(FORMAT_STORAGE_KEY, code);

  const fmt = formatsCache.find((f) => f.code === code);
  document.getElementById("current-format-badge").textContent = fmt ? fmt.code : code;
  document.getElementById("lots-section-title").textContent = `LOT一覧 — ${code}`;
  document.getElementById("new-lot-format-label").textContent = code;
  document.getElementById("format-code-input").value = code;
  const sel = document.getElementById("format-select");
  if (sel) sel.value = code;
  syncInstructionNo();

  document.querySelectorAll(".format-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.code === code);
  });

  if (pushUrl) {
    const url = new URL(location.href);
    url.searchParams.set("format", code);
    history.replaceState(null, "", url);
  }
}

function renderFormatTabs(grouped) {
  const host = document.getElementById("format-tabs");
  host.innerHTML = "";
  for (const series of grouped.series_order) {
    const formats = grouped.groups[series] || [];
    const block = document.createElement("div");
    block.className = "format-series";
    block.innerHTML = `<span class="format-series-label">${series}シリーズ</span>`;
    const tabs = document.createElement("div");
    tabs.className = "format-tab-row";
    for (const f of formats) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "format-tab";
      btn.dataset.code = f.code;
      btn.textContent = f.code;
      btn.title = f.name;
      btn.addEventListener("click", () => {
        setSelectedFormat(f.code);
        loadAlerts();
        loadLots();
      });
      tabs.appendChild(btn);
    }
    block.appendChild(tabs);
    host.appendChild(block);
  }
}

async function loadFormats() {
  formatsCache = await api("/api/formats");
  const grouped = await api("/api/formats/grouped");
  renderFormatTabs(grouped);

  const sel = document.getElementById("format-select");
  sel.innerHTML = formatsCache
    .map((f) => `<option value="${f.code}">${f.code} — ${f.name}</option>`)
    .join("");

  const initial = readInitialFormat();
  const fallback = formatsCache[0]?.code || "EPC028-01";
  setSelectedFormat(
    formatsCache.some((f) => f.code === initial) ? initial : fallback,
    { pushUrl: !initial }
  );
}

function syncInstructionNo() {
  const code = selectedFormatCode || document.getElementById("format-select")?.value;
  const fmt = formatsCache.find((f) => f.code === code);
  const inp = document.getElementById("instruction-no");
  if (fmt && inp) {
    inp.value = fmt.default_instruction_no || fmt.code;
  }
}

async function loadAlerts() {
  const alerts = await api(`/api/alerts${formatQuery()}`);
  const section = document.getElementById("alerts-section");
  const list = document.getElementById("alerts-list");
  if (!alerts.length) {
    section.classList.add("hidden");
    return;
  }
  section.classList.remove("hidden");
  list.innerHTML = alerts
    .map(
      (a) =>
        `<li><a href="${denshiUrl(`/lot?id=${a.lot_id}&format=${encodeURIComponent(selectedFormatCode || "")}`)}"><strong>${a.lot_no}</strong></a> — ${a.message}</li>`
    )
    .join("");
}

async function loadLots() {
  const lots = await api(`/api/lots${formatQuery()}`);
  const tbody = document.getElementById("lots-body");
  const empty = document.getElementById("lots-empty");
  const fmt = formatsCache.find((f) => f.code === selectedFormatCode);
  if (!lots.length) {
    tbody.innerHTML = "";
    empty.textContent = fmt
      ? `${fmt.code} のLOTがありません。「LOT新規」で登録してください。`
      : "LOTがありません。「LOT新規」で登録してください。";
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");
  const rows = await Promise.all(
    lots.map(async (lot) => {
      const detail = await api(`/api/lots/${lot.id}`);
      const st = (code) => {
        const p = detail.processes.find((x) => x.process_code === code);
        return p ? p.status : "—";
      };
      return `<tr>
        <td class="col-format hidden"><span class="badge">${lot.format_code || "—"}</span></td>
        <td>${lot.lot_no}</td>
        <td>${lot.product_code || "—"}</td>
        <td><span class="badge ${st("slice")}">${st("slice")}</span></td>
        <td><span class="badge ${st("kensa")}">${st("kensa")}</span></td>
        <td><a href="${denshiUrl(`/lot?id=${lot.id}&format=${encodeURIComponent(selectedFormatCode || lot.format_code || "")}`)}">開く</a></td>
      </tr>`;
    })
  );
  tbody.innerHTML = rows.join("");
}

document.getElementById("btn-new-lot").addEventListener("click", () => {
  const dlg = document.getElementById("dialog-new-lot");
  document.getElementById("format-code-input").value = selectedFormatCode || "";
  document.getElementById("new-lot-format-label").textContent = selectedFormatCode || "—";
  syncInstructionNo();
  dlg.showModal();
  const lotInput = dlg.querySelector('[name="lot_no"]');
  if (lotInput) lotInput.focus();
});

document.getElementById("btn-cancel-lot").addEventListener("click", () => {
  document.getElementById("dialog-new-lot").close();
});

function lotFormFields(form) {
  return [...form.querySelectorAll("input, select")].filter(
    (el) => !el.disabled && el.type !== "hidden"
  );
}

document.getElementById("form-new-lot").addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  const target = e.target;
  if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement)) return;

  e.preventDefault();
  const form = e.currentTarget;
  const fields = lotFormFields(form);
  const idx = fields.indexOf(target);
  if (idx >= 0 && idx < fields.length - 1) {
    fields[idx + 1].focus();
    if (fields[idx + 1] instanceof HTMLInputElement) {
      fields[idx + 1].select();
    }
    return;
  }
  document.getElementById("btn-register-lot").focus();
});

document.getElementById("form-new-lot").addEventListener("submit", (e) => {
  e.preventDefault();
});

async function registerNewLot() {
  const form = document.getElementById("form-new-lot");
  if (!form.reportValidity()) return;
  const fd = new FormData(form);
  const body = Object.fromEntries(fd.entries());
  body.format_code = selectedFormatCode || body.format_code;
  if (!body.format_code) {
    toast("品種が選択されていません", true);
    return;
  }
  try {
    await api("/api/lots", { method: "POST", body: JSON.stringify(body) });
    document.getElementById("dialog-new-lot").close();
    form.reset();
    document.getElementById("format-code-input").value = selectedFormatCode || "";
    syncInstructionNo();
    toast("LOTを登録しました");
    loadLots();
    loadAlerts();
  } catch (err) {
    toast(err.message, true);
  }
}

document.getElementById("btn-register-lot").addEventListener("click", registerNewLot);

document.getElementById("btn-import").addEventListener("click", () => {
  document.getElementById("import-file").click();
});

document.getElementById("import-file").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  try {
    const res = await fetch(denshiUrl("/api/import"), { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Import failed");
    const msg = data.success
      ? `取込完了 [${data.format_code || ""}] ${data.lot_no} (${data.sheets_processed.join(", ")})`
      : `取込エラー: ${data.errors.join("; ")}`;
    toast(msg, !data.success);
    if (data.warnings?.length) console.warn("import warnings:", data.warnings);
    if (data.success && data.format_code) {
      setSelectedFormat(data.format_code);
    }
    loadLots();
    loadAlerts();
    if (data.success && data.lot_id) {
      setTimeout(() => {
        if (confirm(`${data.format_code} / ${data.lot_no} を開きますか？`)) {
          location.href = denshiUrl(
            `/lot?id=${data.lot_id}&format=${encodeURIComponent(data.format_code || selectedFormatCode || "")}`
          );
        }
      }, 300);
    }
  } catch (err) {
    toast(err.message, true);
  }
  e.target.value = "";
});

loadFormats().then(() => {
  loadAlerts();
  loadLots();
});
