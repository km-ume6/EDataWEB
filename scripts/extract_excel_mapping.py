"""Extract cell mappings from NGK028-02.xlsx for import/export."""
from __future__ import annotations

import json
import re
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter

XLSX = Path(r"c:\workspeace\電子データ入力漏れ対策\共有ファイル　NGK028-02.xlsx")
OUT = Path(__file__).resolve().parent.parent / "docs" / "cell-db-mapping.json"

# Common header fields (sheet, label patterns -> db_field)
HEADER_PATTERNS = [
    (r"LOT\s*№?", "lot_no"),
    (r"工程伝票", "process_slip_no"),
    (r"Mat\s*№?", "mat_no"),
    (r"品番", "product_code"),
    (r"ユーザー名", "customer_name"),
    (r"製造指示書", "instruction_no"),
    (r"投入数", "input_qty"),
    (r"良品数", "good_qty"),
    (r"不良数", "defect_qty"),
    (r"過不足数", "overage_shortage"),
]

PROCESS_ORDER = [
    "加工依頼",
    "円筒記録",
    "スライス",
    "ﾍﾞﾍﾞﾘﾝｸﾞ",
    "Black処理",
    "ｴｯｼﾞﾎﾟﾘｯｼｭ",
    "ラップ",
    "グラインダー",
    "CMP",
    "洗浄",
    "検査",
    "エッジＲ測定",
    "№管理表",
]


def find_label_cell(ws, label: str, max_r: int = 30, max_c: int = 30):
    for r in range(1, max_r + 1):
        for c in range(1, max_c + 1):
            v = ws.cell(r, c).value
            if v and str(v).strip() == label:
                return get_column_letter(c) + str(r)
    return None


def find_value_right_of_label(ws, label: str, offset_cols: int = 1):
    for r in range(1, 35):
        for c in range(1, 25):
            v = ws.cell(r, c).value
            if v and str(v).strip() == label:
                vc = c + offset_cols
                return {
                    "label_cell": get_column_letter(c) + str(r),
                    "value_cell": get_column_letter(vc) + str(r),
                }
    return None


def extract_inspection_measurements(ws):
    """検査 sheet: row 12+ has 測定項目 / 規格値."""
    items = []
    for r in range(13, 50):
        name = ws.cell(r, 3).value  # column C
        spec = ws.cell(r, 11).value  # K 規格値
        tol_p = ws.cell(r, 16).value  # P ±
        measured = ws.cell(r, 7).value  # G 実測想定 - scan neighbors
        if not name or str(name).strip() in ("", "測定項目"):
            continue
        name_s = str(name).strip()
        if name_s.startswith("="):
            continue
        items.append(
            {
                "db_field": re.sub(r"[^\w]", "_", name_s).lower().strip("_") or f"item_{r}",
                "display_name": name_s,
                "name_cell": f"C{r}",
                "spec_cell": f"K{r}",
                "tolerance_cell": f"P{r}",
                "value_cell": f"G{r}",
                "result_cell": f"I{r}",
                "row": r,
                "spec_value": spec,
                "tolerance": tol_p,
            }
        )
    return items


def extract_slice_header(ws):
    fields = []
    mapping = [
        ("LOT №", "lot_no", 12),
        ("製造指示書№", "instruction_no", 12),
        ("ユーザー名", "customer_name", 12),
        ("品番", "product_code", 12),
    ]
    for label, db_field, col_offset in mapping:
        loc = find_value_right_of_label(ws, label, col_offset - 3 if col_offset > 3 else 1)
        if not loc:
            # try column M style (label C, value M)
            for r in range(1, 20):
                for c in range(1, 20):
                    v = ws.cell(r, c).value
                    if v and label in str(v):
                        fields.append(
                            {
                                "db_field": db_field,
                                "label": label,
                                "label_cell": get_column_letter(c) + str(r),
                                "value_cell": get_column_letter(c + 10) + str(r)
                                if c < 15
                                else get_column_letter(c + 1) + str(r),
                            }
                        )
                        break
        else:
            loc["db_field"] = db_field
            loc["label"] = label
            fields.append(loc)
    return fields


def build_mapping():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    processes = []
    for i, sheet_name in enumerate(PROCESS_ORDER):
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        proc = {
            "process_code": re.sub(r"[^\w]", "_", sheet_name).strip("_").lower(),
            "process_name": sheet_name,
            "sheet_name": sheet_name,
            "sort_order": i + 1,
            "depends_on": PROCESS_ORDER[i - 1] if i > 0 else None,
            "header_fields": [],
            "measurements": [],
            "required_fields": [],
        }
        # Generic headers scan
        for r in range(1, 25):
            for c in range(1, 20):
                v = ws.cell(r, c).value
                if not v:
                    continue
                s = str(v).strip()
                for pat, db_field in HEADER_PATTERNS:
                    if re.search(pat, s, re.I):
                        value_c = c + 1
                        for try_c in range(c + 1, min(c + 15, ws.max_column + 1)):
                            if ws.cell(r, try_c).value is not None or try_c == c + 10:
                                value_c = try_c
                                break
                        proc["header_fields"].append(
                            {
                                "db_field": db_field,
                                "label": s,
                                "label_cell": get_column_letter(c) + str(r),
                                "value_cell": get_column_letter(value_c) + str(r),
                            }
                        )
                        break

        if sheet_name == "検査":
            proc["measurements"] = extract_inspection_measurements(ws)
            proc["required_fields"] = [
                "lot_no",
                "product_code",
                "input_qty",
                "good_qty",
            ] + [m["db_field"] for m in proc["measurements"][:5]]
        elif sheet_name == "スライス":
            proc["header_fields"] = extract_slice_header(ws) or proc["header_fields"]
            proc["required_fields"] = ["lot_no", "instruction_no", "product_code"]

        processes.append(proc)

    wb.close()
    return {
        "format_version": "NGK028-02",
        "format_version_id": "v1",
        "source_file": str(XLSX.name),
        "processes": processes,
    }


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = build_mapping()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['processes'])} processes)")
