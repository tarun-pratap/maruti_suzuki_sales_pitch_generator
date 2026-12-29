"""Deterministic research engine: normalized bundle → evaluations, candidate facts, disclosures.

Works without any API key. Called at import/commit time and whenever the record changes.
"""

from __future__ import annotations

from app.modules.inventory.bundle import VehicleBundle
from app.modules.research.catalogue import CATALOGUE, CATALOGUE_VERSION
from app.modules.research.rules import owner_fitment, premium_tv_unique, vehicle  # noqa: F401  (register rules)
from app.modules.research.rules.base import REGISTRY, RULE_VERSION, Ctx, RuleConfig
from app.modules.research.rules.disclosures import build_disclosures
from app.modules.research.types import EngineResult, Evaluation

# Which bundle sections each catalogue item reads. Used to limit re-evaluation and to explain
# which observations a source correction affected.
DEPENDENCIES: dict[str, set[str]] = {
    "R01": {"vehicle"}, "R02": {"vehicle"}, "R03": {"vehicle"},
    "R04": {"service_entries", "service_history"}, "R05": {"vehicle"}, "R06": {"findings", "work_items"},
    "R07": {"work_items", "findings"}, "R08": {"coverages"}, "R13": {"vehicle"}, "R14": {"vehicle"},
    **{f"R{n}": {"equipment"} for n in (15, 16, 17, 18, 19, 20, 21, 24, 25, 26, 27, 28, 37, 38)},
    "R22": {"vehicle", "documents"}, "R23": {"vehicle", "documents"}, "R29": {"vehicle"}, "R30": {"vehicle"},
    "R31": {"paint"}, "R32": {"certification"}, "R33": {"inspections"}, "R34": {"work_items", "findings"},
    "R35": {"work_items"}, "R36": {"coverages"}, "R39": {"vehicle"}, "R40": {"vehicle"},
    "S01": {"supplementary"}, "S02": {"supplementary"}, "S03": {"supplementary"},
    "S04": {"service_entries"}, "S05": {"vehicle"}, "S06": {"findings"},
    "R09": set(), "R10": set(), "R11": set(), "R12": set(),
}


def evaluate(bundle: VehicleBundle, cfg: RuleConfig, holds: set[str] | None = None) -> EngineResult:
    ctx = Ctx(b=bundle, cfg=cfg)
    build_disclosures(ctx)
    evaluations: list[Evaluation] = []
    for item in CATALOGUE:
        fn = REGISTRY.get(item.id)
        if fn is None:
            raise RuntimeError(f"no rule registered for {item.id}")
        evaluations.append(fn(ctx))
    holds = holds or set()
    for f in ctx.facts:
        if f.fact_key in holds:
            f.hold = True
    return EngineResult(catalogue_version=CATALOGUE_VERSION, rule_version=RULE_VERSION, evaluations=evaluations,
                        facts=ctx.facts, disclosures=ctx.disclosures, review_items=ctx.review)


def changed_sections(old: VehicleBundle | None, new: VehicleBundle) -> set[str]:
    if old is None:
        return set(VehicleBundle.model_fields)
    changed = set()
    for name in VehicleBundle.model_fields:
        if getattr(old, name) != getattr(new, name):
            changed.add(name)
    return changed


def affected_items(sections: set[str]) -> list[str]:
    return sorted(i for i, deps in DEPENDENCIES.items() if deps & sections)


def summary(result: EngineResult) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in result.evaluations:
        out[e.result] = out.get(e.result, 0) + 1
    return out
