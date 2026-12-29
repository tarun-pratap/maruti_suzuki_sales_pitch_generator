"""TEST DOUBLES ONLY. Never imported by the application.

`ScriptedLLM` answers each named model call from the real prompt payload the graph sends, so the
graph, slot rendering, validators and persistence run exactly as with a live model. Individual calls
can be overridden with a function or an exception to exercise failure paths.
"""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Callable
from typing import Any

from app.modules.ai.llm import AIInvalidOutput, AIUnavailable, CallRecord, Usage
from app.modules.ai.schemas import (
    ClassifyObjectionOut,
    ComposeOut,
    InterpretNeedsOut,
    SelectHooksOut,
    SemanticCheckOut,
)

NEUTRAL_TITLES = ["Recorded detail on this unit", "Worth a look together", "Proof kept on file",
                  "Something to try here", "One more point to see"]


def _json_after(marker: str, text: str) -> Any:
    i = text.index(marker) + len(marker)
    return json.JSONDecoder().raw_decode(text[i:].lstrip())[0]


def default_select(user: str) -> dict:
    shortlist = _json_after("SHORTLIST (ranked by the dealership's evidence rules):", user)
    picks = shortlist[:3]
    return {"hooks": [{"fact_key": c["key"], "benefit_tag": (c["benefit_tags"] or ["documented_history"])[0],
                       "public_benefit": "A dated record you can check yourself."} for c in picks],
            "story_anchor_fact_key": picks[0]["key"] if picks else None,
            "lead_reason": "It matches what the customer asked about most recently."}


EN = {"titles": NEUTRAL_TITLES, "benefit": "You can see the record for this yourself.",
      "show": "Let us look at the record together.",
      "bridge": "You mentioned what matters most to you, so let us start there.",
      "fact": "This unit has a dated record for this, and we can read it together now.",
      "invite": "Let us walk to the car and check it with our own eyes.",
      "sp1": "Thank you for telling me what matters to you. Let us take this one step at a time, and you can stop "
             "me whenever you like.",
      "sp2": "This unit has a dated record for the first point on the screen, and we can read it together before "
             "we decide anything.",
      "obj": "General terms are not a promise for one car; this car's own records are what we can show you.",
      "elev": "Welcome. I will walk you through this car and its records."}
HI = {"titles": ["इस कार का दर्ज ब्योरा", "साथ में देखने लायक", "फ़ाइल में रखा सबूत", "यहाँ आज़माकर देखें",
                 "एक और बात देखें"],
      "benefit": "इसका रिकॉर्ड आप ख़ुद देख सकते हैं।", "show": "आइए, रिकॉर्ड साथ में देखें।",
      "bridge": "आपने बताया कि आपके लिए क्या ज़रूरी है, तो वहीं से शुरू करते हैं।",
      "fact": "इस कार का इसके लिए तारीख़ वाला रिकॉर्ड है, इसे अभी साथ में पढ़ते हैं।",
      "invite": "चलिए, कार के पास चलकर अपनी आँखों से देखते हैं।",
      "sp1": "आपने जो बताया उसके लिए धन्यवाद। हम एक-एक करके देखेंगे, और आप जब चाहें मुझे रोक सकते हैं।",
      "sp2": "स्क्रीन पर पहली बात का तारीख़ वाला रिकॉर्ड है, कुछ भी तय करने से पहले इसे साथ में पढ़ लेते हैं।",
      "obj": "सामान्य शर्तें किसी एक कार का वादा नहीं हैं; इस कार के अपने रिकॉर्ड ही हम दिखा सकते हैं।",
      "elev": "नमस्ते। मैं आपको यह कार और इसके रिकॉर्ड दिखाऊँगा।"}


def default_compose(user: str, system: str = "") -> dict:
    payload = json.JSONDecoder().raw_decode(user[user.index("{"):])[0]
    sel = payload["SELECTED_HOOK_FACTS_IN_ORDER"]
    t = HI if "conversational Hindi" in system else EN
    hooks = [{"fact_key": f["key"], "title": t["titles"][i], "benefit": t["benefit"], "show_at_car": t["show"]}
             for i, f in enumerate(sel)]
    first = sel[0]["key"] if sel else None
    demo = next((f["key"] for f in sel if f.get("physical_check")), first)
    story = [{"kind": "bridge", "text": t["bridge"], "refs": []},
             {"kind": "fact", "text": t["fact"], "refs": [first]},
             {"kind": "invite", "text": t["invite"], "refs": [demo]}]
    spoken = [{"kind": "bridge", "text": t["sp1"], "refs": []},
              {"kind": "fact", "text": t["sp2"], "refs": [first]},
              {"kind": "invite", "text": t["invite"], "refs": [demo]}]
    objection, policy_ids = None, []
    if "<customer_words>" in user:
        pids = [p["id"] for p in payload.get("POLICY_PASSAGES", [])]
        policy_ids = pids[:1]
        objection = [{"kind": "fact", "text": t["obj"], "refs": policy_ids or [first]}]
    return {"elevator_cue": t["elev"] if "elevator_cue: one or two" in system else None,
            "hooks": hooks, "story": story, "spoken": spoken,
            "dse_cues": [{"text": "Open the job record before walking to the car.", "refs": []}],
            "objection_response": objection, "policy_ids": policy_ids}


def default_semantic(user: str) -> dict:
    items = json.loads(user[user.index("["):])
    return {"verdicts": [{"segment_id": it["segment_id"], "verdict": "supported", "problem": None} for it in items]}


def default_interpret(user: str) -> dict:
    words = user.lower()
    concerns = ["upfront_expense"] if re.search(r"kharch|spend|expense", words) else []
    fuel = "cng" if "cng" in words else None
    return {"extracted": {"model": None, "model_strength": None, "budget_inr": None, "budget_basis": None,
                          "fuel": fuel, "fuel_strength": "must" if fuel and "only" in words else None,
                          "transmission": None, "transmission_strength": None, "priority": None,
                          "concerns": concerns, "uses": [], "daily_km": None, "family_size": None,
                          "preferred_language": None},
            "evidence": [], "ambiguous_hard_constraints": [], "notes_for_dse": None}


def default_classify(user: str) -> dict:
    w = user.lower()
    kind = ("cost_after_purchase" if re.search(r"kharch|spend|expense", w) else
            "seller_reason" if "sell" in w or "becha" in w else
            "fact_challenge" if "never" in w else "other")
    return {"kind": kind, "component": None, "challenged_fact_key": None, "proposed_constraint": None,
            "language": None}


DEFAULTS: dict[str, tuple[type, Callable[[str], dict]]] = {
    "select_hooks": (SelectHooksOut, default_select), "compose": (ComposeOut, default_compose),
    "semantic_check": (SemanticCheckOut, default_semantic), "interpret_needs": (InterpretNeedsOut, default_interpret),
    "classify_objection": (ClassifyObjectionOut, default_classify),
}


class ScriptedLLM:
    def __init__(self, overrides: dict[str, Any] | None = None):
        self.overrides = overrides or {}
        self.calls: list[dict] = []

    def model_name(self, tier: str) -> str:
        return f"fake-{tier}"

    async def invoke(self, schema, *, system: str, user: str, tier: str, name: str, usage: Usage):
        self.calls.append({"name": name, "tier": tier, "system": system, "user": user})
        usage.calls.append(CallRecord(name=name, tier=tier, model=self.model_name(tier), ms=1))
        o = self.overrides.get(name)
        if isinstance(o, list):  # successive answers per call
            o = o.pop(0) if o else None
        if isinstance(o, BaseException):
            raise o
        if o is not None and not callable(o):
            data = o
        else:
            fn = o or DEFAULTS[name][1]
            params = inspect.signature(fn).parameters
            data = fn(user, system) if len(params) >= 2 else fn(user)
            if inspect.isawaitable(data):
                data = await data
        if data is None:
            raise AIInvalidOutput("empty")
        return schema.model_validate(data)

    def names(self) -> list[str]:
        return [c["name"] for c in self.calls]


__all__ = ["AIInvalidOutput", "AIUnavailable", "ScriptedLLM", "default_compose", "default_select"]
