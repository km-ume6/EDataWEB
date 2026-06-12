"""品種（フォーマット版）定義."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

NGK_TEMPLATE = Path(r"c:\workspeace\電子データ入力漏れ対策\共有ファイル　NGK028-02.xlsx")


@dataclass(frozen=True)
class FormatSpec:
    id: str
    code: str
    name: str
    series: str
    version_no: int
    default_instruction_no: str
    template_path: Path | None


FORMATS: tuple[FormatSpec, ...] = (
    FormatSpec(
        id="fv_ngk028_v1",
        code="NGK028-02",
        name="NGK028-02（統一フォーマット）",
        series="NGK",
        version_no=1,
        default_instruction_no="NGK028-02",
        template_path=NGK_TEMPLATE,
    ),
    FormatSpec(
        id="fv_epc028_v1",
        code="EPC028-01",
        name="EPC028-01（028サイズ）",
        series="EPC",
        version_no=1,
        default_instruction_no="EPC028-01",
        template_path=NGK_TEMPLATE,
    ),
    FormatSpec(
        id="fv_epc044_v1",
        code="EPC044-01",
        name="EPC044-01（044サイズ）",
        series="EPC",
        version_no=1,
        default_instruction_no="EPC044-01",
        template_path=Path(r"c:\workspeace\WEB\電子データWEB\N170A80R032216ES.xlsx"),
    ),
)

FORMATS_BY_CODE = {f.code: f for f in FORMATS}
FORMATS_BY_ID = {f.id: f for f in FORMATS}
DEFAULT_FORMAT_CODE = "EPC028-01"

SERIES_ORDER = ("EPC", "NGK")
