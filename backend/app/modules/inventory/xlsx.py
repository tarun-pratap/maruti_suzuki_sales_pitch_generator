"""XLSX ⇄ VehicleBundle mapping. One sheet per record type, linked by stock_id.

List cells use ';' separators. The Vehicles sheet carries the vehicle and per-car singletons using dotted
column names (e.g. accident_history.status, quote.valid_until).
"""

from __future__ import annotations

import io
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, get_args, get_origin

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from pydantic import BaseModel

from app.modules.inventory.bundle import (
    Coverage,
    DocumentStatus,
    Equipment,
    FactVisibility,
    Finding,
    Inspection,
    Media,
    Paint,
    QuoteLine,
    ServiceEntry,
    VehicleBundle,
    WorkItem,
)

CHILD_SHEETS: dict[str, tuple[str, type[BaseModel]]] = {
    "Findings": ("findings", Finding),
    "WorkItems": ("work_items", WorkItem),
    "ServiceEntries": ("service_entries", ServiceEntry),
    "Equipment": ("equipment", Equipment),
    "Documents": ("documents", DocumentStatus),
    "Inspections": ("inspections", Inspection),
    "Coverages": ("coverages", Coverage),
    "Paint": ("paint", Paint),
    "QuoteLines": ("quote.lines", QuoteLine),
    "Media": ("media", Media),
    "Visibility": ("visibility", FactVisibility),
}
SINGLETONS = ("vehicle", "service_history", "certification", "supplementary", "quote")


def _is_list(annotation: Any) -> bool:
    if get_origin(annotation) is list:
        return True
    return any(get_origin(a) is list for a in get_args(annotation))


def _cell(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, list):
        return ";".join(str(x) for x in v)
    if isinstance(v, (dict, BaseModel)):
        return json.dumps(v if isinstance(v, dict) else v.model_dump(mode="json"), ensure_ascii=False)
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return v


def _flatten(prefix: str, model: BaseModel, out: dict[str, Any]) -> None:
    for name in type(model).model_fields:
        val = getattr(model, name)
        key = f"{prefix}{name}"
        if isinstance(val, BaseModel):
            _flatten(f"{key}.", val, out)
        elif key == "quote.lines":
            continue
        else:
            out[key] = _cell(val)


def bundles_to_xlsx(bundles: list[VehicleBundle]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Vehicles"
    rows: list[dict[str, Any]] = []
    for b in bundles:
        row: dict[str, Any] = {}
        for s in SINGLETONS:
            _flatten(f"{s}.", getattr(b, s), row)
        rows.append(row)
    _write(ws, rows)
    for sheet, (path, model) in CHILD_SHEETS.items():
        ws = wb.create_sheet(sheet)
        crow = []
        for b in bundles:
            items = b.quote.lines if path == "quote.lines" else getattr(b, path)
            for it in items:
                r = {"stock_id": b.vehicle.stock_id}
                for name in model.model_fields:
                    r[name] = _cell(getattr(it, name))
                crow.append(r)
        cols = ["stock_id", *model.model_fields]
        _write(ws, crow, cols)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _write(ws, rows: list[dict[str, Any]], cols: list[str] | None = None) -> None:
    if cols is None:
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="E8EEF5")
    for r in rows:
        ws.append([r.get(c) for c in cols])
    for i, c in enumerate(cols, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = min(40, max(12, len(c) + 2))


# ---------------- parse ----------------

def _coerce(v: Any, annotation: Any) -> Any:
    if v is None or (isinstance(v, str) and v.strip() == ""):
        return None
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if _is_list(annotation):
        return [x.strip() for x in str(v).split(";") if x.strip()]
    if isinstance(v, str) and v.strip().upper() in ("TRUE", "FALSE"):
        return v.strip().upper() == "TRUE"
    if isinstance(v, str) and v.strip().startswith(("{", "[")):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _set(d: dict, dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    for p in parts[:-1]:
        d = d.setdefault(p, {})
    d[parts[-1]] = value


def _annotation_for(dotted: str) -> Any:
    model: type[BaseModel] = VehicleBundle
    parts = dotted.split(".")
    ann: Any = None
    for p in parts:
        f = model.model_fields.get(p)
        if f is None:
            return None
        ann = f.annotation
        inner = [a for a in (get_args(ann) or (ann,)) if isinstance(a, type) and issubclass(a, BaseModel)]
        if inner:
            model = inner[0]
    return ann


def xlsx_to_raw(data: bytes) -> tuple[list[dict], list[dict]]:
    """Returns raw bundle dicts (one per stock_id) and structural errors with sheet/row/field/cause."""
    errors: list[dict] = []
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:  # noqa: BLE001
        return [], [{"sheet": None, "row": None, "field": None, "cause": f"Not a readable XLSX file ({exc.__class__.__name__})"}]
    if "Vehicles" not in wb.sheetnames:
        return [], [{"sheet": "Vehicles", "row": None, "field": None, "cause": "Missing 'Vehicles' sheet"}]
    raw: dict[str, dict] = {}
    order: list[str] = []
    row_of: dict[str, int] = {}
    ws = wb["Vehicles"]
    it = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h else "" for h in next(it, [])]
    for idx, values in enumerate(it, start=2):
        if not any(v not in (None, "") for v in values):
            continue
        rec: dict = {}
        for col, v in zip(header, values):
            if not col:
                continue
            ann = _annotation_for(col)
            if ann is None:
                errors.append({"sheet": "Vehicles", "row": idx, "field": col, "cause": "Unknown column"})
                continue
            val = _coerce(v, ann)
            if val is not None:
                _set(rec, col, val)
        sid = str(rec.get("vehicle", {}).get("stock_id", "")).strip().upper()
        if not sid:
            errors.append({"sheet": "Vehicles", "row": idx, "field": "vehicle.stock_id", "cause": "stock_id is required"})
            continue
        if sid in raw:
            errors.append({"sheet": "Vehicles", "row": idx, "field": "vehicle.stock_id", "cause": f"Duplicate stock_id {sid}"})
            continue
        rec.setdefault("quote", {})["lines"] = []
        raw[sid] = rec
        order.append(sid)
        row_of[sid] = idx
    for sheet, (path, model) in CHILD_SHEETS.items():
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        it = ws.iter_rows(values_only=True)
        header = [str(h).strip() if h else "" for h in next(it, [])]
        for idx, values in enumerate(it, start=2):
            if not any(v not in (None, "") for v in values):
                continue
            item: dict = {}
            sid = None
            for col, v in zip(header, values):
                if col == "stock_id":
                    sid = str(v).strip().upper() if v else None
                    continue
                if col not in model.model_fields:
                    if col:
                        errors.append({"sheet": sheet, "row": idx, "field": col, "cause": "Unknown column"})
                    continue
                val = _coerce(v, model.model_fields[col].annotation)
                if val is not None:
                    item[col] = val
            if not sid or sid not in raw:
                errors.append({"sheet": sheet, "row": idx, "field": "stock_id",
                               "cause": f"stock_id '{sid}' does not match a row in Vehicles"})
                continue
            item["__row__"] = (sheet, idx)
            if path == "quote.lines":
                raw[sid]["quote"]["lines"].append(item)
            else:
                raw[sid].setdefault(path, []).append(item)
    out = []
    for sid in order:
        r = raw[sid]
        r["__row__"] = ("Vehicles", row_of[sid])
        out.append(r)
    return out, errors


if __name__ == "__main__":  # Regenerate the sample workbook: uv run python -m app.modules.inventory.xlsx
    import sys

    from app.modules.inventory.fixtures import FIXTURES, load_bundles

    _, _bundles = load_bundles("noida_dealer.json")
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else FIXTURES / "sample_import.xlsx"
    target.write_bytes(bundles_to_xlsx(_bundles))
    print(f"wrote {target}")
