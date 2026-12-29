"""Secondary, constrained semantic support check by a separate model call (never self-grading)."""

from __future__ import annotations

import json

from app.modules.ai.llm import StructuredLLM, Usage
from app.modules.ai.render.slots import render_local, render_model_text
from app.modules.ai.schemas import ComposeOut, SemanticCheckOut
from app.modules.ai.validation.deterministic import Issue, VContext


def _evidence(ctx: VContext, refs: list[str], policy_text: dict[str, str]) -> list[str]:
    out = []
    for r in refs:
        f = ctx.facts.get(r)
        if f:
            out.append(f"[{r}] {render_local(f.statement_en, f.slots, 'en-IN')}")
            continue
        d = ctx.disclosures.get(r)
        if d:
            detail = render_local(d.detail_en, d.slots, "en-IN") if d.detail_en else ""
            out.append(f"[{r}] {render_local(d.title_en, d.slots, 'en-IN')}. {detail}".strip())
            continue
        if r in policy_text:
            out.append(f"[{r}] (policy passage; general terms, not an individual entitlement) {policy_text[r]}")
    return out


def build_items(ctx: VContext, out: ComposeOut, policy_text: dict[str, str]) -> list[dict]:
    slots = {k: f.slots for k, f in ctx.facts.items()} | {k: d.slots for k, d in ctx.disclosures.items()}
    items: list[dict] = []
    for i, h in enumerate(out.hooks):
        text = f"{h.title}. {h.benefit} {h.show_at_car}"
        items.append({"segment_id": f"hooks:{i}", "text": render_model_text(text, slots, ctx.locale),
                      "evidence": _evidence(ctx, [h.fact_key], policy_text)})
    for surface, segs in (("story", out.story), ("spoken", out.spoken), ("objection", out.objection_response or [])):
        for i, s in enumerate(segs):
            if s.kind == "bridge" and not s.refs:
                continue
            items.append({"segment_id": f"{surface}:{i}", "text": render_model_text(s.text, slots, ctx.locale),
                          "evidence": _evidence(ctx, s.refs, policy_text)})
    return items


async def semantic_check(llm: StructuredLLM, system: str, ctx: VContext, out: ComposeOut,
                         policy_text: dict[str, str], usage: Usage) -> list[Issue]:
    items = build_items(ctx, out, policy_text)
    if not items:
        return []
    user = ("Language of segments: " + ctx.locale + "\n" +
            "Check each segment strictly against ONLY its listed evidence.\n" +
            json.dumps(items, ensure_ascii=False, indent=1))
    res = await llm.invoke(SemanticCheckOut, system=system, user=user, tier="fast", name="semantic_check",
                           usage=usage)
    expected = {it["segment_id"] for it in items}
    seen = set()
    issues: list[Issue] = []
    for v in res.verdicts:
        if v.segment_id not in expected:
            continue
        seen.add(v.segment_id)
        if v.verdict != "supported":
            surface, idx = v.segment_id.split(":")
            issues.append(Issue(surface, int(idx), f"semantic_{v.verdict}",
                                f"not supported by cited evidence: {v.problem or 'unspecified'}"))
    for missing in sorted(expected - seen):
        surface, idx = missing.split(":")
        issues.append(Issue(surface, int(idx), "semantic_unchecked", "segment was not confirmed by the checker"))
    return issues
