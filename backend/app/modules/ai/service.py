"""Pitch orchestration: bounded graph runs, progress events, compare-and-set save, revision rendering."""

from __future__ import annotations

import asyncio
import logging
import traceback
from collections import defaultdict
from typing import Any

from sqlalchemy import func, select, update

from app.config import get_settings
from app.db import sessionmaker, utcnow
from app.models import (
    FactHold,
    GraphRun,
    PitchRevision,
    PreferenceRevision,
    ReviewTask,
    Vehicle,
    Visit,
    VisitEvent,
)
from app.modules.ai.graph.build import Deps, build_graph
from app.modules.ai.llm import Usage, get_llm
from app.modules.ai.render.slots import render_model_text
from app.modules.ai.schemas import ComposeOut
from app.modules.research.ranking import RankingConfig
from app.modules.research.types import CandidateFact, Disclosure
from app.modules.visits.needs import Needs

log = logging.getLogger("truevalue.ai")

# ---------------- in-process progress bus (single-process local deployment) ----------------

_subscribers: dict[int, list[asyncio.Queue]] = defaultdict(list)
_history: dict[int, list[dict]] = defaultdict(list)
_tasks: dict[int, asyncio.Task] = {}


def subscribe(run_id: int) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    for ev in _history.get(run_id, []):
        q.put_nowait(ev)
    _subscribers[run_id].append(q)
    return q


def unsubscribe(run_id: int, q: asyncio.Queue) -> None:
    if q in _subscribers.get(run_id, []):
        _subscribers[run_id].remove(q)


async def _publish(run_id: int, event: dict) -> None:
    _history[run_id].append(event)
    if len(_history) > 200:
        for k in list(_history)[:50]:
            _history.pop(k, None)
    for q in list(_subscribers.get(run_id, [])):
        q.put_nowait(event)


# ---------------- rendering ----------------

def render_content(raw: ComposeOut, locale: str, facts: dict[str, CandidateFact],
                   discs: dict[str, Disclosure]) -> dict:
    slots = {k: f.slots for k, f in facts.items()} | {k: d.slots for k, d in discs.items()}

    def disp(t: str) -> str:
        return render_model_text(t, slots, locale, "display")

    def speak(t: str) -> str:
        return render_model_text(t, slots, locale, "speech")

    hooks = []
    for h in raw.hooks:
        f = facts.get(h.fact_key)
        hooks.append({"fact_key": h.fact_key, "title": disp(h.title), "benefit": disp(h.benefit),
                      "show_at_car": disp(h.show_at_car),
                      "depends_on": f.depends_on if f else []})
    return {
        "raw": raw.model_dump(mode="json"),
        "display": {
            "elevator_cue": disp(raw.elevator_cue) if raw.elevator_cue else None,
            "hooks": hooks,
            "story": [{"kind": s.kind, "text": disp(s.text), "refs": s.refs} for s in raw.story],
            "spoken": " ".join(disp(s.text) for s in raw.spoken),
            "dse_cues": [{"text": render_model_text(c.text, slots, "en-IN"), "refs": c.refs} for c in raw.dse_cues],
            "objection_response": [{"kind": s.kind, "text": disp(s.text), "refs": s.refs}
                                   for s in raw.objection_response] if raw.objection_response else None,
            "policy_ids": raw.policy_ids,
        },
        "speech": {"opening": " ".join(speak(s.text) for s in raw.spoken),
                   "story": " ".join(speak(s.text) for s in raw.story)},
    }


# ---------------- persistence callbacks ----------------

async def _persist_hold(visit_id: int, vehicle_id: int, fact_key: str, text: str) -> None:
    async with sessionmaker()() as db:
        visit = await db.get(Visit, visit_id)
        v = await db.get(Vehicle, vehicle_id)
        exists = (await db.execute(select(FactHold).where(FactHold.vehicle_id == vehicle_id,
                                                          FactHold.fact_key == fact_key,
                                                          FactHold.resolved_at.is_(None)))).scalar_one_or_none()
        if not exists:
            db.add(FactHold(vehicle_id=vehicle_id, fact_key=fact_key, reason="Factual challenge raised during a visit",
                            raised_by=visit.dse_user_id, visit_id=visit_id))
            db.add(ReviewTask(dealer_id=v.dealer_id, vehicle_id=vehicle_id, kind="fact_challenge", fact_key=fact_key,
                              message=f"Customer/DSE disputes {fact_key}. Claim paused until reviewed.",
                              revision=v.current_revision, created_by=visit.dse_user_id))
            db.add(VisitEvent(visit_id=visit_id, dealer_id=v.dealer_id, type="fact_challenged", vehicle_id=vehicle_id,
                              actor_user_id=visit.dse_user_id, payload={"fact_key": fact_key}))
        await db.commit()


async def _persist_concern(visit_id: int, concern: str) -> int:
    async with sessionmaker()() as db:
        visit = (await db.execute(select(Visit).where(Visit.id == visit_id).with_for_update())).scalar_one()
        cur = (await db.execute(select(PreferenceRevision).where(PreferenceRevision.visit_id == visit_id,
                                                                 PreferenceRevision.revision == visit.pref_revision))
               ).scalar_one_or_none()
        needs = Needs.model_validate(cur.needs if cur else {})
        if concern not in needs.concerns:
            needs.concerns.append(concern)  # type: ignore[arg-type]
        visit.pref_revision += 1
        db.add(PreferenceRevision(visit_id=visit_id, revision=visit.pref_revision, needs=needs.model_dump(mode="json"),
                                  source="feedback", change_summary=[{"field": "concerns", "added": concern}]))
        await db.commit()
        return visit.pref_revision


async def _flag_inspection(visit_id: int, vehicle_id: int, component: str) -> None:
    async with sessionmaker()() as db:
        v = await db.get(Vehicle, vehicle_id)
        db.add(ReviewTask(dealer_id=v.dealer_id, vehicle_id=vehicle_id, kind="follow_up",
                          message=f"Customer asked to see {component} records; none on file. Flag for inspection.",
                          revision=v.current_revision))
        await db.commit()


async def _save(state: dict) -> dict:
    """Commit only if every input version is still current; otherwise reject as stale."""
    iv = state["ctx"]["input_versions"]
    async with sessionmaker()() as db:
        visit = (await db.execute(select(Visit).where(Visit.id == state["visit_id"]).with_for_update())).scalar_one()
        v = await db.get(Vehicle, state["vehicle_id"])
        if visit.pref_revision != iv["pref_revision"] or v.current_revision != iv["vehicle_revision"] \
                or visit.status != "open" or visit.current_vehicle_id not in (None, v.id):
            return {"outcome": "stale", "message": "Inputs changed while generating; the result was discarded."}
        facts = {k: CandidateFact.model_validate(x) for k, x in state["ctx"]["facts"].items()}
        discs = {k: Disclosure.model_validate(x) for k, x in state["ctx"]["disclosures"].items()}
        raw = ComposeOut.model_validate(state["draft"])
        content = render_content(raw, state["locale"], facts, discs)
        content["warnings"] = [i for i in state.get("issues", []) if i["severity"] == "warning"]
        content["suppressed"] = state.get("suppressed", [])
        validation = {"issues": state.get("issues", []), "suppressed": state.get("suppressed", []),
                      "repairs": state.get("repair_count", 0)}
        s = get_settings()
        model_info = {"capable": s.openai_model, "fast": s.openai_fast_model or s.openai_model,
                      "prompt_version": iv["prompt_version"]}
        if state["intent"] == "language":
            prior = state["ctx"]["prior_revision"]
            rev = await db.get(PitchRevision, prior["id"]) if prior else None
            if rev is None or rev.status != "current":
                return {"outcome": "stale", "message": "The presentation changed; switch language again."}
            rev.content = {**rev.content, state["locale"]: content}
            rev.validation = {**rev.validation, state["locale"]: validation}
            await db.commit()
            return {"outcome": "saved", "revision_id": rev.id, "revision_no": rev.revision_no,
                    "locale": state["locale"]}
        prev_no = (await db.execute(select(func.max(PitchRevision.revision_no)).where(
            PitchRevision.visit_id == visit.id, PitchRevision.vehicle_id == v.id))).scalar() or 0
        await db.execute(update(PitchRevision).where(PitchRevision.visit_id == visit.id,
                                                     PitchRevision.vehicle_id == v.id,
                                                     PitchRevision.status == "current").values(status="superseded"))
        selection = {"model": state.get("selection"), "final": state.get("final_selected") or [],
                     "shortlist": state.get("shortlist") or [], "ranked": state.get("ranked") or [],
                     "gated_out": state.get("gated_out") or [], "duplicates": state.get("duplicates") or [],
                     "passages": state.get("passages") or []}
        rev = PitchRevision(visit_id=visit.id, vehicle_id=v.id, revision_no=prev_no + 1,
                            graph_run_id=state.get("run_id"), input_versions=iv, selection=selection,
                            content={state["locale"]: content}, validation={state["locale"]: validation},
                            model_info=model_info, status="current",
                            change_note=_change_note(state))
        db.add(rev)
        if raw.elevator_cue and visit.elevator_cue is None:
            visit.elevator_cue = {state["locale"]: content["display"]["elevator_cue"]}
        await db.flush()
        db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="pitch_generated", vehicle_id=v.id,
                          payload={"revision_no": rev.revision_no, "intent": state["intent"]}))
        await db.commit()
        return {"outcome": "saved", "revision_id": rev.id, "revision_no": rev.revision_no, "locale": state["locale"]}


def _change_note(state: dict) -> str:
    it = state["intent"]
    if it == "objection" and state.get("objection"):
        return f"Responded to: {state['objection']['kind'].replace('_', ' ')}"
    if it == "fact_challenge":
        return "Regenerated after a factual challenge (claim paused)"
    if it == "edit":
        return "Presentation edit"
    return "Generated for current needs"


# ---------------- entry points ----------------

async def start_run(*, visit_id: int, vehicle_id: int, intent: str, locale: str, dse_locale: str = "en-IN",
                    text: str | None = None, chip: str | None = None, fact_key: str | None = None,
                    instruction: str | None = None, acknowledge_unconfirmed: bool = False) -> int:
    async with sessionmaker()() as db:
        visit = await db.get(Visit, visit_id)
        v = await db.get(Vehicle, vehicle_id)
        run = GraphRun(visit_id=visit_id, vehicle_id=vehicle_id, intent=intent, status="running",
                       input_versions={"pref_revision": visit.pref_revision, "vehicle_revision": v.current_revision,
                                       "locale": locale})
        db.add(run)
        await db.commit()
        run_id = run.id
    state = {"intent": intent, "visit_id": visit_id, "vehicle_id": vehicle_id, "locale": locale,
             "dse_locale": dse_locale, "text": text, "chip": chip, "fact_key": fact_key, "instruction": instruction,
             "acknowledge_unconfirmed": acknowledge_unconfirmed, "run_id": run_id}
    _tasks[run_id] = asyncio.create_task(_execute(run_id, state))
    return run_id


async def _execute(run_id: int, state: dict) -> dict:
    usage = Usage()

    async def emit(node: str, status: str, info: dict | None) -> None:
        await _publish(run_id, {"type": "progress", "node": node, "status": status})

    deps = Deps(sessions=sessionmaker(), llm_factory=get_llm, emit=emit, today=get_settings().today(), usage=usage,
                ranking=RankingConfig(), persist_hold=_persist_hold, persist_concern=_persist_concern,
                flag_inspection=_flag_inspection, save=_save)
    if state["intent"] == "fact_challenge":
        await _persist_hold(state["visit_id"], state["vehicle_id"], state["fact_key"], state.get("text") or "")
        state["intent"] = "generate"
        state["was_challenge"] = True
    graph = build_graph(deps)
    final: dict[str, Any] = {}
    error = None
    try:
        final = await asyncio.wait_for(graph.ainvoke(state), timeout=180)
    except TimeoutError:
        error = "timeout"
        final = {"outcome": "failed", "outcome_detail": {"code": "timeout", "message": "Generation took too long."}}
    except Exception as exc:  # noqa: BLE001  — fail closed, never fake success
        error = exc.__class__.__name__
        # Code locations only: exception messages may echo customer words or record contents.
        where = " <- ".join(f"{f.filename.rsplit('app', 1)[-1]}:{f.lineno} {f.name}"
                            for f in reversed(traceback.extract_tb(exc.__traceback__)[-4:]))
        log.error("pitch run %s failed internally: %s at %s", run_id, error, where)
        final = {"outcome": "failed", "outcome_detail": {"code": "internal", "message": "Generation failed."}}
    outcome = final.get("outcome") or "failed"
    result = {"run_id": run_id, "outcome": outcome, "detail": final.get("outcome_detail") or {},
              "trace": final.get("trace") or []}
    async with sessionmaker()() as db:
        run = await db.get(GraphRun, run_id)
        run.status = outcome
        run.node_trace = result["trace"]
        run.usage = usage.as_dict()
        run.error = error or (result["detail"].get("code") if outcome == "failed" else None)
        run.finished_at = utcnow()
        await db.commit()
    await _publish(run_id, {"type": "done", **{k: v for k, v in result.items() if k != "trace"}})
    _tasks.pop(run_id, None)
    return result


async def wait_for(run_id: int) -> dict | None:
    t = _tasks.get(run_id)
    if t:
        return await t
    return None


async def mark_interrupted_runs() -> None:
    async with sessionmaker()() as db:
        await db.execute(update(GraphRun).where(GraphRun.status == "running").values(
            status="failed", error="interrupted", finished_at=utcnow()))
        await db.commit()


async def interpret(text: str) -> dict:
    """Structured extraction of needs from a short DSE summary / transcript. Result requires DSE confirmation."""
    from app.modules.ai.prompts import load_prompts
    from app.modules.ai.schemas import InterpretNeedsOut

    usage = Usage()
    llm = get_llm()
    out = await llm.invoke(InterpretNeedsOut, system=load_prompts()["interpret_system"],
                           user=f"<customer_words>{text}</customer_words>", tier="fast", name="interpret_needs",
                           usage=usage)
    return out.model_dump(mode="json")
