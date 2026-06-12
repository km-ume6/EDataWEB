const params = new URLSearchParams(location.search);
const lotId = params.get("lot");
const processCode = params.get("process");

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 4000);
}

async function api(path, options = {}) {
  const res = await fetch(denshiUrl(path), {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

let formData = null;

function renderForm(data) {
  formData = data;
  document.getElementById("process-title").textContent = data.process_name;
  document.getElementById("status-badge").textContent = data.status;
  document.getElementById("status-badge").className = `badge ${data.status}`;
  document.getElementById("back-link").href = denshiUrl(`/lot?id=${lotId}`);
  document.getElementById("report-link").href = denshiUrl(`/api/lots/${lotId}/report/${processCode}`);

  const gate = document.getElementById("gate-message");
  const form = document.getElementById("process-form");
  if (!data.can_edit) {
    gate.textContent = "前工程が未完了のため編集できません。";
    gate.classList.remove("hidden");
    form.querySelectorAll("input, button").forEach((el) => (el.disabled = true));
  } else {
    gate.classList.add("hidden");
  }

  const headerEl = document.getElementById("header-fields");
  headerEl.innerHTML = "<h3>ヘッダ</h3>";
  const headerFields =
    processCode === "slice"
      ? ["instruction_no", "customer_name", "lot_no", "process_slip_no"]
      : ["lot_no", "process_slip_no", "product_code"];
  const labels = {
    instruction_no: "製造指示書№",
    customer_name: "ユーザー名",
    lot_no: "LOT №",
    process_slip_no: "伝票No",
    product_code: "品番",
  };
  const readonlyFields = new Set(["lot_no"]);
  headerFields.forEach((code) => {
    const val = data.headers[code] ?? data[code] ?? "";
    const ro = readonlyFields.has(code) ? "readonly" : "";
    const extra =
      code === "process_slip_no" && processCode === "kensa"
        ? ' title="透過率DB=伝票No。平坦度DB=伝票No先頭6文字でLOT番号照合（例 777777→777777-1）"'
        : "";
    headerEl.innerHTML += `<label>${labels[code] || code}
      <input name="h_${code}" value="${val}" ${ro}${extra}></label>`;
  });

  const qtyBlock = document.getElementById("qty-fields");
  if (processCode === "kensa") {
    qtyBlock.classList.remove("hidden");
    document.querySelector('[name="input_qty"]').value = data.input_qty ?? "";
    document.querySelector('[name="good_qty"]').value = data.good_qty ?? "";
    document.querySelector('[name="defect_qty"]').value = data.defect_qty ?? "";
  } else {
    qtyBlock.classList.add("hidden");
  }

  const mBlock = document.getElementById("measurements-block");
  const mBody = document.getElementById("measurements-body");
  if (data.measurement_items?.length) {
    mBlock.classList.remove("hidden");
    mBody.innerHTML = data.measurement_items
      .map((m) => {
        const tol =
          m.rule_type === "plus_minus"
            ? `±${m.spec_tolerance ?? ""}`
            : m.rule_type === "max_only"
              ? `≤${m.spec_max ?? ""}`
              : `${m.spec_min ?? ""}〜${m.spec_max ?? ""}`;
        const pf = m.pass_fail
          ? `<span class="status-${m.pass_fail === "OK" ? "ok" : "ng"}">${m.pass_fail}</span>`
          : "—";
        return `<tr data-code="${m.code}">
          <td>${m.display_name}${m.is_required ? " *" : ""}</td>
          <td>${m.spec_center ?? ""}</td>
          <td>${tol}</td>
          <td><input type="number" step="any" name="m_${m.code}" value="${m.measured_value ?? ""}"></td>
          <td class="pf">${pf}</td>
        </tr>`;
      })
      .join("");
  } else {
    mBlock.classList.add("hidden");
  }

  if (processCode === "kensa") {
    const epc044 = data.format_code === "EPC044-01";
    const banner = document.getElementById("epc044-layout-banner");
    if (epc044) {
      banner.classList.remove("hidden");
      document.getElementById("epc044-report-link").href = denshiUrl(`/api/lots/${lotId}/report/kensa`);
      document.getElementById("measurements-block")?.classList.add("hidden");
    } else {
      banner.classList.add("hidden");
    }
    loadThickness();
    loadTransparency();
    loadFlatness();
  } else {
    document.getElementById("thickness-block")?.classList.add("hidden");
    document.getElementById("transparency-block")?.classList.add("hidden");
    document.getElementById("flatness-block")?.classList.add("hidden");
  }
}

async function loadThickness() {
  const block = document.getElementById("thickness-block");
  const msg = document.getElementById("thickness-message");
  const body = document.getElementById("thickness-body");
  if (!block) return;
  block.classList.remove("hidden");
  try {
    const th = await api(`/api/lots/${lotId}/thickness`);
    if (!th.configured) {
      msg.textContent = th.message || "厚みDB未設定";
      body.innerHTML = "";
      return;
    }
    if (th.connected === false) {
      msg.textContent = th.message || "接続エラー";
      body.innerHTML = "";
      return;
    }
    msg.textContent = th.message
      || (th.row_count
        ? `${th.row_count} 件（LOTNo=${th.lookup_key || "—"}）/ 規格 ${th.spec} ${th.unit}`
        : "");
    body.innerHTML = (th.rows || [])
      .map((r) => {
        const pos = (r.positions || []).map((v) => (v != null ? v : "—"));
        while (pos.length < 5) pos.push("—");
        return `<tr>
          <th>${r.label}</th>
          ${pos.map((v) => `<td class="num">${v}</td>`).join("")}
          <td class="num">${r.row_range ?? "—"}</td>
          <td class="num">${r.row_max ?? "—"}</td>
          <td>${pfSpan(r.pass_fail)}</td>
        </tr>`;
      })
      .join("");
  } catch (err) {
    msg.textContent = err.message;
    body.innerHTML = "";
  }
}

async function loadTransparency() {
  const block = document.getElementById("transparency-block");
  const msg = document.getElementById("transparency-message");
  const meta = document.getElementById("transparency-meta");
  block.classList.remove("hidden");
  try {
    const tr = await api(`/api/lots/${lotId}/transparency`);
    if (!tr.configured) {
      msg.textContent = tr.message || "透過率DB未設定";
      meta.textContent = "";
      return;
    }
    if (tr.connected === false) {
      msg.textContent = tr.message || "接続エラー";
      meta.textContent = "";
      return;
    }
    msg.textContent = tr.message || (tr.row_count ? `${tr.row_count} 件（LotNumber=${tr.lookup_key || "—"}）` : "");
    const latest = tr.latest || {};
    meta.textContent = latest.instruction_no || latest.measured_at
      ? `製造指示書No: ${latest.instruction_no || "—"} | 日付: ${latest.measured_at || "—"}`
      : "";

    document.getElementById("transparency-summary-body").innerHTML = (tr.summary || [])
      .map((s) => {
        const val = s.value != null ? Number(s.value).toPrecision(4) : "—";
        return `<tr>
          <td>${s.label}</td><td>${s.spec}</td><td>${s.unit}</td>
          <td>${val}</td><td>${pfSpan(s.pass_fail)}</td>
        </tr>`;
      })
      .join("");

    const histWrap = document.getElementById("transparency-history-wrap");
    const rows = tr.rows || [];
    if (rows.length > 1) {
      histWrap.classList.remove("hidden");
      document.getElementById("transparency-history-body").innerHTML = rows
        .map(
          (r) => `<tr>
          <td>${r.instruction_no ?? ""}</td>
          <td>${r.center ?? ""}</td>
          <td>${r.of ?? ""}</td>
          <td>${r.angle90 ?? ""}</td>
          <td>${r.measured_at ?? ""}</td>
        </tr>`
        )
        .join("");
    } else {
      histWrap.classList.add("hidden");
    }
  } catch (err) {
    msg.textContent = err.message;
    meta.textContent = "";
  }
}

function pfSpan(pf) {
  if (!pf) return "—";
  return `<span class="status-${pf === "OK" ? "ok" : "ng"}">${pf}</span>`;
}

async function loadFlatness() {
  const block = document.getElementById("flatness-block");
  const msg = document.getElementById("flatness-message");
  block.classList.remove("hidden");
  try {
    const flat = await api(`/api/lots/${lotId}/flatness`);
    if (!flat.configured) {
      msg.textContent = flat.message || "平坦度DB未設定";
      return;
    }
    if (flat.connected === false) {
      msg.textContent = flat.message || "接続エラー";
      return;
    }
    msg.textContent = flat.flatness_lookup_prefix || flat.flatness_lookup_key
      ? `平坦度DB: ${flat.row_count} 件（LOT番号 先頭6文字＝${flat.flatness_lookup_prefix || flat.flatness_lookup_key}）`
      : flat.message || "伝票Noを入力して平坦度を検索します";

    document.getElementById("flatness-summary-body").innerHTML = (flat.summary || [])
      .map((s) => {
        const val = s.value != null ? Number(s.value).toPrecision(4) : "—";
        const note = s.note ? `<br><small class="muted">${s.note}</small>` : "";
        return `<tr>
          <td>${s.label}${note}</td><td>${s.spec}</td><td>${s.unit}</td>
          <td>${s.rule}</td><td>${val}</td><td>${pfSpan(s.pass_fail)}</td>
        </tr>`;
      })
      .join("");

    document.getElementById("flatness-highlight-body").innerHTML = (flat.highlights || [])
      .map((h) => {
        const r = h.row;
        if (!r) return `<tr><td>${h.kind}</td><td colspan="6">—</td></tr>`;
        return `<tr>
          <td>${h.kind}</td><td>${r.no ?? ""}</td>
          <td>${r.ttv ?? ""}</td><td>${r.ltv5 ?? ""}</td><td>${r.ltv5_pwi ?? ""}</td>
          <td>${r.bow ?? ""}</td><td>${r.warp ?? ""}</td>
        </tr>`;
      })
      .join("");
  } catch (err) {
    msg.textContent = err.message;
  }
}

function collectPayload(complete) {
  const headers = [];
  document.querySelectorAll("#header-fields input").forEach((inp) => {
    const code = inp.name.replace("h_", "");
    if (!inp.readOnly) {
      headers.push({ field_code: code, value: inp.value || null });
    }
  });
  const measurements = [];
  document.querySelectorAll("#measurements-body tr").forEach((tr) => {
    const code = tr.dataset.code;
    const inp = tr.querySelector('input[type="number"]');
    const v = inp.value === "" ? null : parseFloat(inp.value);
    measurements.push({ item_code: code, measured_value: v });
  });
  const payload = {
    operator_name: document.querySelector('[name="operator_name"]').value || null,
    headers,
    measurements,
    complete,
  };
  if (processCode === "kensa") {
    payload.input_qty = parseInt(document.querySelector('[name="input_qty"]').value, 10) || null;
    payload.good_qty = parseInt(document.querySelector('[name="good_qty"]').value, 10) || null;
    payload.defect_qty = parseInt(document.querySelector('[name="defect_qty"]').value, 10) || null;
  }
  return payload;
}

async function save(complete) {
  try {
    await api(`/api/lots/${lotId}/process/${processCode}`, {
      method: "PUT",
      body: JSON.stringify(collectPayload(complete)),
    });
    toast(complete ? "完了登録しました" : "下書き保存しました");
    const data = await api(`/api/lots/${lotId}/process/${processCode}`);
    renderForm(data);
  } catch (err) {
    toast(err.message);
  }
}

document.getElementById("btn-draft").addEventListener("click", () => save(false));
document.getElementById("process-form").addEventListener("submit", (e) => {
  e.preventDefault();
  save(true);
});

async function init() {
  if (!lotId || !processCode) location.href = "/";
  const data = await api(`/api/lots/${lotId}/process/${processCode}`);
  renderForm(data);
}

init();
