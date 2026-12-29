"""Slot rendering. The model writes {{FACT_KEY.slot}}; canonical statements use {slot}.
Every figure on every surface is produced here from typed values."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Literal

from app.modules.research.types import Slot
from app.shared.money_inr import fmt_date, inr, km, spoken_date, spoken_inr, spoken_km, words_en, words_hi

Mode = Literal["display", "speech"]

MODEL_SLOT = re.compile(r"\{\{\s*([A-Za-z0-9][A-Za-z0-9_\-]*)\.([a-z_]+)\s*\}\}")
LOCAL_SLOT = re.compile(r"\{([a-z_]+)\}")

_SMALL_EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
_SMALL_HI = ["शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस"]


def render_slot(slot: Slot, locale: str, mode: Mode = "display") -> str:
    hi = locale.startswith("hi")
    v = slot.value
    if slot.kind == "inr" and isinstance(v, int):
        return spoken_inr(v, locale) if mode == "speech" else inr(v)
    if slot.kind == "km" and isinstance(v, int):
        return spoken_km(v, locale) if mode == "speech" else km(v)
    if slot.kind == "date" and isinstance(v, str):
        return spoken_date(v, locale) if mode == "speech" else fmt_date(v, locale)
    if slot.kind in ("count", "months") and isinstance(v, int):
        if 0 <= v <= 10:
            word = _SMALL_HI[v] if hi else _SMALL_EN[v]
        else:
            word = (words_hi(v) if hi else words_en(v)) if mode == "speech" else str(v)
        if slot.kind == "months":
            return f"{word} महीने" if hi else f"{word} months"
        return word
    if slot.kind in ("positions", "text"):
        return (slot.text_hi if hi else slot.text_en) or ""
    return "" if v is None else str(v)


def render_local(template: str, slots: Mapping[str, Slot], locale: str, mode: Mode = "display") -> str:
    def sub(m: re.Match) -> str:
        s = slots.get(m.group(1))
        return render_slot(s, locale, mode) if s else m.group(0)

    out = LOCAL_SLOT.sub(sub, template)
    return out[:1].upper() + out[1:] if out and not locale.startswith("hi") else out


def render_model_text(text: str, facts: Mapping[str, Mapping[str, Slot]], locale: str, mode: Mode = "display") -> str:
    """Render {{FACT.slot}} placeholders. Unknown placeholders are left intact (the validator rejects them)."""

    def sub(m: re.Match) -> str:
        slot = facts.get(m.group(1), {}).get(m.group(2))
        return render_slot(slot, locale, mode) if slot else m.group(0)

    out = MODEL_SLOT.sub(sub, text)
    return normalize_for_speech(out, locale) if mode == "speech" else out


_SPEECH_HI = [
    (re.compile(r"\bCNG\b"), "सी एन जी"), (re.compile(r"\bRC\b"), "आर सी"), (re.compile(r"\bAC\b"), "ए सी"),
    (re.compile(r"\bABS\b"), "ए बी एस"), (re.compile(r"\bEBD\b"), "ई बी डी"), (re.compile(r"\bkm\b"), "किलोमीटर"),
    (re.compile(r"₹"), ""),
]
_SPEECH_EN = [
    (re.compile(r"\bCNG\b"), "C N G"), (re.compile(r"\bRC\b"), "R C"), (re.compile(r"\bkm\b"), "kilometres"),
    (re.compile(r"₹"), ""),
]


def normalize_for_speech(text: str, locale: str) -> str:
    for pat, rep in (_SPEECH_HI if locale.startswith("hi") else _SPEECH_EN):
        text = pat.sub(rep, text)
    return re.sub(r"\s{2,}", " ", text).strip()
