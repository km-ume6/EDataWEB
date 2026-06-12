"""Helpers for reading/writing Excel template cells safely."""
from __future__ import annotations

from openpyxl.cell.cell import MergedCell
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


def resolve_write_addr(ws: Worksheet, addr: str) -> str | None:
    """Return top-left address of merge range; None if not writable."""
    cell = ws[addr]
    if isinstance(cell, MergedCell):
        for merged in ws.merged_cells.ranges:
            if addr in merged:
                return merged.coord.split(":")[0]
        return None
    return addr


def safe_set(ws: Worksheet, addr: str, value) -> bool:
    """Write value to cell, resolving merged ranges. Returns False on skip."""
    target = resolve_write_addr(ws, addr)
    if not target:
        return False
    cell = ws[target]
    if isinstance(cell, MergedCell):
        return False
    # Skip overwriting label/text-only cells that aren't numeric slots
    if cell.value is not None and isinstance(cell.value, str):
        text = cell.value.strip()
        if text and not text.startswith("=") and not _looks_like_empty_slot(text):
            # Allow overwrite only for formula cells or empty-ish placeholders
            if not isinstance(cell.value, str) or cell.value.startswith("="):
                pass
            elif text in ("Ａ", "Ｂ", "Ｃ", "Ｄ", "曲げ", "OF", "R", "Rms", "Ra"):
                return False
    cell.value = value
    return True


def _looks_like_empty_slot(text: str) -> bool:
    return text in ("", "0", "－", "-", "―")


def safe_get(ws: Worksheet, addr: str):
    target = resolve_write_addr(ws, addr) or addr
    return ws[target].value
