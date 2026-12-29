"""LangGraph workflow: explicit nodes and bounded branches. No autonomous agent loop.

load_context → route_intent → (interpret | classify_objection | check_eligibility | compose)
check_eligibility → factual_view | prepare_evidence → select_hooks → check_selection → compose → validate
validate → save | repair (once) → compose | suppress_or_fail
Model calls happen only in interpret_needs, classify_objection, select_hooks, compose and validate(semantic).
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.ai import context as ctxmod
from app.modules.ai.llm import AIInvalidOutput, AIUnavailable, StructuredLLM, Usage
from app.modules.ai.prompts import load_prompts
from app.modules.ai.render.slots import render_local
from app.modules.ai.retrieval import OBJECTION_TOPICS, detect_topics, retrieve
from app.modules.ai.schemas import (
    ClassifyObjectionOut,
    ComposeOut,
    InterpretNeedsOut,
    SelectHooksOut,
)
from app.modules.ai.validation.deterministic import WPS, Issue, VContext, errors, validate_compose, word_count
from app.modules.ai.validation.semantic import semantic_check
from app.modules.research.ranking import Ranked, RankingConfig, lead_guard, shortlist
from app.modules.research.types import CandidateFact, Disclosure
from app.modules.visits.needs import Needs

Emit = Callable[[str, str, dict | None], Awaitable[None]]

CHIP_OBJECTIONS = {
    "cost_after_purchase": "cost_after_purchase", "price_comparison": "price_comparison",
    "seller_reason": "seller_reason", "inspect_underbody": "inspect_request",
}
OBJECTION_CONCERN = {"cost_after_purchase": "upfront_expense", "price_comparison": "price_comparison"}


class PitchState(TypedDict, total=False):
    # inputs
    intent: str  # generate | interpret | objection | edit | language | fact_challenge
    visit_id: int
    vehicle_id: int
    locale: str
    dse_locale: str
    text: str | None
    chip: str | None
    fact_key: str | None
    instruction: str | None
    acknowledge_unconfirmed: bool
    # loaded context (see ai.context.load)
    ctx: dict
    # working
    objection: dict | None
    interpretation: dict | None
    ranked: list[dict]
    shortlist: list[str]
    gated_out: list
    duplicates: list
    passages: list[dict]
    selection: dict | None
    final_selected: list[str]
    draft: dict | None
    issues: list[dict]
    repair_count: int
    suppressed: list[dict]
    trace: list[dict]
    # outcome
    outcome: str
    outcome_detail: dict


@dataclass
class Deps:
    sessions: async_sessionmaker[AsyncSession]
    llm_factory: Callable[[], StructuredLLM]
    emit: Emit
    today: date
    usage: Usage
    ranking: RankingConfig
    persist_hold: Callable[[int, int, str, str], Awaitable[None]] | None = None
    persist_concern: Callable[[int, str], Awaitable[int]] | None = None
    flag_inspection: Callable[[int, int, str], Awaitable[None]] | None = None
    save: Callable[[dict], Awaitable[dict]] | None = None


LOCALE_NAME = {"en-IN": "natural Indian English", "hi-IN": "conversational Hindi"}
SCRIPT_RULE = {
    "en-IN": "Use only Latin script.",
    "hi-IN": "Use Devanagari script. Latin is allowed only for CNG, RC, AC, ABS and brand or feature names.",
}
SPOKEN_WORDS = {"en-IN": "65–75", "hi-IN": "55–68"}


def _facts(state: PitchState) -> dict[str, CandidateFact]:
    return {k: CandidateFact.model_validate(v) for k, v in state["ctx"]["facts"].items()}


def _discs(state: PitchState) -> dict[str, Disclosure]:
    return {k: Disclosure.model_validate(v) for k, v in state["ctx"]["disclosures"].items()}


def _fact_brief(f: CandidateFact, locale: str) -> dict:
    return {"key": f.fact_key, "title": render_local(f.title_en, f.slots, "en-IN"),
            "statement": render_local(f.statement_en, f.slots, "en-IN"),
            "statement_in_customer_language": render_local(f.statement_hi if locale.startswith("hi") else f.statement_en,
                                                           f.slots, locale),
            "placeholders": [f"{{{{{f.fact_key}.{s}}}}}" for s in f.slots],
            "benefit_tags": f.benefit_tags, "physical_check": f.demo_hint_en,
            "work_status": f.work_status, "included_in_quote": f.included_in_quote, "payer": f.payer,
            "linked_open_checks": f.depends_on}


def _disc_brief(d: Disclosure) -> dict:
    return {"key": d.key, "kind": d.kind, "severity": d.severity,
            "text": render_local(d.title_en, d.slots, "en-IN") + (
                ". " + render_local(d.detail_en, d.slots, "en-IN") if d.detail_en else ""),
            "placeholders": [f"{{{{{d.key}.{s}}}}}" for s in d.slots], "payer": d.payer, "work_status": d.work_status}


def build_graph(deps: Deps):
    P = load_prompts()

    async def trace(state: PitchState, node: str, info: dict | None = None) -> list[dict]:
        await deps.emit(node, "done", info)
        return (state.get("trace") or []) + [{"node": node, **(info or {})}]

    def fail(state: PitchState, node: str, exc: Exception) -> dict:
        code = getattr(exc, "code", "invalid_output" if isinstance(exc, AIInvalidOutput) else "error")
        return {"outcome": "failed", "outcome_detail": {"code": code, "message": str(exc)[:300], "node": node},
                "trace": (state.get("trace") or []) + [{"node": node, "error": code}]}

    # ---------------- nodes ----------------

    async def load_context(state: PitchState) -> dict:
        await deps.emit("load_context", "start", None)
        async with deps.sessions() as db:
            ctx = await ctxmod.load(db, state["visit_id"], state["vehicle_id"])
        return {"ctx": ctx, "repair_count": 0, "issues": [], "suppressed": [],
                "trace": await trace(state, "load_context", {"versions": ctx["input_versions"]})}

    async def interpret_needs(state: PitchState) -> dict:
        await deps.emit("interpret_needs", "start", None)
        try:
            llm = deps.llm_factory()
            out = await llm.invoke(InterpretNeedsOut, system=P["interpret_system"],
                                   user=f"<customer_words>{state.get('text') or ''}</customer_words>",
                                   tier="fast", name="interpret_needs", usage=deps.usage)
        except (AIUnavailable, AIInvalidOutput) as exc:
            return fail(state, "interpret_needs", exc)
        return {"interpretation": out.model_dump(mode="json"), "outcome": "needs_confirmation",
                "outcome_detail": {"proposal": out.model_dump(mode="json")},
                "trace": await trace(state, "interpret_needs")}

    async def classify_objection(state: PitchState) -> dict:
        await deps.emit("classify_objection", "start", None)
        chip = state.get("chip")
        if chip and chip in CHIP_OBJECTIONS:
            kind = CHIP_OBJECTIONS[chip]
            obj = {"kind": kind, "component": "underbody" if chip == "inspect_underbody" else None,
                   "challenged_fact_key": None, "proposed_constraint": None, "language": None}
        else:
            facts = _facts(state)
            listing = [{"key": k, "title": render_local(f.title_en, f.slots, "en-IN")} for k, f in facts.items()]
            try:
                llm = deps.llm_factory()
                out = await llm.invoke(ClassifyObjectionOut, system=P["classify_system"],
                                       user=f"Facts: {json.dumps(listing, ensure_ascii=False)}\n"
                                            f"<customer_words>{state.get('text') or ''}</customer_words>",
                                       tier="fast", name="classify_objection", usage=deps.usage)
            except (AIUnavailable, AIInvalidOutput) as exc:
                return fail(state, "classify_objection", exc)
            obj = out.model_dump(mode="json")
            if obj.get("challenged_fact_key") not in facts:
                obj["challenged_fact_key"] = None
        return {"objection": obj, "trace": await trace(state, "classify_objection", {"kind": obj["kind"]})}

    async def route_objection_effects(state: PitchState) -> dict:
        """Deterministic side effects of an objection. Never rewrites vehicle truth from free text."""
        obj = state["objection"] or {}
        kind = obj.get("kind")
        if kind == "language":
            return {"outcome": "language", "outcome_detail": {"language": obj.get("language") or "hi-IN"}}
        if kind == "constraint_change":
            return {"outcome": "needs_confirmation",
                    "outcome_detail": {"proposed_constraint": obj.get("proposed_constraint"),
                                       "message": "Confirm the changed requirement before matching again."}}
        if kind == "fact_challenge":
            key = obj.get("challenged_fact_key")
            if not key:
                return {"outcome": "needs_review", "outcome_detail": {
                    "message": "Factual challenge recorded; choose the disputed item to pause it."}}
            if deps.persist_hold:
                await deps.persist_hold(state["visit_id"], state["vehicle_id"], key, state.get("text") or "")
            ctx = dict(state["ctx"])
            facts = dict(ctx["facts"])
            facts[key] = {**facts[key], "hold": True}
            ctx["facts"] = facts
            return {"ctx": ctx, "trace": await trace(state, "hold_fact", {"fact_key": key})}
        if kind == "inspect_request":
            comp = obj.get("component") or "underbody"
            has = bool(state["ctx"]["has_component_records"].get(comp))
            if not has and deps.flag_inspection:
                await deps.flag_inspection(state["visit_id"], state["vehicle_id"], comp)
            return {"outcome": "open_evidence", "outcome_detail": {"component": comp, "has_records": has}}
        concern = OBJECTION_CONCERN.get(kind or "")
        if concern and deps.persist_concern:
            needs = Needs.model_validate(state["ctx"]["needs"])
            if concern not in needs.concerns:
                new_rev = await deps.persist_concern(state["visit_id"], concern)
                ctx = dict(state["ctx"])
                ctx["needs"] = {**ctx["needs"], "concerns": [*needs.concerns, concern]}
                ctx["input_versions"] = {**ctx["input_versions"], "pref_revision": new_rev}
                return {"ctx": ctx, "trace": await trace(state, "apply_concern", {"concern": concern})}
        return {}

    async def check_eligibility(state: PitchState) -> dict:
        fit = state["ctx"]["fit"]
        status = fit["status"]
        if status in ("mismatch", "unavailable"):
            return {"outcome": "factual_view", "outcome_detail": {"fit": fit},
                    "trace": await trace(state, "check_eligibility", {"status": status})}
        if status == "needs_confirmation" and not state.get("acknowledge_unconfirmed"):
            return {"outcome": "factual_view", "outcome_detail": {"fit": fit, "needs_confirmation": True},
                    "trace": await trace(state, "check_eligibility", {"status": status})}
        return {"trace": await trace(state, "check_eligibility", {"status": status})}

    async def prepare_evidence(state: PitchState) -> dict:
        facts = list(_facts(state).values())
        needs = Needs.model_validate(state["ctx"]["needs"])
        cohort = [set(c) for c in state["ctx"]["cohort"]]
        sl = shortlist(facts, needs, state["ctx"]["vehicle_fuel"], deps.today, cohort, deps.ranking)
        topics: list[str] = []
        obj = state.get("objection")
        if obj:
            topics += OBJECTION_TOPICS.get(obj.get("kind") or "", [])
        passages: list[dict] = []
        async with deps.sessions() as db:
            if state.get("text"):
                topics += [t for t in await detect_topics(db, state["text"] or "") if t not in topics]
            if topics:
                found = await retrieve(db, dealer_id=state["ctx"]["dealer_id"], topics=topics,
                                       query=state.get("text") or " ".join(topics), lang=state["locale"],
                                       today=deps.today, vehicle=state["ctx"]["vehicle_ctx"])
                passages = [p.__dict__ for p in found]
        return {"ranked": [r.model_dump() for r in sl["shortlist"]], "shortlist": [r.fact_key for r in sl["shortlist"]],
                "gated_out": sl["gated_out"], "duplicates": sl["duplicates"], "passages": passages,
                "trace": await trace(state, "prepare_evidence", {"shortlist": [r.fact_key for r in sl["shortlist"]],
                                                                 "topics": topics,
                                                                 "passages": [p["id"] for p in passages]})}

    async def select_hooks(state: PitchState) -> dict:
        await deps.emit("select_hooks", "start", None)
        facts = _facts(state)
        if not state["shortlist"]:
            return {"selection": {"hooks": [], "story_anchor_fact_key": None, "lead_reason": ""},
                    "final_selected": [], "trace": await trace(state, "select_hooks", {"empty": True})}
        needs = Needs.model_validate(state["ctx"]["needs"])
        rel = {r["fact_key"]: ("high" if r["relevance"] >= 0.7 else "medium" if r["relevance"] >= 0.35 else "low")
               for r in state["ranked"]}
        cards = [{**_fact_brief(facts[k], state["locale"]), "relevance_to_customer": rel[k]}
                 for k in state["shortlist"]]
        user = (f"Customer needs (structured, confirmed): {json.dumps(needs.public_summary(), ensure_ascii=False)}\n"
                f"Latest concern: {needs.concerns[-1] if needs.concerns else 'none'}\n"
                f"Header already shows: {', '.join(state['ctx']['header_titles'])}\n"
                f"SHORTLIST (ranked by the dealership's evidence rules):\n{json.dumps(cards, ensure_ascii=False, indent=1)}")
        if state.get("objection"):
            user += f"\nThe customer just raised: <customer_words>{state.get('text') or state['objection']['kind']}</customer_words>"
        try:
            llm = deps.llm_factory()
            out = await llm.invoke(SelectHooksOut, system=P["select_hooks_system"], user=user, tier="capable",
                                   name="select_hooks", usage=deps.usage)
        except (AIUnavailable, AIInvalidOutput) as exc:
            return fail(state, "select_hooks", exc)
        sel = out.model_dump(mode="json")
        return {"selection": sel, "trace": await trace(state, "select_hooks",
                                                       {"chosen": [h["fact_key"] for h in sel["hooks"]]})}

    async def check_selection(state: PitchState) -> dict:
        sel = state["selection"] or {"hooks": []}
        allowed = state["shortlist"]
        chosen: list[str] = []
        dropped = []
        for h in sel["hooks"]:
            k = h["fact_key"]
            if k in allowed and k not in chosen:
                chosen.append(k)
            else:
                dropped.append(k)
        chosen = chosen[:5]
        needs = Needs.model_validate(state["ctx"]["needs"])
        guarded = lead_guard(chosen, [Ranked.model_validate(r) for r in state["ranked"]], needs)
        anchor = sel.get("story_anchor_fact_key")
        if anchor not in allowed:
            anchor = None
        sel = {**sel, "story_anchor_fact_key": anchor}
        if not guarded and allowed:
            return {"outcome": "failed", "outcome_detail": {"code": "invalid_selection",
                                                            "message": "The model selected no valid facts."},
                    "trace": await trace(state, "check_selection", {"dropped": dropped})}
        return {"final_selected": guarded, "selection": sel,
                "trace": await trace(state, "check_selection", {"final": guarded, "dropped": dropped,
                                                                 "lead_guard_moved": guarded[:1] != chosen[:1]})}

    def _vctx(state: PitchState, locale: str) -> VContext:
        prior = state["ctx"].get("prior_revision")
        parity = None
        if state["intent"] == "language" and prior:
            other = next((c for loc, c in prior["content"].items() if loc != locale), None)
            if other:
                parity = ComposeOut.model_validate(other["raw"])
        return VContext(locale=locale, facts=_facts(state), citable_facts=set(state.get("shortlist") or []) |
                        set(state.get("final_selected") or []), selected=state.get("final_selected") or [],
                        disclosures=_discs(state), policy_ids={p["id"] for p in state.get("passages") or []},
                        header_titles=state["ctx"]["header_titles"],
                        expect_elevator=state["ctx"]["expect_elevator"] and not state["ctx"]["is_public"]
                        and state["intent"] in ("generate",),
                        expect_objection=bool(state.get("objection")),
                        customer_name=state["ctx"]["needs"].get("customer_name"), parity_with=parity)

    async def compose(state: PitchState) -> dict:
        await deps.emit("compose", "start", {"repair": state.get("repair_count", 0)})
        locale = state["locale"]
        facts = _facts(state)
        discs = _discs(state)
        needs = Needs.model_validate(state["ctx"]["needs"])
        selected = state.get("final_selected") or []
        support = [k for k in state.get("shortlist") or [] if k not in selected]
        anchor = (state.get("selection") or {}).get("story_anchor_fact_key")
        obj = state.get("objection")
        elevator = _vctx(state, locale).expect_elevator
        system = P["compose_system"].format(
            locale_name=LOCALE_NAME[locale], script_rule=SCRIPT_RULE[locale],
            header_facts=", ".join(state["ctx"]["header_titles"]), spoken_words=SPOKEN_WORDS[locale],
            dse_language="English" if state.get("dse_locale", "en-IN") == "en-IN" else "Hindi",
            elevator_rule=("13. elevator_cue: one or two sentences for the DSE to introduce themself and True Value "
                           "(demo). No warranty or quality promise." if elevator else
                           "13. elevator_cue must be null (already given in this visit)."),
            objection_rule=("14. objection_response: 2–4 segments answering the customer's remark from the facts, "
                            "disclosures and policy passages only. If a policy passage is used, cite its id in refs "
                            "and policy_ids, and say general terms are not an individual entitlement. If the answer "
                            "is not in the evidence, say it is not available and offer what is documented."
                            if obj else "14. objection_response must be null and policy_ids empty."))
        name = needs.customer_name
        payload = {
            "customer": {"name_to_use": name, "needs": needs.public_summary(),
                         "latest_concern": needs.concerns[-1] if needs.concerns else None},
            "car": {k: v for k, v in state["ctx"]["header"].items() if k not in ("stock_id",)},
            "SELECTED_HOOK_FACTS_IN_ORDER": [
                {**_fact_brief(facts[k], locale),
                 "suggested_benefit": next((h["public_benefit"] for h in (state.get("selection") or {}).get("hooks", [])
                                            if h["fact_key"] == k), None)} for k in selected],
            "STORY_ANCHOR": anchor,
            "OTHER_CITABLE_FACTS": [_fact_brief(facts[k], locale) for k in support],
            "DISCLOSURES_CITABLE_AND_MUST_NOT_BE_CONTRADICTED": [_disc_brief(d) for d in discs.values()],
            "POLICY_PASSAGES": [{"id": p["id"], "title": p["title"], "text": p["body"]} for p in state.get("passages") or []],
        }
        user = json.dumps(payload, ensure_ascii=False, indent=1)
        if obj:
            user += f"\n<customer_words>{state.get('text') or obj['kind']}</customer_words>"
        if state.get("instruction"):
            user += f"\n<dse_instruction>{state['instruction']}</dse_instruction>"
        if state.get("repair_count", 0) > 0:
            problems = "\n".join(f"- [{i['surface']}#{i['index']}] {i['code']}: {i['message']}"
                                 for i in state["issues"] if i["severity"] == "error")
            user = (P["repair_preamble"] + problems + "\n\nPrevious draft:\n" +
                    json.dumps(state["draft"], ensure_ascii=False) + "\n\nInputs:\n" + user)
        try:
            llm = deps.llm_factory()
            out = await llm.invoke(ComposeOut, system=system, user=user, tier="capable", name="compose",
                                   usage=deps.usage)
        except (AIUnavailable, AIInvalidOutput) as exc:
            return fail(state, "compose", exc)
        return {"draft": out.model_dump(mode="json"), "trace": await trace(state, "compose")}

    async def validate(state: PitchState) -> dict:
        await deps.emit("validate", "start", None)
        out = ComposeOut.model_validate(state["draft"])
        vctx = _vctx(state, state["locale"])
        issues = validate_compose(vctx, out)
        if not errors(issues):
            policy_text = {p["id"]: p["body"] for p in state.get("passages") or []}
            try:
                llm = deps.llm_factory()
                issues += await semantic_check(llm, P["semantic_system"], vctx, out, policy_text, deps.usage)
            except (AIUnavailable, AIInvalidOutput) as exc:
                return fail(state, "semantic_check", exc)
        return {"issues": [i.as_dict() for i in issues],
                "trace": await trace(state, "validate", {"errors": len(errors(issues)),
                                                         "warnings": len(issues) - len(errors(issues)),
                                                         "codes": [f"{i.surface}#{i.index}:{i.code}" for i in issues]})}

    async def repair(state: PitchState) -> dict:
        return {"repair_count": state.get("repair_count", 0) + 1, "trace": await trace(state, "repair")}

    async def suppress_or_fail(state: PitchState) -> dict:
        """Suppress unsupported claims rather than rewrite them. Fail closed if the result is unusable."""
        out = ComposeOut.model_validate(state["draft"])
        bad = [Issue(**i) for i in state["issues"] if i["severity"] == "error"]
        # Duration is not an evidence problem: shorten the spoken opening instead of deleting it.
        too_long = any(i.code == "spoken_too_long" for i in bad)
        bad = [i for i in bad if i.code != "spoken_too_long"]
        global_bad = [i for i in bad if i.index is None and i.surface not in ("spoken",)]
        if global_bad:
            return {"outcome": "failed", "outcome_detail": {"code": "validation_failed",
                                                            "issues": [i.as_dict() for i in bad]}}
        drop: dict[str, set[int]] = {}
        for i in bad:
            drop.setdefault(i.surface, set()).add(i.index if i.index is not None else -1)
        suppressed = [i.as_dict() for i in bad]
        hooks = [h for n, h in enumerate(out.hooks) if n not in drop.get("hooks", set())]
        story = [s for n, s in enumerate(out.story) if n not in drop.get("story", set())]
        spoken = [] if -1 in drop.get("spoken", set()) else [s for n, s in enumerate(out.spoken)
                                                             if n not in drop.get("spoken", set())]
        if too_long and spoken:
            limit = 38 * WPS.get(state["locale"], 2.4)
            while len(spoken) > 1 and word_count(spoken) > limit:
                spoken = spoken[:-1]
        obj = out.objection_response
        if obj is not None:
            obj = [s for n, s in enumerate(obj) if n not in drop.get("objection", set())] or None
        cues = [c for n, c in enumerate(out.dse_cues) if n not in drop.get("dse_cues", set())]
        pruned = out.model_copy(update={"hooks": hooks, "story": story, "spoken": spoken,
                                        "objection_response": obj, "dse_cues": cues})
        sel = [h.fact_key for h in hooks]
        vctx = _vctx(state, state["locale"])
        vctx.selected = sel
        re_issues = errors(validate_compose(vctx, pruned))
        re_issues = [i for i in re_issues if i.code not in ("story_length", "spoken_missing", "no_demonstration",
                                                            "objection_missing")]
        usable = (hooks or story) and not re_issues
        if not usable:
            return {"outcome": "failed", "outcome_detail": {"code": "validation_failed",
                                                            "issues": [i.as_dict() for i in bad]}}
        return {"draft": pruned.model_dump(mode="json"), "final_selected": sel, "suppressed": suppressed,
                "trace": await trace(state, "suppress", {"suppressed": len(suppressed)})}

    async def save_and_present(state: PitchState) -> dict:
        await deps.emit("save", "start", None)
        assert deps.save is not None
        res = await deps.save(dict(state))
        return {"outcome": res["outcome"], "outcome_detail": res,
                "trace": await trace(state, "save_and_present", {"outcome": res["outcome"]})}

    # ---------------- routing ----------------

    def after_load(state: PitchState) -> str:
        it = state["intent"]
        if it == "interpret":
            return "interpret_needs"
        if it == "objection":
            return "classify_objection"
        if it in ("edit", "language"):
            prior = state["ctx"].get("prior_revision")
            return "reuse_selection" if prior else "check_eligibility"
        return "check_eligibility"

    async def reuse_selection(state: PitchState) -> dict:
        prior = state["ctx"]["prior_revision"]
        sel = prior["selection"]
        facts = state["ctx"]["facts"]
        final = [k for k in sel.get("final", []) if k in facts and not facts[k].get("hold")]
        return {"selection": sel.get("model"), "final_selected": final, "shortlist": sel.get("shortlist", final),
                "ranked": sel.get("ranked", []), "passages": sel.get("passages", []),
                "trace": await trace(state, "reuse_selection", {"final": final})}

    def after_objection(state: PitchState) -> str:
        return END if state.get("outcome") else "route_objection_effects"

    def after_effects(state: PitchState) -> str:
        return END if state.get("outcome") else "check_eligibility"

    def after_eligibility(state: PitchState) -> str:
        return END if state.get("outcome") else "prepare_evidence"

    def ok_or_end(nxt: str) -> Callable[[PitchState], str]:
        return lambda s: END if s.get("outcome") else nxt

    def after_validate(state: PitchState) -> str:
        if state.get("outcome"):
            return END
        if not [i for i in state["issues"] if i["severity"] == "error"]:
            return "save_and_present"
        return "repair" if state.get("repair_count", 0) == 0 else "suppress_or_fail"

    g = StateGraph(PitchState)
    for name, fn in [("load_context", load_context), ("interpret_needs", interpret_needs),
                     ("classify_objection", classify_objection), ("route_objection_effects", route_objection_effects),
                     ("check_eligibility", check_eligibility), ("prepare_evidence", prepare_evidence),
                     ("select_hooks", select_hooks), ("check_selection", check_selection),
                     ("reuse_selection", reuse_selection), ("compose", compose), ("validate", validate),
                     ("repair", repair), ("suppress_or_fail", suppress_or_fail),
                     ("save_and_present", save_and_present)]:
        g.add_node(name, fn)
    g.add_edge(START, "load_context")
    g.add_conditional_edges("load_context", after_load,
                            ["interpret_needs", "classify_objection", "check_eligibility", "reuse_selection"])
    g.add_edge("interpret_needs", END)
    g.add_conditional_edges("classify_objection", after_objection, ["route_objection_effects", END])
    g.add_conditional_edges("route_objection_effects", after_effects, ["check_eligibility", END])
    g.add_conditional_edges("check_eligibility", after_eligibility, ["prepare_evidence", END])
    g.add_conditional_edges("prepare_evidence", ok_or_end("select_hooks"), ["select_hooks", END])
    g.add_conditional_edges("select_hooks", ok_or_end("check_selection"), ["check_selection", END])
    g.add_conditional_edges("check_selection", ok_or_end("compose"), ["compose", END])
    g.add_conditional_edges("reuse_selection", ok_or_end("compose"), ["compose", END])
    g.add_conditional_edges("compose", ok_or_end("validate"), ["validate", END])
    g.add_conditional_edges("validate", after_validate, ["save_and_present", "repair", "suppress_or_fail", END])
    g.add_edge("repair", "compose")
    g.add_conditional_edges("suppress_or_fail", ok_or_end("save_and_present"), ["save_and_present", END])
    g.add_edge("save_and_present", END)
    return g.compile()


def node_names() -> list[str]:
    return ["load_context", "interpret_needs", "classify_objection", "route_objection_effects", "check_eligibility",
            "prepare_evidence", "select_hooks", "check_selection", "reuse_selection", "compose", "validate",
            "repair", "suppress_or_fail", "save_and_present"]


Any_ = Any
