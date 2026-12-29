"""Mandatory disclosures. Built before ranking, on a separate path: nothing here can be ranked away."""

from __future__ import annotations

from app.modules.research.rules.base import Ctx
from app.modules.research.types import Disclosure, Slot
from app.modules.research.vocab import component

DOC_TEXT = {
    "cng_cylinder_test": ("CNG cylinder test record", "सीएनजी सिलेंडर टेस्ट रिकॉर्ड"),
    "cng_rc_endorsement": ("CNG entry on the RC", "आरसी पर सीएनजी की एंट्री"),
    "cng_retrofit_certificate": ("CNG retrofit certificate", "सीएनजी रेट्रोफ़िट सर्टिफ़िकेट"),
    "insurance": ("Insurance verification", "बीमा सत्यापन"),
    "rc": ("Registration certificate (RC)", "रजिस्ट्रेशन सर्टिफ़िकेट (आरसी)"),
    "hypothecation": ("Loan / hypothecation status", "लोन / हाइपोथिकेशन स्थिति"),
    "challan": ("Traffic challan check", "ट्रैफ़िक चालान जाँच"),
    "puc": ("PUC certificate", "पीयूसी सर्टिफ़िकेट"),
    "service_book": ("Service book", "सर्विस बुक"),
}
MATERIAL_DOCS = {"cng_cylinder_test", "cng_rc_endorsement", "cng_retrofit_certificate", "rc", "hypothecation"}


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def build_disclosures(ctx: Ctx) -> None:
    b, v = ctx.b, ctx.v

    # Sale and drive restrictions are dealer statuses, kept distinct.
    if v.availability in ("sold", "withdrawn"):
        ctx.add_disclosure(Disclosure(
            key="D-AVAILABILITY", kind="restriction", severity="material", blocks="sale",
            title_en="This car is no longer available", title_hi="यह कार अब उपलब्ध नहीं है"))
    if v.sales_status != "eligible":
        ctx.add_disclosure(Disclosure(
            key="D-SALE", kind="restriction", severity="material", blocks="sale",
            title_en="Sale on hold until the dealer clears it", title_hi="डीलर की मंज़ूरी तक बिक्री रुकी है",
            detail_en=v.sales_block_reason, detail_hi=v.sales_block_reason_hi))
    if v.drive_clearance != "cleared":
        blocked = v.drive_clearance == "blocked"
        ctx.add_disclosure(Disclosure(
            key="D-DRIVE", kind="restriction", severity="material" if blocked else "standard", blocks="drive",
            title_en="Test drive blocked until cleared" if blocked else "Test drive: clearance pending",
            title_hi="मंज़ूरी तक टेस्ट ड्राइव नहीं" if blocked else "टेस्ट ड्राइव: मंज़ूरी बाकी",
            # Same meaning in both languages: the dealer's note (if any) plus what a preference means.
            detail_en=" ".join(x for x in (v.drive_clearance_note,
                                           "A preference can be recorded; no drive is promised.") if x),
            detail_hi=" ".join(x for x in (v.drive_clearance_note_hi,
                                           "पसंद दर्ज की जा सकती है, ड्राइव का वादा नहीं।") if x)))

    # Documents
    for d in b.documents:
        if d.status in ("clear", "not_applicable"):
            continue
        en, hi = DOC_TEXT.get(d.kind, (d.kind, d.kind))
        if d.status == "pending":
            t_en, t_hi, kind = f"{en}: confirmation pending", f"{hi}: पुष्टि बाकी", "pending_check"
        elif d.status == "unavailable":
            t_en, t_hi, kind = f"{en}: not available", f"{hi}: उपलब्ध नहीं", "unknown"
        else:
            t_en, t_hi, kind = f"{en}: issue recorded", f"{hi}: समस्या दर्ज", "restriction"
        ctx.add_disclosure(Disclosure(
            key=f"D-DOC-{d.kind.upper()}", kind=kind, severity="material" if (d.kind in MATERIAL_DOCS or
                                                                           d.status == "issue") else "standard",
            title_en=t_en, title_hi=t_hi, detail_en=d.note_en, detail_hi=d.note_hi, component=d.kind,
            blocks="sale" if d.status == "issue" and d.kind in ("rc", "hypothecation") else None))

    # Accident history: unknown stays unknown, never "accident-free".
    ah = v.accident_history
    if ah.status == "unavailable":
        ctx.add_disclosure(Disclosure(
            key="D-ACCIDENT", item_id="R05", kind="unknown", title_en="Accident history: not available",
            title_hi="दुर्घटना का इतिहास: उपलब्ध नहीं"))
    elif ah.status in ("minor_recorded", "major_recorded"):
        areas_en = ", ".join(component(a)[0] for a in ah.affected_areas) or "areas not recorded"
        areas_hi = ", ".join(component(a)[1] for a in ah.affected_areas) or "हिस्से दर्ज नहीं"
        rep = {"repaired": ("repaired", "मरम्मत हो चुकी"), "pending": ("repair pending", "मरम्मत बाकी"),
               "not_repaired": ("not repaired", "मरम्मत नहीं हुई"), "unknown": ("repair status unknown",
                                                                         "मरम्मत की स्थिति अज्ञात")}
        r_en, r_hi = rep[ah.repair_status or "unknown"]
        major = ah.status == "major_recorded"
        ctx.add_disclosure(Disclosure(
            key="D-ACCIDENT", item_id="R05", kind="limitation", severity="material",
            title_en=("Major" if major else "Minor") + f" accident recorded ({areas_en}); {r_en}",
            title_hi=("बड़ी" if major else "मामूली") + f" दुर्घटना दर्ज ({areas_hi}); {r_hi}",
            evidence_ids=[x for x in [ah.classification_doc_ref] if x]))

    # Pending quote amounts (e.g. insurance)
    for line in b.quote.lines:
        if line.status == "pending":
            ctx.add_disclosure(Disclosure(
                key=f"D-QUOTE-{line.kind.upper()}", kind="pending_check",
                title_en=f"{line.label_en} quote pending", title_hi=f"{line.label_hi or line.label_en} का कोटेशन बाकी"))

    # Certification pending
    if b.certification.status == "pending":
        ctx.add_disclosure(Disclosure(
            key="D-CERT", item_id="R32", kind="pending_check", title_en="Final certification pending",
            title_hi="फ़ाइनल सर्टिफ़िकेशन बाकी"))
    for ins in b.inspections:
        if ins.result == "pending":
            ctx.add_disclosure(Disclosure(
                key=f"D-INSP-{ins.id}", item_id="R33", kind="pending_check",
                title_en="Official inspection result pending", title_hi="आधिकारिक जाँच का नतीजा बाकी"))

    # Documented previous usage
    if v.previous_usage in ("demo", "commercial", "fleet") and v.previous_usage_doc_ref:
        en = {"demo": "former demonstration car", "commercial": "previous commercial use",
              "fleet": "previous fleet use"}[v.previous_usage]
        hi = {"demo": "पहले डेमो कार के रूप में इस्तेमाल", "commercial": "पहले व्यावसायिक उपयोग",
              "fleet": "पहले फ़्लीट उपयोग"}[v.previous_usage]
        ctx.add_disclosure(Disclosure(
            key="D-USAGE", item_id="S05", kind="limitation", title_en=f"Documented history: {en}",
            title_hi=f"दर्ज इतिहास: {hi}", evidence_ids=[v.previous_usage_doc_ref], section="notice"))

    # Findings: every customer-visible defect stays visible regardless of ranking.
    work_by_finding = {}
    for w in b.work_items:
        if w.finding_id:
            work_by_finding.setdefault(w.finding_id, []).append(w)
    for f in b.findings:
        if f.result not in ("defect", "limitation") or not f.customer_visible:
            continue
        works = work_by_finding.get(f.id, [])
        comp_en, comp_hi = component(f.component)
        open_work = [w for w in works if w.status in ("planned", "approved")]
        done_work = [w for w in works if w.status in ("completed", "rechecked")]
        optional = [w for w in works if w.optional_for_buyer]
        base = {"item_id": None, "evidence_ids": [f.id] + [w.id for w in works], "photo_ids": f.photo_ids,
                    "component": f.component, "section": "notice" if f.material else "condition",
                    "severity": "material" if f.material else "standard"}
        if f.disposition == "sold_as_seen":
            slots = {}
            t_en = f"{_cap(comp_en)}: {f.description_en} — sold as seen"
            t_hi = f"{comp_hi}: {f.description_hi or f.description_en} — जैसी है वैसी बिक्री"
            d_en = d_hi = None
            payer = None
            if optional and optional[0].public_amount_inr is not None:
                slots["amount"] = Slot(kind="inr", value=optional[0].public_amount_inr)
                d_en = "Optional repair at the buyer's choice and cost; estimate {amount}. Not part of the quote."
                d_hi = "मरम्मत ग्राहक की मर्ज़ी और ख़र्च पर; अनुमान {amount}। कोटेशन में शामिल नहीं।"
                payer = "buyer"
            ctx.add_disclosure(Disclosure(key=f"D-{f.id}", kind="buyer_cost" if payer else "limitation",
                                          title_en=t_en, title_hi=t_hi, detail_en=d_en, detail_hi=d_hi,
                                          slots=slots, payer=payer, **base))
        elif open_work:
            w = open_work[0]
            charge_en = "at no extra charge" if w.payer == "dealer" else f"payer: {w.payer}"
            charge_hi = "बिना अतिरिक्त शुल्क" if w.payer == "dealer" else f"भुगतान: {w.payer}"
            ctx.add_disclosure(Disclosure(
                key=f"D-{f.id}", kind="commitment", title_en=f"{_cap(comp_en)}: {w.description_en} — approved "
                f"before delivery, {charge_en}", title_hi=f"{comp_hi}: {w.description_hi or w.description_en} — "
                f"डिलीवरी से पहले मंज़ूर, {charge_hi}", payer=w.payer, work_status=w.status, **base))
        elif done_work:
            w = done_work[0]
            slots = {"date": Slot(kind="date", value=w.date.isoformat())} if w.date else {}
            ctx.add_disclosure(Disclosure(
                key=f"D-{f.id}", kind="limitation", title_en=f"{_cap(comp_en)}: {f.description_en} — "
                "work completed {date}" if w.date else f"{_cap(comp_en)}: {f.description_en} — work completed",
                title_hi=f"{comp_hi}: {f.description_hi or f.description_en} — काम पूरा {{date}}" if w.date else
                f"{comp_hi}: {f.description_hi or f.description_en} — काम पूरा", slots=slots,
                work_status=w.status, payer=w.payer, **base))
        else:
            ctx.add_disclosure(Disclosure(
                key=f"D-{f.id}", kind="limitation",
                title_en=f"{_cap(comp_en)}: {f.description_en}",
                title_hi=f"{comp_hi}: {f.description_hi or f.description_en}", **base))

    # Commitments not linked to a finding (approved/planned work)
    for w in b.work_items:
        if w.finding_id or w.status not in ("planned", "approved") or not w.customer_visible:
            continue
        comp_en, comp_hi = component(w.component)
        ctx.add_disclosure(Disclosure(
            key=f"D-{w.id}", kind="commitment", section="condition", component=w.component,
            title_en=f"{_cap(comp_en)}: {w.description_en} — {w.status}, before delivery",
            title_hi=f"{comp_hi}: {w.description_hi or w.description_en} — डिलीवरी से पहले",
            payer=w.payer, work_status=w.status, evidence_ids=[w.id]))
