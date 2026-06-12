"""EPC044-01 検査シートレイアウト（N170A80R032216ES.xlsx 検査シート準拠）。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PosCols:
    """①〜⑤ + Max 列（Excel W/AC/AI/AO/AU/BA 相当）。"""

    enabled: bool = True


@dataclass(frozen=True)
class RefMeasurementRow:
    label: str
    spec: str
    unit: str
    source: str
    note: str = ""


# 受入前不良（行9-11）
UKEIRE_DEFECT_COLS: tuple[str, ...] = (
    "ワレ",
    "クラック",
    "カケチップ",
    "ラップキズ",
    "スリキズ",
    "Rキズ",
    "RRキズ",
    "Rスリキズ",
    "キズ",
    "厚み",
    "平坦度",
    "その他",
    "余り",
)

# 検査工程不良（行49-50）
KENSA_DEFECT_COLS: tuple[str, ...] = (
    "クラック",
    "カケ",
    "キズ",
    "ラップキズ",
    "Rラップ",
    "Rキズ",
    "Rシミ",
    "汚れ",
    "平坦度不良",
    "透過率",
    "Hミス",
    "品質用",
)

# 他工程参照の測定項目（平坦度・TV5除く）
REF_MEASUREMENT_ROWS: tuple[RefMeasurementRow, ...] = (
    RefMeasurementRow("Diameter", "200 ± 0.2", "mm", "ベベリング"),
    RefMeasurementRow("notch depth", "1.125 ± 0.125", "mm", "ベベリング"),
    RefMeasurementRow("notch angle", "90 +5 /-1", "°", "ベベリング"),
    RefMeasurementRow("OF", "14 ± 2", "mm", "ベベリング"),
    RefMeasurementRow("FOF", "14 ± 2", "mm", "ベベリング"),
    RefMeasurementRow("Surface cut", "170° ± 12′", "—", "スライス", "回転方向 / あおり方向"),
    RefMeasurementRow("notch", "X ± 12′", "—", "ベベリング"),
    RefMeasurementRow("SOF", "270 ± 2", "°", "ベベリング", "加工精度にて1°以内保証"),
    RefMeasurementRow("TOF", "Left 90 ± 2", "°", "ベベリング", "加工精度にて1°以内保証"),
    RefMeasurementRow("FOF", "Right 45 ± 2", "°", "ベベリング", "加工精度にて1°以内保証"),
    RefMeasurementRow("表面粗さ", "Rrms ≦ 0.35", "nm", "—", "外注研磨業者管理基準"),
    RefMeasurementRow("Curie (DTA)", "1131.5 ～ 1135.5", "℃", "—"),
    RefMeasurementRow("極性", "極性確認 +170Y", "—", "—"),
    RefMeasurementRow("クロスニコル検査", "—", "—", "—"),
    RefMeasurementRow("透過率", "17.5 ～ 27", "%", "透過率DB", "中央 / OF / R"),
    RefMeasurementRow("Tra.〔％〕＠365nm <2.0", "R面", "—", "—"),
    RefMeasurementRow("裏面粗さ", "Ra 0.1 ～ 0.2", "μm", "ラップ"),
    RefMeasurementRow("体積抵抗率", "Max 1.7241 / Min 0.5", "×10¹⁰ Ω·cm", "Black処理"),
    RefMeasurementRow("体積導電率", "Max 2 / Min 0.58", "×10⁻¹⁰ S/cm", "Black処理"),
)

TV5_SPEC = "535 ± 20 μm（厚さ）"
TV5_SOURCE = "外注厚み粗さDB"
TV5_POSITIONS = ("№1", "№2", "№3", "№4", "№5")

# 平坦度（DB参照・Excel 行42-48）
FLATNESS_METRICS: tuple[tuple[str, str, str], ...] = (
    ("TTV", "< 5.0", "μm"),
    ("LTV", "< 0.4", "μm"),
    ("PLTV", "100", "%"),
    ("Bow", "± 30", "μm"),
    ("WARP", "< 60", "μm"),
    ("TIR", "< 5", "μm"),
    ("LTIR", "< 0.4", "μm"),
)

POS_HEADERS = ("①", "②", "③", "④", "⑤", "Max")

# Wafer package（行54-56）— Box № × 7
WAFER_BOX_COUNT = 7

# 出荷記録（行57-66）— 分割出荷ごとに1行
SHIPPING_ROUNDS: tuple[str, ...] = ("１回目", "２回目", "３回目")
SHIPPING_COLUMNS: tuple[tuple[str, str], ...] = (
    ("ship_qty", "出荷数量"),
    ("carrier_qty", "キャリア数"),
    ("stock_qty", "在庫数量"),
    ("ship_confirm", "出荷修了確認"),
)

# 署名・Designation（行67-68）
SIGNOFF_FIELDS: tuple[tuple[str, str], ...] = (
    ("designation", "Designation"),
    ("aoi_done", "AOI測定済みドットゲージ済み"),
    ("final_result", "最終検査結果"),
    ("inspector", "検査確認者"),
    ("inspect_manager", "検査責任者"),
    ("pack_manager", "梱包責任者"),
    ("ship_manager", "出荷責任者"),
)
