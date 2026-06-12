const params = new URLSearchParams(location.search);
const lotId = params.get("id");
const listFormat = params.get("format") || localStorage.getItem("denshi_format_code") || "";
const listHref = listFormat
  ? denshiUrl(`/?format=${encodeURIComponent(listFormat)}`)
  : denshiUrl("/");

async function api(path, options = {}) {
  const res = await fetch(denshiUrl(path), options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail));
  }
  return res.json();
}

async function init() {
  if (!lotId) {
    location.href = denshiUrl("/");
    return;
  }
  document.getElementById("list-link")?.setAttribute("href", listHref);
  const lot = await api(`/api/lots/${lotId}`);
  const slip = lot.process_slip_no ? ` / 伝票No ${lot.process_slip_no}` : "";
  document.getElementById("lot-title").textContent = `[${lot.format_code}] LOT ${lot.lot_no}${slip}`;
  const tbody = document.getElementById("process-body");
  tbody.innerHTML = lot.processes
    .map((p) => {
      let actions = "";
      if (p.process_code === "slice" || p.process_code === "kensa") {
        const edit = p.can_edit
          ? `<a href="${denshiUrl(`/process?lot=${lotId}&process=${p.process_code}`)}">入力</a>`
          : `<span class="muted">前工程未完了</span>`;
        const report = `<a href="${denshiUrl(`/api/lots/${lotId}/report/${p.process_code}`)}" target="_blank">帳票</a>`;
        actions = `${edit} | ${report}`;
      } else {
        actions = `<span class="badge ${p.status}">${p.status}</span>`;
      }
      return `<tr>
        <td>${p.process_name}</td>
        <td><span class="badge ${p.status}">${p.status}</span></td>
        <td>${actions}</td>
      </tr>`;
    })
    .join("");

  document.getElementById("btn-export").addEventListener("click", () => {
    window.location.href = denshiUrl(`/api/lots/${lotId}/export`);
  });
}

init();
