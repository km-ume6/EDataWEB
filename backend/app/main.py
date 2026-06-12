from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, joinedload

from .database import Base, engine, get_db
from .format_config import FORMATS_BY_CODE, SERIES_ORDER
from .models import Lot
from .schemas import (
    AlertOut,
    FlatnessViewOut,
    FormatOut,
    ImportReportOut,
    LotCreate,
    LotDetailOut,
    LotOut,
    ProcessFormOut,
    ProcessSaveIn,
    ThicknessViewOut,
    TransparencyViewOut,
)
from .html_utils import inject_html, serve_html_file, web_path
from .seed import seed
from .settings import ROOT_PATH
from .services import (
    excel_export,
    excel_import,
    flatness_display,
    kensa_report,
    lot_service,
    thickness_display,
    transparency_display,
)

FRONTEND = Path(__file__).resolve().parent.parent.parent / "frontend"

api = FastAPI(title="電子データ WEB", version="1.0.0")
api.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if FRONTEND.exists():
    api.mount("/static", StaticFiles(directory=FRONTEND), name="static")


def _lot_out(lot: Lot) -> LotOut:
    return LotOut(
        id=lot.id,
        lot_no=lot.lot_no,
        format_code=lot.format_version.code if lot.format_version else "",
        product_code=lot.product_code,
        instruction_no=lot.instruction_no,
        customer_name=lot.customer_name,
        process_slip_no=lot.process_slip_no,
        status=lot.status,
        created_at=lot.created_at,
    )


@api.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    from .database import SessionLocal

    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


@api.get("/", response_class=HTMLResponse)
def index():
    return serve_html_file(FRONTEND / "index.html")


@api.get("/lot", response_class=HTMLResponse)
def lot_page():
    return serve_html_file(FRONTEND / "lot.html")


@api.get("/process", response_class=HTMLResponse)
def process_page():
    return serve_html_file(FRONTEND / "process.html")


@api.get("/api/health")
def health(db: Session = Depends(get_db)):
    formats = lot_service.list_formats(db)
    return {
        "status": "ok",
        "formats": [f.code for f in formats],
        "root_path": ROOT_PATH or None,
    }


@api.get("/api/formats", response_model=list[FormatOut])
def list_formats(db: Session = Depends(get_db)):
    rows = lot_service.list_formats(db)
    out = []
    for f in rows:
        spec = FORMATS_BY_CODE.get(f.code)
        out.append(
            FormatOut(
                id=f.id,
                code=f.code,
                name=f.name,
                series=spec.series if spec else f.code.split("-")[0],
                version_no=f.version_no,
                default_instruction_no=spec.default_instruction_no if spec else f.code,
            )
        )
    return out


@api.get("/api/formats/grouped")
def list_formats_grouped(db: Session = Depends(get_db)):
    rows = list_formats(db)
    grouped: dict[str, list[FormatOut]] = {}
    for row in rows:
        grouped.setdefault(row.series or "Other", []).append(row)
    order = [s for s in SERIES_ORDER if s in grouped] + sorted(
        k for k in grouped if k not in SERIES_ORDER
    )
    return {
        "series_order": order,
        "groups": {k: grouped[k] for k in order},
    }


@api.get("/api/alerts", response_model=list[AlertOut])
def alerts(format_code: str | None = None, db: Session = Depends(get_db)):
    return lot_service.list_alerts(db, format_code=format_code)


@api.get("/api/lots", response_model=list[LotOut])
def list_lots(format_code: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Lot).options(joinedload(Lot.format_version))
    if format_code:
        fv = lot_service.resolve_format(db, format_code)
        q = q.filter(Lot.format_version_id == fv.id)
    lots = q.order_by(Lot.created_at.desc()).limit(100).all()
    return [_lot_out(lot) for lot in lots]


@api.post("/api/lots", response_model=LotOut)
def create_lot(data: LotCreate, db: Session = Depends(get_db)):
    lot = lot_service.create_lot(db, data)
    db.refresh(lot)
    lot = (
        db.query(Lot)
        .options(joinedload(Lot.format_version))
        .filter(Lot.id == lot.id)
        .first()
    )
    return _lot_out(lot)


@api.get("/api/lots/{lot_id}", response_model=LotDetailOut)
def get_lot(lot_id: int, db: Session = Depends(get_db)):
    lot = (
        db.query(Lot)
        .options(joinedload(Lot.format_version))
        .filter(Lot.id == lot_id)
        .first()
    )
    if not lot:
        raise HTTPException(404, "LOT not found")
    processes = lot_service.lot_process_statuses(db, lot)
    base = _lot_out(lot)
    return LotDetailOut(**base.model_dump(), processes=processes)


@api.get("/api/lots/{lot_id}/process/{process_code}", response_model=ProcessFormOut)
def get_process_form(lot_id: int, process_code: str, db: Session = Depends(get_db)):
    data = lot_service.get_process_form(db, lot_id, process_code)
    return ProcessFormOut(**data)


@api.put("/api/lots/{lot_id}/process/{process_code}")
def save_process(
    lot_id: int,
    process_code: str,
    data: ProcessSaveIn,
    db: Session = Depends(get_db),
):
    rec = lot_service.save_process(db, lot_id, process_code, data)
    return {"status": rec.status, "process_code": process_code}


@api.post("/api/import", response_model=ImportReportOut)
async def import_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    import tempfile

    suffix = Path(file.filename or "upload.xlsx").suffix or ".xlsx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        result = excel_import.import_workbook(db, tmp_path)
        return ImportReportOut(**result)
    finally:
        tmp_path.unlink(missing_ok=True)


@api.get("/api/lots/{lot_id}/thickness", response_model=ThicknessViewOut)
def get_lot_thickness(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    return ThicknessViewOut(
        **thickness_display.build_thickness_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
        )
    )


@api.get("/api/lots/{lot_id}/transparency", response_model=TransparencyViewOut)
def get_lot_transparency(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    return TransparencyViewOut(
        **transparency_display.build_transparency_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
        )
    )


@api.get("/api/lots/{lot_id}/flatness", response_model=FlatnessViewOut)
def get_lot_flatness(lot_id: int, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    return FlatnessViewOut(
        **flatness_display.build_flatness_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
            format_code=lot.format_version.code if lot.format_version else None,
        )
    )


@api.get("/api/lots/{lot_id}/export")
def export_lot(lot_id: int, db: Session = Depends(get_db)):
    try:
        path = excel_export.export_lot_xlsx(db, lot_id)
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=path.name,
    )


@api.get("/api/lots/{lot_id}/report/{process_code}", response_class=HTMLResponse)
def report_view(lot_id: int, process_code: str, db: Session = Depends(get_db)):
    lot = db.get(Lot, lot_id)
    if not lot:
        raise HTTPException(404, "LOT not found")
    fmt_code = lot.format_version.code if lot.format_version else ""
    data = lot_service.get_process_form(db, lot_id, process_code)
    transparency = None
    flat = None
    thickness = None
    if process_code == "kensa":
        transparency = transparency_display.build_transparency_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
        )
        flat = flatness_display.build_flatness_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
            format_code=fmt_code,
        )
        thickness = thickness_display.build_thickness_view(
            lot_no=lot.lot_no,
            process_slip_no=lot.process_slip_no,
        )

    if process_code == "kensa" and fmt_code == "EPC044-01":
        return HTMLResponse(
            kensa_report.render_epc044_kensa_html(
                lot_no=lot.lot_no,
                format_code=fmt_code,
                headers=data["headers"],
                data=data,
                flat=flat,
                transparency=transparency,
                thickness=thickness,
            )
        )

    rows = ""
    for m in data["measurement_items"]:
        pf = m["pass_fail"] or "—"
        cls = "ok" if pf == "OK" else ("ng" if pf == "NG" else "")
        rows += f"""<tr>
          <td>{m['display_name']}</td>
          <td>{m['spec_center'] or ''}</td>
          <td>±{m['spec_tolerance'] or ''}</td>
          <td>{m['measured_value'] if m['measured_value'] is not None else '—'}</td>
          <td class="{cls}">{pf}</td>
        </tr>"""

    transparency_html = ""
    if transparency:
        transparency_html = _render_transparency_html(transparency)
    flatness_html = ""
    if flat:
        flatness_html = _render_flatness_html(flat)

    headers = data["headers"]
    fmt = data.get("format_code", "")
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<title>帳票 — {data['process_name']} — {data['lot_no']}</title>
<link rel="stylesheet" href="{web_path('/static/css/report.css')}">
</head><body>
<header class="no-print"><a href="{web_path('/')}">← 戻る</a> <button onclick="window.print()">印刷</button></header>
<h1>{data['process_name']}</h1>
<p>品種: <strong>{fmt}</strong> | LOT: <strong>{data['lot_no']}</strong> | 状態: {data['status']}</p>
<table class="meta">
<tr><th>品番</th><td>{headers.get('product_code') or '—'}</td>
    <th>投入数</th><td>{data.get('input_qty') or headers.get('input_qty') or '—'}</td></tr>
<tr><th>ユーザー名</th><td>{headers.get('customer_name') or '—'}</td>
    <th>良品数</th><td>{data.get('good_qty') or headers.get('good_qty') or '—'}</td></tr>
</table>
{transparency_html}
{flatness_html}
<h2>測定結果（検査DB）</h2>
<table class="data"><thead>
<tr><th>項目</th><th>規格</th><th>許容</th><th>実測</th><th>合否</th></tr>
</thead><tbody>{rows or '<tr><td colspan="5">測定データなし</td></tr>'}</tbody></table>
</body></html>"""


def _render_transparency_html(tr: dict) -> str:
    if not tr.get("configured"):
        return f'<section><h2>透過率（外部DB）</h2><p class="muted">{tr.get("message", "")}</p></section>'
    if tr.get("connected") is False:
        return f'<section><h2>透過率（外部DB）</h2><p class="error">{tr.get("message", "")}</p></section>'

    latest = tr.get("latest") or {}
    meta = f"""<p>LOT <strong>{tr.get('lot_no')}</strong> | 伝票No <strong>{tr.get('process_slip_no') or '—'}</strong> |
透過率DB検索キー（列 LotNumber）: <strong>{tr.get('lookup_key') or '—'}</strong>
| 製造指示書No: <strong>{latest.get('instruction_no') or '—'}</strong>
| 日付: <strong>{latest.get('measured_at') or '—'}</strong></p>"""

    sum_rows = ""
    for s in tr.get("summary", []):
        pf = s.get("pass_fail") or "—"
        cls = "ok" if pf == "OK" else ("ng" if pf == "NG" else "")
        val = s.get("value")
        val_s = f"{val:.4g}" if val is not None else "—"
        sum_rows += f"""<tr>
          <td>{s['label']}</td><td>{s['spec']}</td><td>{s['unit']}</td>
          <td>{val_s}</td><td class="{cls}">{pf}</td>
        </tr>"""

    hist = ""
    rows = tr.get("rows") or []
    if len(rows) > 1:
        h_rows = ""
        for r in rows:
            h_rows += f"""<tr>
              <td>{r.get('instruction_no') or ''}</td>
              <td>{r.get('center') if r.get('center') is not None else ''}</td>
              <td>{r.get('of') if r.get('of') is not None else ''}</td>
              <td>{r.get('angle90') if r.get('angle90') is not None else ''}</td>
              <td>{r.get('measured_at') or ''}</td>
            </tr>"""
        hist = f"""<h3>履歴（{len(rows)}件・日付降順）</h3>
        <table class="data"><thead>
        <tr><th>製造指示書No</th><th>中央</th><th>OF</th><th>R</th><th>日付</th></tr>
        </thead><tbody>{h_rows}</tbody></table>"""

    note = f'<p class="muted">{tr["message"]}</p>' if tr.get("message") else ""
    return f"""<section>
<h2>透過率（透過率DB / Practice）</h2>
{meta}
{note}
<h3>Tra.[%] @365nm（最新1件）</h3>
<table class="data"><thead>
<tr><th>測定位置</th><th>規格</th><th>単位</th><th>実測</th><th>合否</th></tr>
</thead><tbody>{sum_rows or '<tr><td colspan="5">データなし</td></tr>'}</tbody></table>
{hist}
</section>"""


def _fmt_measure(v) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.2f}"
    except (TypeError, ValueError):
        return "—"


def _pf_cell(pf: str | None) -> str:
    if not pf:
        return "—"
    cls = "ok" if pf == "OK" else ("ng" if pf == "NG" else "")
    return f'<span class="{cls}">{pf}</span>'


def _render_flatness_html(flat: dict) -> str:
    if not flat.get("configured"):
        return f'<section class="report-block"><h2>平坦度</h2><p class="muted">{flat.get("message", "")}</p></section>'
    if flat.get("connected") is False:
        return f'<section class="report-block"><h2>平坦度</h2><p class="error">{flat.get("message", "")}</p></section>'

    measured_at = flat.get("measured_at") or "—"
    grid = flat.get("report_grid") or []
    n = max(len(grid), 1)
    spot_hints = ""
    if grid:
        g0 = grid[0]
        hints = [
            (g0.get("col_3_label"), "③"),
            (g0.get("col_4_label"), "④"),
            (g0.get("col_5_label"), "⑤"),
        ]
        parts = [f"{col}{label}" for label, col in hints if label]
        if parts:
            spot_hints = " / ".join(parts)

    grid_rows = ""
    for i, g in enumerate(grid):
        note = g.get("note")
        pf = _pf_cell(g.get("pass_fail"))
        lot_s = _fmt_measure(g.get("lot_value"))
        if note and g.get("lot_value") is None:
            lot_s = f'<small class="muted">{note}</small>'
        flatness_cell = ""
        if i == 0:
            flatness_cell = (
                f'<th rowspan="{n}" class="flatness-side">'
                "Flatness<br><span class=\"sub\">5 × 5</span><br>"
                "<span class=\"sub\">外周1mm除外</span></th>"
            )
        grid_rows += f"""<tr>
          {flatness_cell}
          <th class="metric-name">{g['label']}</th>
          <td class="spec">{g['spec']}</td>
          <td class="unit">{g['unit']}</td>
          <td class="num">{_fmt_measure(g.get('col_max'))}</td>
          <td class="num">{_fmt_measure(g.get('col_min'))}</td>
          <td class="num">{_fmt_measure(g.get('col_3'))}</td>
          <td class="num">{_fmt_measure(g.get('col_4'))}</td>
          <td class="num">{_fmt_measure(g.get('col_5'))}</td>
          <td class="num lot-max">{lot_s}</td>
          <td class="pf">{pf}</td>
        </tr>"""

    if not grid_rows:
        grid_rows = f"""<tr>
          <th rowspan="1" class="flatness-side">Flatness<br><span class="sub">5 × 5</span></th>
          <td colspan="10" class="muted">測定データなし（伝票No＝平坦度DBの LOT番号）</td>
        </tr>"""

    slip = flat.get("process_slip_no") or "—"
    prefix = flat.get("flatness_lookup_prefix") or flat.get("flatness_lookup_key") or "—"
    spot_lot = flat.get("spot_lot_no") or "—"
    spot_line = f"　|　③〜⑤参照LOT: <strong>{spot_lot}</strong>（{spot_hints}）" if spot_hints else ""
    return f"""<section class="report-block flatness-block">
<h2>平坦度</h2>
<p class="report-meta">伝票No: <strong>{slip}</strong>
　|　平坦度DB検索（LOT番号 先頭6文字）: <strong>{prefix}</strong>
　|　測定点数: <strong>{flat.get('row_count', 0)}</strong>{spot_line}</p>
<table class="flatness-grid">
<thead>
  <tr>
    <th class="flatness-side-h"></th>
    <th>項目</th>
    <th>規格</th>
    <th>単位</th>
    <th>①<br><span class="sub">MAX</span></th>
    <th>②<br><span class="sub">MIN</span></th>
    <th>③<br><span class="sub">{grid[0].get('col_3_label', '') if grid else ''}</span></th>
    <th>④<br><span class="sub">{grid[0].get('col_4_label', '') if grid else ''}</span></th>
    <th>⑤<br><span class="sub">{grid[0].get('col_5_label', '') if grid else ''}</span></th>
    <th>Max</th><th>合否</th>
  </tr>
</thead>
<tbody>
{grid_rows}
</tbody>
</table>
<p class="flatness-date"><strong>平坦度測定日:</strong> {measured_at}</p>
</section>"""


if ROOT_PATH:
    app = FastAPI(title="電子データ WEB", version="1.0.0")
    app.mount(ROOT_PATH, api)
else:
    app = api
