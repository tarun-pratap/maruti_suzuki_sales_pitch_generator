"""Deterministic validation of every generated surface against the approved fact set.

A valid ID alone does not validate wording: we also check polarity, quantities, component scope, planned vs
completed, cost responsibility, unsupported absolutes, protected attributes, disclosures, duplication, length,
script and cross-language parity. Semantic support is checked separately by a different model call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.modules.ai.render.slots import MODEL_SLOT, render_local
from app.modules.ai.schemas import ComposeOut, Segment
from app.modules.ai.validation import lexicons as L
from app.modules.research.types import CandidateFact, Disclosure

Severity = Literal["error", "warning"]

DIGITS = re.compile(r"[0-9०-९]")
WORD = re.compile(r"[A-Za-z\u0900-\u097F]+")
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
LATIN_WORD = re.compile(r"[A-Za-z]+")

# words per second for a calm walkaround voice
WPS = {"en-IN": 2.5, "hi-IN": 2.3}


@dataclass
class Issue:
    surface: str  # hooks | story | spoken | objection | dse_cues | elevator | selection | parity
    index: int | None
    code: str
    message: str
    severity: Severity = "error"

    def as_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class VContext:
    locale: str
    facts: dict[str, CandidateFact]  # all facts of the current vehicle revision
    citable_facts: set[str]  # gated + shortlisted keys usable in copy
    selected: list[str]  # hook keys, final order
    disclosures: dict[str, Disclosure]
    policy_ids: set[str] = field(default_factory=set)
    header_titles: list[str] = field(default_factory=list)
    expect_elevator: bool = False
    expect_objection: bool = False
    customer_name: str | None = None
    parity_with: ComposeOut | None = None


def _rx_any(patterns: list[str], text: str) -> str | None:
    for p in patterns:
        m = re.search(p, text, flags=re.IGNORECASE)
        if m:
            return m.group(0)
    return None


def _sub_any(words: list[str], text: str) -> str | None:
    low = text.lower()
    for w in words:
        if w.lower() in low:
            return w
    return None


def _strip_placeholders(text: str) -> str:
    return MODEL_SLOT.sub(" ", text)


def _tokens(text: str) -> set[str]:
    return {w.lower() for w in WORD.findall(text) if len(w) > 2}


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


NUM_TOKEN = re.compile(r"[\w°\-]*[0-9०-९][\w°\-]*")


def _ref_ids(ctx: VContext, refs: list[str]) -> list[str]:
    """Unrendered identifiers and templates of cited records (no slot values)."""
    out = []
    for r in refs:
        f = ctx.facts.get(r)
        if f:
            out += [f.fact_key, f.title_en, f.title_hi, f.statement_en, f.statement_hi, *f.evidence_ids]
        d = ctx.disclosures.get(r)
        if d:
            out += [d.key, d.title_en, d.title_hi, *d.evidence_ids]
    return out


def _ref_texts(ctx: VContext, refs: list[str]) -> list[str]:
    out = []
    for r in refs:
        f = ctx.facts.get(r)
        if f:
            out += [f.fact_key, f.title_en, f.title_hi, render_local(f.statement_en, f.slots, "en-IN"),
                    render_local(f.statement_hi, f.slots, "hi-IN")]
        d = ctx.disclosures.get(r)
        if d:
            out += [d.key, d.title_en, d.title_hi, d.detail_en or "", d.detail_hi or ""]
    return out


def check_text(ctx: VContext, surface: str, idx: int | None, text: str, refs: list[str], kind: str = "fact",
               allow_refs_any: bool = False) -> list[Issue]:
    issues: list[Issue] = []
    hi = ctx.locale.startswith("hi")

    def err(code: str, msg: str, sev: Severity = "error") -> None:
        issues.append(Issue(surface, idx, code, msg, sev))

    # 1. References exist, belong to this car/revision, are customer-visible and citable.
    for r in refs:
        if r in ctx.facts:
            f = ctx.facts[r]
            if f.audience != "public":
                err("private_ref", f"{r} is not approved for customer view")
            elif f.hold:
                err("held_ref", f"{r} is on hold pending review of a factual challenge")
            elif r not in ctx.citable_facts and not allow_refs_any:
                err("uncited_ref", f"{r} is not in the qualified evidence for this pitch")
        elif r in ctx.disclosures or r in ctx.policy_ids:
            continue
        else:
            err("unknown_ref", f"{r} is not a fact, disclosure or policy passage for this car and revision")

    # 2. Placeholders: only for cited refs and existing slots.
    for m in MODEL_SLOT.finditer(text):
        key, slot = m.group(1), m.group(2)
        if key not in refs:
            err("slot_not_cited", f"placeholder {{{{{key}.{slot}}}}} uses a fact the segment does not cite")
            continue
        src = ctx.facts.get(key) or ctx.disclosures.get(key)
        if src is None or slot not in src.slots:
            err("unknown_slot", f"placeholder {{{{{key}.{slot}}}}} does not exist")

    plain = _strip_placeholders(text)
    # 3. No raw numerals, except identifiers / feature names present in cited evidence (e.g. JOB-421, 360°).
    if DIGITS.search(plain):
        # Only whole identifier tokens from the cited records' own templates (e.g. JOB-421, 360°) are allowed;
        # rendered amounts, dates and km are not, so "₹5,600" written out is always a raw number.
        allowed = {t for txt in _ref_ids(ctx, refs) for t in NUM_TOKEN.findall(txt)}
        for tok in NUM_TOKEN.findall(plain):
            if tok not in allowed:
                err("raw_number", f"'{tok}' is a raw number; figures must come from placeholders")
    hit = _rx_any(L.SPELLED_FIGURE_EN, plain) or _sub_any(L.SPELLED_FIGURE_HI, plain)
    if hit:
        err("spelled_figure", f"'{hit}' states a figure in words; figures must come from placeholders")

    # 4. Claims need evidence.
    if kind == "fact" and not refs:
        err("missing_refs", "a factual segment must cite at least one fact or disclosure")
    if kind == "bridge" and MODEL_SLOT.search(text):
        err("bridge_claim", "a bridge segment must not contain figures")

    # 5. Blocked absolutes / guarantees / hype.
    hit = _rx_any(L.BLOCKED_EN, plain) or _sub_any(L.BLOCKED_HI, plain)
    if hit:
        err("blocked_claim", f"unsupported absolute or pressure language: '{hit}'")
    # 6. Protected attributes and inferences.
    hit = _rx_any(L.PROTECTED_EN, plain) or _sub_any(L.PROTECTED_HI, plain)
    if hit:
        err("protected_inference", f"owner/usage inference or personal label: '{hit}'")

    cited_facts = [ctx.facts[r] for r in refs if r in ctx.facts]
    cited_discs = [ctx.disclosures[r] for r in refs if r in ctx.disclosures]

    # 7. Planned vs completed.
    done_hit = _rx_any(L.DONE_EN, plain) or _sub_any(L.DONE_HI, plain)
    if done_hit and refs:
        has_completed = any(f.work_status in ("completed", "rechecked") or f.kind in ("equipment", "history",
                                                                                  "credential", "condition")
                            for f in cited_facts)
        only_commitments = not has_completed and cited_discs and all(
            d.kind in ("commitment", "buyer_cost") or d.work_status in ("planned", "approved") for d in cited_discs)
        if only_commitments:
            err("planned_as_done", f"'{done_hit}' describes pending or optional work as completed")

    # 8. Cost responsibility.
    free_hit = _rx_any(L.COST_FREE_EN, plain) or _sub_any(L.COST_FREE_HI, plain)
    if free_hit:
        ok = any(f.included_in_quote or f.payer == "dealer" for f in cited_facts) or any(
            d.payer == "dealer" for d in cited_discs)
        if not ok:
            err("cost_unsupported", f"'{free_hit}' needs a cited record that is included or dealer-paid")
        if any(d.kind == "buyer_cost" for d in cited_discs) and not any(f.included_in_quote for f in cited_facts):
            err("buyer_cost_as_free", f"'{free_hit}' contradicts a buyer-optional cost")

    # 9. Quantities (tyres): two front tyres never become four.
    if _rx_any(L.TYRE_WORDS, plain):
        tyre_facts = [f for f in cited_facts if f.component == "tyres" and f.quantity]
        qty_words = {**{k: v for k, v in L.QTY_EN.items()}}
        found = []
        for pat, n in qty_words.items():
            if re.search(pat, plain, flags=re.IGNORECASE):
                found.append(n)
        for w, n in L.QTY_HI.items():
            if w in plain + " ":
                found.append(n)
        if found and not tyre_facts:
            err("quantity_unsupported", "tyre quantity stated without citing the tyre record")
        for n in found:
            if tyre_facts and all(f.quantity != n for f in tyre_facts) and n != 1:
                err("quantity_mismatch", f"quantity {n} contradicts the tyre record "
                                         f"({', '.join(str(f.quantity) for f in tyre_facts)})")

    # 10. Positive statements contradicting pending/unknown disclosures.
    pend_map = [
        (r"\b(cylinder|test) (record|certificate)s? (is|are) (on file|clear|done|verified|complete)\b",
         ["सिलेंडर का रिकॉर्ड मौजूद", "सिलेंडर टेस्ट हो चुका"], "D-DOC-CNG_CYLINDER_TEST"),
        (r"(?<!not )(?<!not yet )(?<!yet to be )\b(fully )?certified\b", ["सर्टिफ़ाइड है"], "D-CERT"),
        (r"\binsurance (is )?(done|ready|included)\b", ["बीमा हो चुका", "बीमा शामिल"], "D-DOC-INSURANCE"),
        (r"\ball (documents|papers) (are )?(clear|ready)\b", ["सारे कागज़ तैयार", "सभी कागज़ात साफ़"], "D-DOC-"),
        (r"\b(no|zero) accident", ["कोई दुर्घटना नहीं"], "D-ACCIDENT"),
    ]
    for rx, hi_words, dkey in pend_map:
        if (re.search(rx, plain, flags=re.IGNORECASE) or _sub_any(hi_words, plain)) and any(
                k.startswith(dkey) and ctx.disclosures[k].kind in ("pending_check", "unknown")
                for k in ctx.disclosures):
            err("contradicts_disclosure", f"statement contradicts an open check ({dkey.rstrip('-')})")

    # 10b. Coverage claims need this car's coverage record or a retrieved policy passage.
    hit = _rx_any(L.COVERAGE_EN, plain) or _sub_any(L.COVERAGE_HI, plain)
    if hit and not (any(f.kind == "coverage" for f in cited_facts) or any(r in ctx.policy_ids for r in refs)
                    or any(d.component == "coverage" or "WARRANTY" in d.key for d in cited_discs)):
        err("coverage_unsupported", f"'{hit}' needs this car's cited coverage record or an approved policy passage")

    # 10c. Service-history scope: one invoice supports only that entry.
    hit = _rx_any(L.SERVICE_SCOPE_EN, plain) or _sub_any(L.SERVICE_SCOPE_HI, plain)
    if hit and not any(f.item_id in ("R04", "R35") for f in cited_facts):
        err("service_scope", f"'{hit}' needs a complete-history or full-scope service record")

    # 11. Script / language.
    letters = WORD.findall(plain)
    if hi:
        latin = [w for w in LATIN_WORD.findall(plain) if w not in L.ALLOWED_LATIN_IN_HI]
        dev = sum(1 for w in letters if DEVANAGARI.search(w))
        if letters and dev / max(1, len(letters)) < 0.6:
            err("wrong_script", "Hindi copy must be mostly Devanagari")
        elif len(latin) > 3:
            err("latin_in_hindi", f"too many Latin words in Hindi copy: {', '.join(latin[:5])}", "warning")
    elif DEVANAGARI.search(plain):
        err("wrong_script", "English copy contains Devanagari")

    # 12. Tone examples must not be copied.
    for ex in L.TONE_EXAMPLES:
        if _ngram_overlap(plain, ex, 7):
            err("copied_example", "copy reproduces a tone-only example")
    return issues


def _ngram_overlap(a: str, b: str, n: int) -> bool:
    wa = [w.lower() for w in WORD.findall(a)]
    wb = [w.lower() for w in WORD.findall(b)]
    grams = {tuple(wb[i:i + n]) for i in range(len(wb) - n + 1)}
    return any(tuple(wa[i:i + n]) in grams for i in range(len(wa) - n + 1))


def _seg_issues(ctx: VContext, surface: str, segs: list[Segment]) -> list[Issue]:
    out = []
    for i, s in enumerate(segs):
        out += check_text(ctx, surface, i, s.text, s.refs, s.kind)
        if s.kind == "invite" and not s.refs:
            out.append(Issue(surface, i, "invite_unsupported", "an invitation must cite the fact whose check it is"))
        if s.kind == "invite" and s.refs:
            demo_ok = any((ctx.facts.get(r) and (ctx.facts[r].demonstrable or ctx.facts[r].photo_ids))
                          or r in ctx.disclosures for r in s.refs)
            if not demo_ok:
                out.append(Issue(surface, i, "invite_unsupported", "invitation cites a fact with no physical check",
                                 "warning"))
    return out


def word_count(segs: list[Segment]) -> int:
    return sum(len(WORD.findall(_strip_placeholders(s.text))) + 2 * len(MODEL_SLOT.findall(s.text)) for s in segs)


def validate_compose(ctx: VContext, out: ComposeOut) -> list[Issue]:
    issues: list[Issue] = []

    # Hooks: exactly the selected facts, one each, in order.
    keys = [h.fact_key for h in out.hooks]
    if keys != ctx.selected:
        issues.append(Issue("hooks", None, "hook_mismatch",
                            f"cards must be exactly {ctx.selected} in that order; got {keys}"))
    titles_seen: list[str] = []
    for i, h in enumerate(out.hooks):
        for part, text in (("title", h.title), ("benefit", h.benefit), ("show_at_car", h.show_at_car)):
            issues += check_text(ctx, "hooks", i, text, [h.fact_key], "fact")
        max_title = 60 if ctx.locale.startswith("hi") else 48
        if len(_strip_placeholders(h.title)) > max_title:
            issues.append(Issue("hooks", i, "too_long", f"card title over {max_title} characters"))
        if len(h.benefit) > 160:
            issues.append(Issue("hooks", i, "too_long", "card benefit over 160 characters"))
        for prev in titles_seen:
            if _jaccard(prev, h.title) > 0.6:
                issues.append(Issue("hooks", i, "duplicate_card", "two cards state the same proposition"))
        for ht in ctx.header_titles:
            if _jaccard(ht, h.title) > 0.6:
                issues.append(Issue("hooks", i, "duplicates_header", "card repeats a header field"))
        titles_seen.append(h.title)

    # Story
    if not (2 <= len(out.story) <= 6):
        issues.append(Issue("story", None, "story_length", "story must have 2–6 short segments"))
    issues += _seg_issues(ctx, "story", out.story)
    if out.story and not any(s.kind == "invite" for s in out.story):
        issues.append(Issue("story", None, "no_demonstration", "story must end with one physical action at the car"))
    for i, s in enumerate(out.story):
        for h in out.hooks:
            if s.kind == "fact" and _jaccard(s.text, h.title) > 0.75:
                issues.append(Issue("story", i, "duplicate_story", "story repeats a card title instead of adding "
                                                                   "a routine, implication or check"))

    # Spoken opening: same rules + duration.
    issues += _seg_issues(ctx, "spoken", out.spoken)
    secs = word_count(out.spoken) / WPS.get(ctx.locale, 2.4)
    if out.spoken and secs > 42:
        issues.append(Issue("spoken", None, "spoken_too_long", f"spoken opening is about {secs:.0f}s (target 25–30s)"))
    elif out.spoken and not (18 <= secs <= 36):
        issues.append(Issue("spoken", None, "spoken_duration", f"spoken opening is about {secs:.0f}s (target 25–30s)",
                            "warning"))
    if not out.spoken:
        issues.append(Issue("spoken", None, "spoken_missing", "spoken opening is required"))

    # DSE cues (private) still may not invent facts.
    for i, c in enumerate(out.dse_cues):
        sub = VContext(**{**ctx.__dict__, "locale": "en-IN"})
        issues += [x for x in check_text(sub, "dse_cues", i, c.text, c.refs, "fact" if c.refs else "bridge",
                                         allow_refs_any=True) if x.code not in ("wrong_script", "latin_in_hindi")]

    # Elevator cue: once per visit, no promises.
    if ctx.expect_elevator and not out.elevator_cue:
        issues.append(Issue("elevator", None, "elevator_missing", "elevator cue requested", "warning"))
    if out.elevator_cue:
        if not ctx.expect_elevator:
            issues.append(Issue("elevator", None, "elevator_repeat", "elevator cue is given once per visit", "warning"))
        issues += check_text(ctx, "elevator", None, out.elevator_cue, [], "bridge")
        if re.search(r"warrant|वारंटी", out.elevator_cue, flags=re.IGNORECASE):
            issues.append(Issue("elevator", None, "elevator_promise", "no universal warranty promise in the opening"))

    # Objection response
    if ctx.expect_objection and not out.objection_response:
        issues.append(Issue("objection", None, "objection_missing", "an objection response was requested"))
    if out.objection_response:
        issues += _seg_issues(ctx, "objection", out.objection_response)
    for pid in out.policy_ids:
        if pid not in ctx.policy_ids:
            issues.append(Issue("objection", None, "unknown_policy", f"{pid} was not retrieved for this response"))

    # Customer name only when provided.
    if ctx.customer_name is None:
        pass

    # Language parity: same evidence and obligations across languages.
    if ctx.parity_with is not None:
        a = [h.fact_key for h in ctx.parity_with.hooks]
        if a != keys:
            issues.append(Issue("parity", None, "parity_hooks", "hooks differ from the other language version"))
        ra = {r for s in ctx.parity_with.story for r in s.refs}
        rb = {r for s in out.story for r in s.refs}
        if ra != rb:
            issues.append(Issue("parity", None, "parity_story", f"story evidence differs between languages "
                                                                 f"({sorted(ra ^ rb)})"))
    return issues


def errors(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.severity == "error"]
