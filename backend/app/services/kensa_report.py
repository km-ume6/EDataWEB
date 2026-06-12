"""検査帳票 HTML（品種別レイアウト）。"""
from __future__ import annotations

from typing import Any

from ..html_utils import web_path
from ..kensa_layouts.epc044 import (
    FLATNESS_METRICS,
    KENSA_DEFECT_COLS,
    REF_MEASUREMENT_ROWS,
    SHIPPING_COLUMNS,
    SHIPPING_ROUNDS,
    SIGNOFF_FIELDS,
    TV5_SOURCE,
    TV5_SPEC,
    UKEIRE_DEFECT_COLS,
    WAFER_BOX_COUNT,
)


def _dash() -> str:
    return "—"


def _pos_cells(n: int = 6) -> str:
    return "".join(f"<td class='num'>{_dash()}</td>" for _ in range(n))


def _fmt_val(v) -> str:
    if v is None:
        return _dash()
    try:
        return f"{float(v):.3g}"
    except (TypeError, ValueError):
        return str(v)


def _pf_span(pf: str | None) -> str:
    if not pf:
        return _dash()
    cls = "ok" if pf == "OK" else ("ng" if pf == "NG" else "")
    return f'<span class="{cls}">{pf}</span>'


def _render_qty_defect_table(
    title: str,
    summary_cols: tuple[tuple[str, str], ...],
    defect_cols: tuple[str, ...],
    row_labels: tuple[str, ...],
    note: str,
) -> str:
    sum_head = "".join(f"<th>{label}</th>" for label, _ in summary_cols)
    defect_head = "".join(f"<th>{c}</th>" for c in defect_cols)
    body = ""
    for rl in row_labels:
        body += f"<tr><th>{rl}</th>"
        body += "".join(f"<td class='num'>{_dash()}</td>" for _ in summary_cols)
        body += "".join(f"<td class='num'>{_dash()}</td>" for _ in defect_cols)
        body += "</tr>"
    return f"""
<section class="report-block">
  <h2>{title}</h2>
  <p class="muted small">{note}</p>
  <div class="table-scroll">
  <table class="data qty-defect-table">
    <thead>
      <tr><th>区分</th>{sum_head}{defect_head}</tr>
    </thead>
    <tbody>{body}</tbody>
  </table>
  </div>
</section>"""


def _render_epc044_flatness(flat: dict | None) -> str:
    if not flat or not flat.get("configured"):
        msg = (flat or {}).get("message", "平坦度DB未設定")
        return f'<section class="report-block"><h2>Flatness</h2><p class="muted">{msg}</p></section>'
    if flat.get("connected") is False:
        return f'<section class="report-block"><h2>Flatness</h2><p class="error">{flat.get("message")}</p></section>'

    measured_at = flat.get("measured_at") or _dash()
    grid_by_label = {g.get("label"): g for g in (flat.get("report_grid") or [])}
    n = len(FLATNESS_METRICS)
    rows_html = ""
    for i, (label, spec, unit) in enumerate(FLATNESS_METRICS):
        grid_row = grid_by_label.get(label)
        side = ""
        if i == 0:
            side = (
                f'<th rowspan="{n}" class="flatness-side">Flatness<br>'
                '<span class="sub">5 × 5</span><br><span class="sub">外周1mm除外</span></th>'
            )
        pos_html = _pos_cells(6)
        if grid_row:
            pos_vals = [
                grid_row.get("col_max"),
                grid_row.get("col_min"),
                grid_row.get("col_3"),
                grid_row.get("col_4"),
                grid_row.get("col_5"),
                grid_row.get("lot_value"),
            ]
            pos_html = "".join(f"<td class='num'>{_fmt_val(v)}</td>" for v in pos_vals)
        rows_html += f"""<tr>
          {side}
          <th class="metric-name">{label}</th>
          <td class="spec">{spec}</td>
          <td class="unit">{unit}</td>
          {pos_html}
        </tr>"""

    prefix = flat.get("flatness_lookup_prefix") or _dash()
    return f"""
<section class="report-block flatness-block">
  <h2>Flatness（平坦度DB）</h2>
  <p class="report-meta">LOT番号先頭6文字: <strong>{prefix}</strong>
  　|　参照LOT: <strong>{flat.get('spot_lot_no') or _dash()}</strong>
  　|　<strong>平坦度測定日:</strong> {measured_at}</p>
  <table class="flatness-grid">
    <thead>
      <tr>
        <th class="flatness-side-h"></th><th>項目</th><th>規格</th><th>単位</th>
        <th>①</th><th>②</th><th>③</th><th>④</th><th>⑤</th><th>Max</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
</section>"""


def _render_tv5_rows(thickness: dict | None) -> str:
    pos_labels = (thickness or {}).get("position_labels") or ["①", "②", "③", "④", "⑤"]
    pos_head = "".join(f"<th>{p}</th>" for p in pos_labels)
    header = f"""
<tr class="section-row"><td colspan="10"><strong>TV5（厚さμm）</strong> — {TV5_SPEC} — {TV5_SOURCE}</td></tr>
<tr class="tv5-head"><th></th>{pos_head}<th>∦</th><th>Max</th><th>合否</th></tr>"""

    if not thickness or not thickness.get("configured"):
        msg = (thickness or {}).get("message", "厚みDB未設定")
        return header + f"<tr><td colspan='9' class='muted'>{msg}</td></tr>"
    if thickness.get("connected") is False:
        return header + f"<tr><td colspan='9' class='error'>{thickness.get('message')}</td></tr>"
    if not thickness.get("rows"):
        return header + f"<tr><td colspan='9' class='muted'>{thickness.get('message') or 'データなし'}</td></tr>"

    body = ""
    for row in thickness.get("rows") or []:
        cells = "".join(
            f"<td class='num'>{_fmt_val(v)}</td>" for v in (row.get("positions") or [])
        )
        body += f"""<tr class="tv5-data">
          <th class="tv5-pos">{row.get('label', '')}</th>
          {cells}
          <td class="num">{_fmt_val(row.get('row_range'))}</td>
          <td class="num">{_fmt_val(row.get('row_max'))}</td>
          <td class="pf">{_pf_span(row.get('pass_fail'))}</td>
        </tr>"""
    return header + body


def _render_wafer_package() -> str:
    box_heads = "".join(f"<th>Box №{i}</th>" for i in range(1, WAFER_BOX_COUNT + 1))
    start_cells = "".join(f"<td class='num'>{_dash()}</td>" for _ in range(WAFER_BOX_COUNT))
    range_cells = "".join(
        f"<td class='num range'>{_dash()}<span class='tilde'>～</span>{_dash()}</td>"
        for _ in range(WAFER_BOX_COUNT)
    )
    return f"""
<section class="report-block wafer-package-block">
  <h2>Wafer package</h2>
  <p class="muted small">Excel 行54-56。Box № ごとの Pcs 範囲（開始～終了）。★ 入力予定</p>
  <div class="table-scroll">
  <table class="data wafer-package-table">
    <thead>
      <tr><th class="side-label" rowspan="2">Wafer<br>package</th>{box_heads}</tr>
      <tr><th class="sub" colspan="{WAFER_BOX_COUNT}">Pcs.</th></tr>
    </thead>
    <tbody>
      <tr><th class="sub">開始</th>{start_cells}</tr>
      <tr><th class="sub">範囲</th>{range_cells}</tr>
    </tbody>
  </table>
  </div>
</section>"""


def _render_shipping_records() -> str:
    col_heads = "".join(f"<th>{label}</th>" for _, label in SHIPPING_COLUMNS)
    unit_heads = "".join(f"<th class='unit'>Pcs.</th>" for _ in SHIPPING_COLUMNS)
    rows = ""
    for rnd in SHIPPING_ROUNDS:
        cells = "".join(f"<td class='num'>{_dash()}</td>" for _ in SHIPPING_COLUMNS)
        rows += f"<tr><th class='round-label'>{rnd}</th>{cells}</tr>"

    return f"""
<section class="report-block shipping-block">
  <h2>出荷記録</h2>
  <p class="muted small">検査工程内で分割出荷する場合の記録（最大3回）。在庫数量は前回残から自動計算予定。★ 入力予定</p>
  <table class="data shipping-table">
    <thead>
      <tr>
        <th class="round-col">回</th>
        {col_heads}
      </tr>
      <tr class="unit-row">
        <th></th>
        {unit_heads}
      </tr>
    </thead>
    <tbody>
      {rows}
      <tr class="ship-staff-row">
        <th>出荷担当者</th>
        <td colspan="{len(SHIPPING_COLUMNS)}" class="staff-cell">{_dash()}</td>
      </tr>
    </tbody>
  </table>
</section>"""


def _render_signoff_footer() -> str:
    heads = "".join(f"<th>{label}</th>" for _, label in SIGNOFF_FIELDS)
    vals = "".join(f"<td>{_dash()}</td>" for _ in SIGNOFF_FIELDS)
    return f"""
<section class="report-block signoff-block">
  <h2>Designation・確認</h2>
  <p class="muted small">Excel 行67-68。最終確認者・責任者欄。★ 入力予定</p>
  <div class="table-scroll">
  <table class="data signoff-table">
    <thead><tr>{heads}</tr></thead>
    <tbody><tr>{vals}</tr></tbody>
  </table>
  </div>
</section>"""


def _render_transparency_row(tr: dict | None) -> str:
    if not tr or not tr.get("configured") or tr.get("connected") is False:
        msg = (tr or {}).get("message", "透過率DB未接続")
        return f'<tr><td>透過率</td><td>17.5 ～ 27</td><td>%</td><td class="source">透過率DB</td><td colspan="6" class="muted">{msg}</td></tr>'
    latest = tr.get("latest") or {}
    vals = [latest.get("center"), latest.get("of"), latest.get("angle90")]
    pos = "".join(f"<td class='num'>{_fmt_val(v)}</td>" for v in vals)
    return f"""<tr>
      <td>透過率</td><td>17.5 ～ 27</td><td>%</td><td class="source">透過率DB</td>
      {pos}<td class='num'>{_dash()}</td><td class='num'>{_dash()}</td><td class='num'>{_dash()}</td>
    </tr>"""


def render_epc044_kensa_html(    *,
    lot_no: str,
    format_code: str,
    headers: dict[str, Any],
    data: dict[str, Any],
    flat: dict | None,
    transparency: dict | None,
    thickness: dict | None = None,
) -> str:
    ukeire = _render_qty_defect_table(
        "過不足数・受入前不良",
        (("input_qty", "投入数"), ("good_qty", "良品数"), ("defect_qty", "不良数")),
        UKEIRE_DEFECT_COLS,
        ("受入",),
        "Excel 上段（行9-11）。受入前の投入・良品・不良。★ 入力予定: 良品数・各不良数",
    )

    ref_rows = ""
    tv5_inserted = False
    for row in REF_MEASUREMENT_ROWS:
        if not tv5_inserted and row.label == "Surface cut":
            ref_rows += _render_tv5_rows(thickness)
            tv5_inserted = True
        if row.label == "透過率":
            ref_rows += _render_transparency_row(transparency)
            continue
        note = f"<br><small class='muted'>{row.note}</small>" if row.note else ""
        ref_rows += f"""<tr>
          <td>{row.label}{note}</td>
          <td>{row.spec}</td>
          <td>{row.unit}</td>
          <td class="source">{row.source}</td>
          {_pos_cells(6)}
        </tr>"""
    if not tv5_inserted:
        ref_rows += _render_tv5_rows(thickness)

    thickness_meta = ""
    if thickness and thickness.get("connected") and thickness.get("row_count"):
        thickness_meta = (
            f"<p class='muted small'>TV5（外注厚み粗さDB）LOTNo=<strong>{thickness.get('lookup_key')}</strong>"
            f" / {thickness.get('row_count')}件 / 全体Max={_fmt_val(thickness.get('overall_max'))}"
            f" / 合否 {_pf_span(thickness.get('pass_fail'))}</p>"
        )

    measurements = f"""
<section class="report-block">
  <h2>測定項目</h2>
  <p class="muted small">TV5＝厚さμm（外注厚み粗さDB）。平坦度以外の多くは他工程シート参照。</p>
  {thickness_meta}
  <div class="table-scroll">
  <table class="data measure-sheet tv5-grid">
    <thead>
      <tr>
        <th>測定項目</th><th>規格値</th><th>単位</th><th>参照</th>
        <th>①</th><th>②</th><th>③</th><th>④</th><th>⑤</th><th>Max</th>
      </tr>
    </thead>
    <tbody>
      {ref_rows}
    </tbody>
  </table>
  </div>
</section>"""

    flatness = _render_epc044_flatness(flat)

    kensa_defect = _render_qty_defect_table(
        "最終検査（検査工程不良）",
        (("input_total", "投入総数"), ("inspect_total", "検査総数"), ("final_good", "最終良品数")),
        KENSA_DEFECT_COLS,
        ("合格",),
        "Excel 下段（行49-50）。検査工程で発生した不良。★ 入力予定: 最終良品数・各不良数",
    )

    slip = headers.get("process_slip_no") or data.get("process_slip_no") or _dash()
    product = headers.get("product_code") or _dash()
    customer = headers.get("customer_name") or _dash()

    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>検査 — {lot_no} — {format_code}</title>
<link rel="stylesheet" href="{web_path('/static/css/report.css')}">
<link rel="stylesheet" href="{web_path('/static/css/epc044-kensa.css')}">
</head><body>
<header class="no-print report-nav">
  <a href="{web_path('/')}">← 戻る</a>
  <button type="button" onclick="window.print()">印刷</button>
</header>

<div class="sheet-title">
  <h1>検査・出荷作業記録</h1>
  <p class="subtitle">検査成績書 — <strong>{format_code}</strong></p>
</div>

<table class="meta epc044-header">
  <tr><th>ユーザー名</th><td>{customer}</td><th>LOT №</th><td>{lot_no}</td></tr>
  <tr><th>工程伝票№</th><td>{slip}</td><th>品番</th><td>{product}</td></tr>
  <tr><th>Mat №</th><td colspan="3">{headers.get('mat_no') or _dash()}</td></tr>
</table>

{ukeire}
{measurements}
{flatness}
{kensa_defect}
{_render_wafer_package()}
{_render_shipping_records()}
{_render_signoff_footer()}

<p class="muted small footnote">EPC044-01（N170A80R032216ES.xlsx 検査シート準拠）。グレーアウトセルは非表示。</p>
</body></html>"""
