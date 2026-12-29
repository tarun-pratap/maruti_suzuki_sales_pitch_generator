"""One validation pipeline for seed JSON, XLSX upload and the authenticated JSON API.

parse → canonical VehicleBundle → validate (sheet/row/field/cause) → preview (no inventory writes)
→ commit (idempotent; never blanks a confirmed value silently) → research → invalidate dependents.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import ValidationError

from app.modules.inventory.bundle import VehicleBundle
from app.modules.research.engine import affected_items, changed_sections


def content_hash(b: VehicleBundle) -> str:
    return hashlib.sha256(json.dumps(b.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


def _strip_markers(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_markers(v) for k, v in obj.items() if k != "__row__"}
    if isinstance(obj, list):
        return [_strip_markers(x) for x in obj]
    return obj


def _locate(raw: dict, loc: tuple, default_sheet: str, default_row: int) -> tuple[str, int]:
    node: Any = raw
    sheet, row = raw.get("__row__", (default_sheet, default_row))
    for part in loc:
        try:
            node = node[part]
        except (KeyError, IndexError, TypeError):
            break
        if isinstance(node, dict) and "__row__" in node:
            sheet, row = node["__row__"]
    return sheet, row


def validate_raw(raws: list[dict], source: str) -> tuple[list[VehicleBundle], list[dict]]:
    bundles, errors = [], []
    seen: set[str] = set()
    for i, raw in enumerate(raws):
        default_sheet, default_row = (source, i + 1)
        try:
            b = VehicleBundle.model_validate(_strip_markers(raw))
        except ValidationError as exc:
            for e in exc.errors(include_url=False):
                sheet, row = _locate(raw, tuple(e["loc"]), default_sheet, default_row)
                errors.append({"sheet": sheet, "row": row, "field": ".".join(str(x) for x in e["loc"]) or None,
                               "cause": e["msg"], "stock_id": (raw.get("vehicle") or {}).get("stock_id")})
            continue
        if b.vehicle.stock_id in seen:
            sheet, row = raw.get("__row__", (default_sheet, default_row))
            errors.append({"sheet": sheet, "row": row, "field": "vehicle.stock_id",
                           "cause": f"Duplicate stock_id {b.vehicle.stock_id}", "stock_id": b.vehicle.stock_id})
            continue
        seen.add(b.vehicle.stock_id)
        bundles.append(b)
    return bundles, errors


def parse_json_payload(payload: Any) -> tuple[list[dict], list[dict]]:
    if isinstance(payload, dict) and "vehicles" in payload:
        payload = payload["vehicles"]
    if not isinstance(payload, list):
        return [], [{"sheet": "json", "row": None, "field": None,
                     "cause": "Expected a list of vehicle records or {'vehicles': [...]}"}]
    return [p if isinstance(p, dict) else {} for p in payload], []


# ---------------- merge (never blank a confirmed value) ----------------

LIST_SECTIONS = {"findings": "id", "work_items": "id", "service_entries": "id", "equipment": "id",
                 "inspections": "id", "coverages": "id", "media": "id", "documents": "kind", "paint": "panel",
                 "visibility": "item_id"}


def merge(old: VehicleBundle, new: VehicleBundle) -> tuple[VehicleBundle, list[str]]:
    warnings: list[str] = []
    o = old.model_dump(mode="json")
    n = new.model_dump(mode="json")
    # Scalars in vehicle: blanks keep previous confirmed values.
    for k, v in o["vehicle"].items():
        if n["vehicle"].get(k) is None and v is not None:
            n["vehicle"][k] = v
            warnings.append(f"vehicle.{k}: blank in import; kept previous value")
    for section, key in LIST_SECTIONS.items():
        old_items = {it[key]: it for it in o.get(section, [])}
        new_items = {it[key]: it for it in n.get(section, [])}
        for k, it in old_items.items():
            if k not in new_items:
                n.setdefault(section, []).append(it)
                warnings.append(f"{section}[{k}]: missing in import; kept (removal requires a reviewed correction)")
            else:
                for f, val in it.items():
                    if new_items[k].get(f) is None and val is not None:
                        new_items[k][f] = val
                        warnings.append(f"{section}[{k}].{f}: blank in import; kept previous value")
    return VehicleBundle.model_validate(n), warnings


def diff_summary(old: VehicleBundle | None, new: VehicleBundle) -> dict:
    sections = sorted(changed_sections(old, new))
    return {"changed_sections": sections, "affected_items": affected_items(set(sections)),
            "price_changed": old is not None and old.quote.lines != new.quote.lines,
            "availability_changed": old is not None and old.vehicle.availability != new.vehicle.availability}


def apply_patch(bundle: VehicleBundle, patch: dict) -> VehicleBundle:
    """Reviewed correction. path forms: 'vehicle.field', 'section[ID].field', 'documents[kind].status'."""
    data = bundle.model_dump(mode="json")
    path, value = patch["path"], patch.get("value")
    if path.startswith("vehicle."):
        data["vehicle"][path.split(".", 1)[1]] = value
    elif "[" in path:
        section, rest = path.split("[", 1)
        ident, field = rest.split("].", 1)
        key = LIST_SECTIONS.get(section)
        if key is None:
            raise ValueError(f"Unsupported section {section}")
        items = [it for it in data.get(section, []) if str(it.get(key)) == ident]
        if not items:
            raise ValueError(f"{section}[{ident}] not found")
        items[0][field] = value
    else:
        raise ValueError("Unsupported correction path")
    return VehicleBundle.model_validate(data)
