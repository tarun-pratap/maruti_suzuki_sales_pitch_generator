"""One-page A4 proposal PDF rendered by Playwright Chromium from the validated proposal snapshot.

Mandatory content (never pruned): fictional-demo mark, vehicle identity, dated price basis and lines, every
notice, condition (findings, before-delivery commitments, buyer costs), top advantages, dealer reference,
revision, offer validity and next action. Optional content is pruned before any text is shrunk; if the
mandatory content still cannot fit on one page the export is blocked with an actionable message.
Fonts are the bundled Noto subsets (Latin, Latin-ext for ₹, Devanagari), embedded as data URIs.
"""

from __future__ import annotations

import asyncio
import base64
import html
import io
import sys
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from app.shared.money_inr import group_indian, inr

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
# A4 at 96 dpi with 11 mm margins: 188 mm × 275 mm printable.
PRINT_W_PX = round(188 / 25.4 * 96)
PRINT_H_PX = round(275 / 25.4 * 96)


class PdfBlocked(Exception):
    pass


L = {
    "en-IN": {
        "fictional": "Fictional demo — not a real offer or listing", "price": "Quoted price",
        "before_ins": "before insurance", "quote_dated": "Quote dated", "valid_until": "valid until",
        "pending": "pending", "advantages": "Why this car", "story": "Your drive", "attention": "Please note",
        "condition": "Condition and costs", "completed": "Work completed", "before_delivery": "Before delivery",
        "you_may_pay": "You may pay", "findings": "Recorded findings", "next": "Next step", "ref": "Reference",
        "revision": "Revision", "issued": "Issued", "invalid": "Not a valid offer", "km": "km", "owner": "owner(s)",
        "proof": "Record", "included": "Included", "excluded": "Not included", "details": "Records on file",
        "next_actions": {"test_drive_preference": "Test drive preference recorded — subject to clearance; no drive "
                                                  "is confirmed.", "visit_again": "Visit again to see the car.",
                         "call_back": "The dealership will call back with your consent.",
                         "think_it_over": "Take your time; this proposal shows its validity date."},
        "reasons": {"superseded": "a newer proposal exists", "unavailable": "car no longer available",
                    "price_changed": "price changed", "record_updated": "the car's record changed",
                    "quote_expired": "quote expired"},
        "fuel": {"cng": "CNG", "petrol": "Petrol", "diesel": "Diesel", "hybrid": "Hybrid", "electric": "Electric"},
        "gearbox": {"manual": "Manual", "automatic": "Automatic", "amt": "AMT", "cvt": "CVT", "dct": "DCT"},
    },
    "hi-IN": {
        "fictional": "काल्पनिक डेमो — असली ऑफ़र या लिस्टिंग नहीं", "price": "कोटेशन की क़ीमत",
        "before_ins": "बीमा से पहले", "quote_dated": "कोटेशन की तारीख़", "valid_until": "मान्य",
        "pending": "बाकी", "advantages": "यह कार क्यों", "story": "आपकी ड्राइव", "attention": "ध्यान दें",
        "condition": "हालत और ख़र्च", "completed": "पूरा हुआ काम", "before_delivery": "डिलीवरी से पहले",
        "you_may_pay": "आपको देना पड़ सकता है", "findings": "दर्ज बातें", "next": "अगला कदम", "ref": "संदर्भ",
        "revision": "संस्करण", "issued": "जारी", "invalid": "यह अब मान्य ऑफ़र नहीं है", "km": "किमी",
        "owner": "मालिक", "proof": "रिकॉर्ड", "included": "शामिल", "excluded": "शामिल नहीं",
        "details": "फ़ाइल में रिकॉर्ड",
        "next_actions": {"test_drive_preference": "टेस्ट ड्राइव की इच्छा दर्ज — मंज़ूरी के बाद ही; अभी कोई ड्राइव तय "
                                                  "नहीं है।", "visit_again": "कार देखने फिर आइए।",
                         "call_back": "आपकी अनुमति से डीलरशिप फ़ोन करेगी।",
                         "think_it_over": "आराम से सोचिए; इस प्रस्ताव पर उसकी मान्यता की तारीख़ लिखी है।"},
        "reasons": {"superseded": "नया प्रस्ताव मौजूद है", "unavailable": "कार अब उपलब्ध नहीं",
                    "price_changed": "क़ीमत बदल गई", "record_updated": "कार का रिकॉर्ड बदल गया",
                    "quote_expired": "कोटेशन की मान्यता ख़त्म"},
        "fuel": {"cng": "सीएनजी", "petrol": "पेट्रोल", "diesel": "डीज़ल", "hybrid": "हाइब्रिड", "electric": "इलेक्ट्रिक"},
        "gearbox": {"manual": "मैनुअल", "automatic": "ऑटोमैटिक", "amt": "एएमटी", "cvt": "सीवीटी", "dct": "डीसीटी"},
    },
}


@lru_cache
def _font_css() -> str:
    faces = []
    for w in (400, 600, 700):
        for fam, fname in (("PdfLatin", f"noto-sans-latin-{w}-normal.woff2"),
                           ("PdfLatinExt", f"noto-sans-latin-ext-{w}-normal.woff2"),
                           ("PdfDeva", f"noto-sans-devanagari-devanagari-{w}-normal.woff2")):
            data = base64.b64encode((FONT_DIR / fname).read_bytes()).decode()
            faces.append(f"@font-face{{font-family:'{fam}';font-weight:{w};"
                         f"src:url(data:font/woff2;base64,{data}) format('woff2');}}")
    return "\n".join(faces)


def _e(s: object) -> str:
    return html.escape("" if s is None else str(s))


def _inr(n: int | None) -> str:
    return "—" if n is None else inr(n)


def build_html(snap: dict, validity: dict, level: int = 0) -> str:
    loc = snap.get("locale", "en-IN")
    t = L["hi-IN" if loc.startswith("hi") else "en-IN"]
    idn, price, cond = snap["identity"], snap["price"], snap["condition"]
    pitch = snap.get("pitch") or {}
    hooks = pitch.get("hooks") or []
    n_hooks = 5 if level < 3 else 3
    parts: list[str] = []
    parts.append(f'<div class="demo">{_e(t["fictional"])}</div>')
    if not validity.get("valid_offer", True):
        rs = ", ".join(t["reasons"].get(r, r) for r in validity.get("reasons", []))
        parts.append(f'<div class="invalid">{_e(t["invalid"])}: {_e(rs)}</div>')
    owners = idn.get("owner_count")
    parts.append(
        f'<header><div><h1>{_e(idn.get("year"))} {_e(idn["model"])} {_e(idn["variant"])}</h1>'
        f'<p class="sub">{_e(t["fuel"].get(idn["fuel"], idn["fuel"]))} · '
        f'{_e(t["gearbox"].get(idn["gearbox"], idn["gearbox"]))} · '
        f'{_e(group_indian(idn["odometer_km"]) if idn.get("odometer_km") is not None else "—")} '
        f'{_e(t["km"])}' + (f' · {owners} {_e(t["owner"])}' if owners else "") +
        f' · {_e(idn["stock_id"])}</p></div>'
        f'<div class="price"><div class="amt">{_inr(price["total_before_insurance_inr"])}</div>'
        f'<div class="basis">{_e(t["before_ins"])}</div></div></header>')
    lines = "".join(
        f'<tr><td>{_e(li["label_hi"] if loc.startswith("hi") else li["label_en"])}</td>'
        f'<td class="r">{_inr(li["amount_inr"]) if li["amount_inr"] is not None else _e(t["pending"])}</td></tr>'
        for li in price["lines"])
    parts.append(f'<section class="quote"><table>{lines}</table><p class="small">{_e(t["quote_dated"])} '
                 f'{_e(price["quote_date"])}' + (f' · {_e(t["valid_until"])} {_e(price["valid_until"])}'
                                                 if price.get("valid_until") else "") + "</p></section>")
    if snap.get("notices"):
        items = "".join(f'<li class="{_e(n["severity"])}"><b>{_e(n["title"])}</b>'
                        + (f' — {_e(n["detail"])}' if n.get("detail") else "") + "</li>" for n in snap["notices"])
        parts.append(f'<section class="notice"><h2>{_e(t["attention"])}</h2><ul>{items}</ul></section>')
    if hooks:
        cards = []
        for h in hooks[:n_hooks]:
            proof = h.get("proof") or {}
            body = f'<b>{_e(h["title"])}</b><span>{_e(h["benefit"])}</span>'
            if level < 4 and proof.get("statement"):
                body += f'<small>{_e(t["proof"])}: {_e(proof["statement"])}</small>'
            if h.get("pending"):
                body += "".join(f'<em>{_e(p.get("title") if isinstance(p, dict) else p)}</em>' for p in h["pending"])
            cards.append(f'<div class="card">{body}</div>')
        parts.append(f'<section><h2>{_e(t["advantages"])}</h2><div class="cards">{"".join(cards)}</div></section>')
    story = pitch.get("story") or []
    if story and level < 5:
        segs = story if level < 2 else story[:2]
        parts.append(f'<section><h2>{_e(t["story"])}</h2><p>'
                     + " ".join(_e(s["text"] if isinstance(s, dict) else s) for s in segs) + "</p></section>")

    def ul(items, fmt):
        return "<ul>" + "".join(f"<li>{fmt(x)}</li>" for x in items) + "</ul>" if items else ""
    cparts = []
    if cond.get("completed"):
        cparts.append(f'<div><h3>{_e(t["completed"])}</h3>' + ul(cond["completed"], lambda w: (
            f'{_e(w.get("description"))} · {_e(w.get("date"))}'
            + (f' · {_e(t["included"])}' if w.get("included_in_quote") else ""))) + "</div>")
    if cond.get("before_delivery"):
        cparts.append(f'<div><h3>{_e(t["before_delivery"])}</h3>'
                      + ul(cond["before_delivery"], lambda d: _e(d["title"])) + "</div>")
    if cond.get("buyer_may_pay"):
        cparts.append(f'<div><h3>{_e(t["you_may_pay"])}</h3>' + ul(cond["buyer_may_pay"], lambda d: (
            _e(d["title"]) + (f' — {_e(d["detail"])}' if d.get("detail") else ""))) + "</div>")
    if cond.get("findings"):
        cparts.append(f'<div><h3>{_e(t["findings"])}</h3>'
                      + ul(cond["findings"], lambda d: _e(d["title"])) + "</div>")
    if cparts:
        parts.append(f'<section><h2>{_e(t["condition"])}</h2><div class="cond">{"".join(cparts)}</div></section>')
    if level < 1 and price.get("exclusions"):
        parts.append(f'<p class="small">{_e(t["excluded"])}: {_e("; ".join(price["exclusions"]))}</p>')
    nxt = t["next_actions"].get(snap.get("next_action") or "", "")
    dealer = snap.get("dealer") or {}
    ver = snap.get("versions") or {}
    parts.append(f'<footer><div><b>{_e(t["next"])}:</b> {_e(nxt)}</div><div class="small">{_e(dealer.get("name"))}'
                 f' · {_e(t["ref"])} {_e(dealer.get("reference"))} · {_e(t["revision"])} '
                 f'v{_e(ver.get("vehicle_revision"))}/p{_e(ver.get("pitch_revision"))} · {_e(t["issued"])} '
                 f'{_e((snap.get("issued_at") or "")[:10])}</div></footer>')
    return f"""<!DOCTYPE html><html lang="{'hi' if loc.startswith('hi') else 'en'}"><head><meta charset="utf-8">
<style>{_font_css()}
@page {{ size: A4; margin: 11mm; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{ font-family: 'PdfLatin', 'PdfLatinExt', 'PdfDeva', sans-serif; color: #1f2933; font-size: 10.5pt;
       line-height: 1.38; }}
.sheet {{ width: {PRINT_W_PX}px; }}
.demo {{ font-size: 8pt; color: #6b7785; letter-spacing: .02em; border-bottom: 1px solid #d5dbe1; padding-bottom: 3px; }}
.invalid {{ margin-top: 6px; padding: 6px 8px; background: #fbe9e7; color: #8a2a1d; font-weight: 700; }}
header {{ display: flex; justify-content: space-between; gap: 16px; margin-top: 8px; }}
h1 {{ font-size: 17pt; margin: 0; font-weight: 700; }}
.sub {{ margin: 2px 0 0; color: #4b5866; }}
.price {{ text-align: right; }} .amt {{ font-size: 20pt; font-weight: 700; }} .basis {{ color: #4b5866; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 6px; }} td {{ padding: 2px 0;
  border-bottom: 1px solid #eef1f4; }} .r {{ text-align: right; }}
h2 {{ font-size: 11.5pt; margin: 10px 0 4px; font-weight: 700; color: #1d4b91; }}
h3 {{ font-size: 10pt; margin: 0 0 2px; font-weight: 600; }}
ul {{ margin: 0; padding-left: 16px; }}
.notice {{ background: #fff6e0; border-left: 4px solid #c98a00; padding: 4px 10px 6px; margin-top: 8px; }}
.notice h2 {{ color: #7a5300; margin-top: 2px; }} li.material b {{ color: #7a3b00; }}
.cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
.card {{ border: 1px solid #d5dbe1; border-radius: 6px; padding: 6px 8px; display: flex; flex-direction: column;
  gap: 2px; }}
.card small {{ color: #4b5866; font-size: 8.5pt; }} .card em {{ color: #7a5300; font-size: 8.5pt; font-style: normal; }}
.cond {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px 14px; }}
.small {{ font-size: 8.5pt; color: #4b5866; margin: 4px 0 0; }}
footer {{ margin-top: 10px; border-top: 1px solid #d5dbe1; padding-top: 6px; }}
</style></head><body><div class="sheet">{''.join(parts)}</div></body></html>"""


async def _render_async(snapshot: dict, validity: dict) -> bytes:
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            page = await browser.new_page(viewport={"width": PRINT_W_PX + 40, "height": PRINT_H_PX})
            await page.emulate_media(media="print")
            for level in range(6):
                await page.set_content(build_html(snapshot, validity, level), wait_until="load")
                await page.evaluate("document.fonts.ready")
                height = await page.evaluate("document.querySelector('.sheet').getBoundingClientRect().height")
                if height > PRINT_H_PX:
                    continue
                pdf = await page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
                if len(PdfReader(io.BytesIO(pdf)).pages) == 1:
                    return pdf
            raise PdfBlocked("The mandatory notices and costs do not fit on one A4 page. Ask a reviewer to shorten "
                             "long finding or notice text, then export again.")
        finally:
            await browser.close()


def _render_in_thread(snapshot: dict, validity: dict) -> bytes:
    # Windows: the app runs a selector loop (psycopg), which cannot spawn Chromium; use a private Proactor loop.
    loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_render_async(snapshot, validity))
    finally:
        loop.close()


async def render_proposal_pdf(snapshot: dict, validity: dict) -> bytes:
    if not snapshot.get("pitch"):
        raise PdfBlocked("A validated presentation revision is required before exporting.")
    return await asyncio.to_thread(_render_in_thread, snapshot, validity)
