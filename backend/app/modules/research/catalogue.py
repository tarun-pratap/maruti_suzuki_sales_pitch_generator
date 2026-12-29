"""Embedded research catalogue.

Annexure 1 p.5 ("52 Important Parameters") yields 40 numbered examples under 21 headings in six
groups. IDs here are local. This is NOT the complete official 52-field dictionary; request it
from the dealer. Supplementary fields (S01…) are separate and never counted toward any total.
"""

from __future__ import annotations

from dataclasses import dataclass, field

CATALOGUE_VERSION = "cat-2026.12-1"

GROUPS = {
    "vehicle": ("Vehicle", "वाहन"),
    "prior_owner": ("Prior owner", "पिछले मालिक"),
    "fitment": ("Fitment", "फ़िटमेंट"),
    "premium": ("Premium", "प्रीमियम"),
    "true_value": ("True Value", "ट्रू वैल्यू"),
    "unique": ("Unique", "विशेष"),
    "supplementary": ("Supplementary", "अतिरिक्त"),
}

# Controlled benefit-tag vocabulary. Ranking and the model only use these.
BENEFIT_TAGS = (
    "immediate_expense", "included_work", "known_buyer_cost", "maintenance", "service_record",
    "fuel_type_match", "family_space", "luggage", "rear_comfort", "parking_aid", "connectivity",
    "convenience", "safety_equipment", "comfort", "style", "ownership_history", "coverage",
    "certification", "condition_transparency", "drivetrain", "commute",
)


@dataclass(frozen=True)
class CatalogueItem:
    id: str
    group: str
    label_en: str
    label_hi: str
    rule_en: str
    inputs: tuple[str, ...]
    benefit_tags: tuple[str, ...] = ()
    excluded: bool = False
    supplementary: bool = False
    demo_hint_en: str | None = None
    demo_hint_hi: str | None = None
    page_ref: str = "Annexure 1 p.5; Annexure 2 p.27"
    extra: dict = field(default_factory=dict)


def _i(id, group, en, hi, rule, inputs, tags=(), **kw) -> CatalogueItem:
    return CatalogueItem(id, group, en, hi, rule, tuple(inputs), tuple(tags), **kw)


CATALOGUE: tuple[CatalogueItem, ...] = (
    _i("R01", "vehicle", "Moderate running", "सामान्य चली हुई",
       "Odometer, dated age and an approved comparison band. Without a benchmark show raw km only.",
       ["odometer_km", "odometer_date", "manufacture_year", "registration_date", "config.bands"]),
    _i("R02", "vehicle", "Older with lower running", "पुरानी पर कम चली",
       "Approved age and low-use thresholds for a comparable cohort. Never infer remaining life.",
       ["odometer_km", "manufacture_year", "registration_date", "config.bands"]),
    _i("R03", "vehicle", "Younger with higher running", "नई पर ज़्यादा चली",
       "Approved age and high-use bands. Never infer city, highway or commercial use.",
       ["odometer_km", "manufacture_year", "registration_date", "config.bands"]),
    _i("R04", "vehicle", "All services at authorised workshops", "सभी सर्विस अधिकृत वर्कशॉप पर",
       "Complete service coverage and authorised records. A single invoice supports only that entry.",
       ["service_history.coverage", "service_entries"], ("service_record", "maintenance")),
    _i("R05", "vehicle", "Minor accident", "मामूली दुर्घटना",
       "Documented classification and affected areas. Disclose history and current repair status.",
       ["accident_history"]),
    _i("R06", "vehicle", "Good exterior and interior", "बाहर और अंदर की अच्छी हालत",
       "Check exterior and cabin independently and retain defects. No blanket claim from one photo.",
       ["findings"], ("condition_transparency",)),
    _i("R07", "vehicle", "Tyre condition", "टायरों की हालत",
       "Position, measurement, dated inspection or replacement record. Two replaced tyres do not "
       "establish the other two.",
       ["work_items[tyres]", "findings[tyres]"], ("immediate_expense", "included_work", "maintenance"),
       demo_hint_en="Look at the replaced tyres together with the dated job record.",
       demo_hint_hi="बदले गए टायर और उनका तारीख़ वाला जॉब रिकॉर्ड साथ में देखें।"),
    _i("R08", "vehicle", "Warranty available", "वारंटी उपलब्ध",
       "Verify issuer, coverage, validity and limits. Merge duplicates with R36.",
       ["coverages"], ("coverage",)),
    _i("R09", "prior_owner", "Doctor", "डॉक्टर", "Exclude occupation from ranking and pitch.", [],
       excluded=True),
    _i("R10", "prior_owner", "Retired army", "सेवानिवृत्त सेना", "Exclude occupation from ranking and pitch.", [],
       excluded=True),
    _i("R11", "prior_owner", "Gender example", "लिंग उदाहरण",
       "Exclude from processing for sales use. Gender is not an occupation.", [], excluded=True),
    _i("R12", "prior_owner", "Other background", "अन्य पृष्ठभूमि",
       "Exclude personal labels. Documented usage (e.g. former demo car) is supported separately (S05).",
       [], excluded=True),
    _i("R13", "prior_owner", "Single owner", "पहला मालिक",
       "Confirmed owner count equal to one. No inference about care.",
       ["owner_count", "owner_count_doc_ref"], ("ownership_history",)),
    _i("R14", "prior_owner", "Third owner", "तीसरा मालिक",
       "Confirmed count equal to three. Other counts are preserved as their actual value.",
       ["owner_count", "owner_count_doc_ref"], ("ownership_history",)),
    _i("R15", "fitment", "Touchscreen", "टचस्क्रीन", "Installed unit and operation evidence.",
       ["equipment[touchscreen]"], ("connectivity", "convenience", "commute"),
       demo_hint_en="Switch on the screen and open the main menu.",
       demo_hint_hi="स्क्रीन चालू करके मेन मेन्यू खोलकर देखें।"),
    _i("R16", "fitment", "Additional sound system", "अतिरिक्त साउंड सिस्टम",
       "Verify added equipment and inclusion in sale.", ["equipment[sound_system]"], ("comfort", "commute")),
    _i("R17", "fitment", "Bluetooth", "ब्लूटूथ", "Confirmed capability or pairing test.",
       ["equipment[bluetooth]"], ("connectivity", "commute"),
       demo_hint_en="Pair the customer's phone and play a short track.",
       demo_hint_hi="ग्राहक का फ़ोन जोड़कर एक छोटा गाना चलाकर देखें।"),
    _i("R18", "fitment", "Android Auto and Apple CarPlay", "एंड्रॉइड ऑटो और ऐपल कारप्ले",
       "Verify each independently. Mention only supported capabilities.",
       ["equipment[android_auto]", "equipment[apple_carplay]"], ("connectivity", "commute"),
       demo_hint_en="Connect the customer's phone and open navigation on the car screen.",
       demo_hint_hi="ग्राहक का फ़ोन जोड़कर कार की स्क्रीन पर नेविगेशन खोलें।"),
    _i("R19", "fitment", "360° camera", "360° कैमरा", "Confirm actual system, separate from a single reversing camera.",
       ["equipment[camera_360]"], ("parking_aid",)),
    _i("R20", "fitment", "Rear camera and front sensors", "रियर कैमरा और फ़्रंट सेंसर",
       "Store and evaluate each individually.", ["equipment[rear_camera]", "equipment[front_sensors]"],
       ("parking_aid",),
       demo_hint_en="Select reverse with the engine on and watch the camera view together.",
       demo_hint_hi="इंजन चालू करके रिवर्स लगाएँ और कैमरा व्यू साथ में देखें।"),
    _i("R21", "fitment", "Dashcam", "डैशकैम", "Confirm it remains with the car. Never expose previous recordings.",
       ["equipment[dashcam]"], ("convenience",)),
    _i("R22", "fitment", "Factory CNG", "फ़ैक्टरी सीएनजी", "Require factory provenance. Check cylinder records separately.",
       ["fuel", "cng_origin", "documents[cng_cylinder_test]"], ("fuel_type_match", "commute"),
       demo_hint_en="Open the boot and look at the factory CNG installation and its label.",
       demo_hint_hi="डिक्की खोलकर फ़ैक्टरी सीएनजी किट और उसका लेबल देखें।"),
    _i("R23", "fitment", "Retrofitted CNG", "बाद में लगी सीएनजी",
       "Require retrofit evidence. Keep registration and verification status visible. Conflict with R22 "
       "requires review.",
       ["fuel", "cng_origin", "documents[cng_retrofit_certificate]", "documents[cng_rc_endorsement]"],
       ("fuel_type_match",)),
    _i("R24", "premium", "Alloys", "अलॉय व्हील", "Verify wheel type. No performance promise.",
       ["equipment[alloys]"], ("style",)),
    _i("R25", "premium", "Leather seats", "लेदर सीटें", "Verify material. Distinguish covers and upholstery.",
       ["equipment[leather_upholstery]", "equipment[seat_covers]"], ("comfort", "style")),
    _i("R26", "premium", "Sunroof", "सनरूफ़", "Verify presence, origin and operation separately.",
       ["equipment[sunroof]"], ("comfort", "style")),
    _i("R27", "premium", "Headlamp upgrade", "हेडलैम्प अपग्रेड", "Require evidence of change from original equipment.",
       ["equipment[headlamp_upgrade]"], ("style",)),
    _i("R28", "premium", "DRL upgrade", "डीआरएल अपग्रेड", "Distinguish added or upgraded lights from standard equipment.",
       ["equipment[drl_upgrade]"], ("style",)),
    _i("R29", "premium", "Distinctive registration", "ख़ास रजिस्ट्रेशन नंबर",
       "Only if approved for display. Mask plate and avoid transfer or value promises.",
       ["registration"], ("style",)),
    _i("R30", "premium", "Limited-edition colour", "लिमिटेड एडिशन रंग",
       "Verify origin against the exact model-year record.", ["colour_edition", "colour_edition_doc_ref"], ("style",)),
    _i("R31", "premium", "Aftermarket paint", "बाद में हुआ पेंट",
       "Record actual repaint facts. Never infer the reason or conceal repairs.", ["paint"],
       ("condition_transparency",)),
    _i("R32", "true_value", "Certified", "सर्टिफ़ाइड", "Vehicle-specific active certification.",
       ["certification"], ("certification",)),
    _i("R33", "true_value", "Inspected OK", "जाँच में ठीक",
       "Display recorded result and date. Separate certification and warranty.", ["inspections"],
       ("certification", "condition_transparency")),
    _i("R34", "true_value", "Refurbished", "रिफ़र्बिश्ड",
       "Map completed dated work by component. Pending work remains separate.", ["work_items"],
       ("included_work", "immediate_expense", "maintenance")),
    _i("R35", "true_value", "Fully serviced", "पूरी सर्विस",
       "Require a documented completed scope. A cosmetic repair is insufficient.", ["work_items[serviced]"],
       ("maintenance", "immediate_expense", "included_work")),
    _i("R36", "true_value", "True Value warranty", "ट्रू वैल्यू वारंटी",
       "Validate terms, time and distance limits for this car. Combine identical coverage with R08.",
       ["coverages"], ("coverage",)),
    _i("R37", "unique", "Safety equipment", "सुरक्षा उपकरण",
       "Verify equipment on the unit. Do not guarantee protection or infer crash history.",
       ["equipment[airbags|abs_ebd|isofix|esp|hill_hold]"], ("safety_equipment", "family_space")),
    _i("R38", "unique", "Convenience equipment", "सुविधा उपकरण",
       "Verify features such as rear vents or armrest. Connect them to actual usage.",
       ["equipment[rear_ac_vents|rear_armrest|split_rear_seat|cruise_control|keyless_entry|auto_climate]"],
       ("convenience", "rear_comfort", "family_space", "luggage")),
    _i("R39", "unique", "Legacy distinction", "मॉडल-वर्ष की ख़ासियत",
       "Require model-year evidence for a specific distinction. No rarity or resale claims.",
       ["model_year_distinction", "model_year_distinction_doc_ref"], ("style",)),
    _i("R40", "unique", "Hybrid variant", "हाइब्रिड वेरिएंट", "Verify exact powertrain. Track AWD and 4×4 separately.",
       ["powertrain", "drivetrain"], ("drivetrain", "commute")),
    # Supplementary fields (separate; never counted toward the official total)
    _i("S01", "supplementary", "AC condition", "एसी की हालत", "Dated AC function check.",
       ["supplementary.ac_condition"], ("comfort", "commute"), supplementary=True),
    _i("S02", "supplementary", "Accessories", "एक्सेसरीज़", "Listed accessories included in sale.",
       ["supplementary.accessories"], ("convenience",), supplementary=True),
    _i("S03", "supplementary", "Styling kit", "स्टाइलिंग किट", "Verified styling kit.",
       ["supplementary.styling_kit"], ("style",), supplementary=True),
    _i("S04", "supplementary", "Dated service entry", "तारीख़ वाली सर्विस एंट्री",
       "Each documented service entry supports only itself.", ["service_entries"],
       ("service_record", "maintenance"), supplementary=True,
       demo_hint_en="Open the service record for this entry together.",
       demo_hint_hi="इस सर्विस का रिकॉर्ड साथ में खोलकर देखें।"),
    _i("S05", "supplementary", "Documented previous usage", "दर्ज पिछला उपयोग",
       "Name previous usage (e.g. demonstration car) only when documented.",
       ["previous_usage", "previous_usage_doc_ref"], supplementary=True),
    _i("S06", "supplementary", "Recorded inspection observation", "दर्ज जाँच अवलोकन",
       "A dated observation of a specific component, scoped to what was inspected.", ["findings[ok]"],
       ("condition_transparency",), supplementary=True,
       demo_hint_en="Look at the inspected area together with the dated note and photos.",
       demo_hint_hi="जाँचे गए हिस्से को तारीख़ वाले नोट और फ़ोटो के साथ देखें।"),
)

BY_ID = {c.id: c for c in CATALOGUE}
OFFICIAL_EXAMPLE_COUNT = sum(1 for c in CATALOGUE if not c.supplementary)
assert OFFICIAL_EXAMPLE_COUNT == 40, "catalogue must contain exactly the 40 numbered training examples"
