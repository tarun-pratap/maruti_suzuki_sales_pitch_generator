"""Customer needs (visit preference revision content). Tap-first; every field may be unknown."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.visits.quote import BudgetBasis

Strength = Literal["must", "prefer", "either"]
FuelPref = Literal["petrol", "diesel", "cng", "hybrid", "electric"]

PRIORITIES = (
    "family_space", "low_upfront_spend", "parking_ease", "connectivity", "comfort", "safety_equipment",
    "documented_history", "fuel_type", "automatic_ease", "style", "coverage",
)
CONCERNS = (
    "upfront_expense", "maintenance", "condition_history", "document_clarity", "price_comparison",
)
USES = ("daily_commute", "weekend_family_luggage", "city_parking", "highway_trips", "first_car")

Priority = Literal[
    "family_space", "low_upfront_spend", "parking_ease", "connectivity", "comfort", "safety_equipment",
    "documented_history", "fuel_type", "automatic_ease", "style", "coverage",
]
Concern = Literal["upfront_expense", "maintenance", "condition_history", "document_clarity", "price_comparison"]
Use = Literal["daily_commute", "weekend_family_luggage", "city_parking", "highway_trips", "first_car"]


class Needs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: str | None = Field(default=None, max_length=40)
    model: str | None = None
    model_strength: Strength = "prefer"
    budget_inr: int | None = Field(default=None, ge=0)
    budget_basis: BudgetBasis | None = None
    fuel: FuelPref | None = None
    fuel_strength: Strength = "either"
    transmission: Literal["manual", "automatic"] | None = None
    transmission_strength: Strength = "either"
    priority: Priority | None = None
    concerns: list[Concern] = Field(default_factory=list)  # ordered; latest last
    uses: list[Use] = Field(default_factory=list)
    daily_km: int | None = Field(default=None, ge=0, le=1000)
    family_size: int | None = Field(default=None, ge=1, le=12)
    timeline: Literal["this_week", "this_month", "later", "unknown"] | None = None
    language: Literal["en-IN", "hi-IN"] = "en-IN"

    def is_empty(self) -> bool:
        return not any([self.model, self.budget_inr, self.fuel, self.transmission, self.priority, self.concerns,
                        self.uses, self.daily_km, self.family_size])

    def public_summary(self) -> dict:
        """What the model may see: no name, no contact data."""
        d = self.model_dump(exclude={"customer_name", "language"}, exclude_none=True)
        return {k: v for k, v in d.items() if v not in ([], None)}
