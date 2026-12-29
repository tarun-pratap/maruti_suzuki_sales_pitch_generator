"""Bilingual vocabulary used to build canonical statements. Written by hand, not generated."""

from __future__ import annotations

COMPONENTS: dict[str, tuple[str, str]] = {
    "tyres": ("tyres", "टायर"),
    "front_bumper": ("front bumper", "सामने का बंपर"),
    "rear_bumper": ("rear bumper", "पीछे का बंपर"),
    "rear_door": ("rear door", "पीछे का दरवाज़ा"),
    "rear_door_left": ("rear left door", "पीछे का बायाँ दरवाज़ा"),
    "underbody_guard": ("underbody guard", "अंडरबॉडी गार्ड"),
    "underbody": ("underbody", "अंडरबॉडी"),
    "structural_rails": ("structural rails", "स्ट्रक्चरल रेल"),
    "battery": ("battery", "बैटरी"),
    "seat_driver": ("driver seat", "ड्राइवर सीट"),
    "seat_rear": ("rear seats", "पीछे की सीटें"),
    "seats_third_row": ("third-row seats", "तीसरी पंक्ति की सीटें"),
    "wheel_front_left": ("front left wheel", "आगे का बायाँ व्हील"),
    "alloy_wheel": ("alloy wheel", "अलॉय व्हील"),
    "panel_front_right_door": ("front right door panel", "आगे के दाएँ दरवाज़े का पैनल"),
    "brakes": ("brakes", "ब्रेक"),
    "clutch": ("clutch", "क्लच"),
    "engine": ("engine", "इंजन"),
    "cabin": ("cabin", "केबिन"),
    "exterior": ("exterior", "बाहरी हिस्सा"),
    "boot": ("boot", "डिक्की"),
    "upholstery": ("upholstery", "सीट कवर/अपहोल्स्ट्री"),
    "service": ("service", "सर्विस"),
}

FEATURES: dict[str, tuple[str, str]] = {
    "touchscreen": ("touchscreen", "टचस्क्रीन"),
    "sound_system": ("added sound system", "अतिरिक्त साउंड सिस्टम"),
    "bluetooth": ("Bluetooth", "ब्लूटूथ"),
    "android_auto": ("Android Auto", "एंड्रॉइड ऑटो"),
    "apple_carplay": ("Apple CarPlay", "ऐपल कारप्ले"),
    "camera_360": ("360° camera", "360° कैमरा"),
    "rear_camera": ("rear parking camera", "रियर पार्किंग कैमरा"),
    "front_sensors": ("front parking sensors", "फ़्रंट पार्किंग सेंसर"),
    "rear_sensors": ("rear parking sensors", "रियर पार्किंग सेंसर"),
    "dashcam": ("dashcam", "डैशकैम"),
    "alloys": ("alloy wheels", "अलॉय व्हील"),
    "leather_upholstery": ("leather upholstery", "लेदर अपहोल्स्ट्री"),
    "seat_covers": ("seat covers", "सीट कवर"),
    "sunroof": ("sunroof", "सनरूफ़"),
    "headlamp_upgrade": ("upgraded headlamps", "अपग्रेड हेडलैम्प"),
    "drl_upgrade": ("added daytime running lights", "जोड़ी गई डीआरएल लाइटें"),
    "airbags": ("airbags", "एयरबैग"),
    "abs_ebd": ("ABS with EBD", "एबीएस और ईबीडी"),
    "isofix": ("ISOFIX child-seat mounts", "आइसोफ़िक्स चाइल्ड-सीट माउंट"),
    "esp": ("electronic stability programme", "इलेक्ट्रॉनिक स्टेबिलिटी प्रोग्राम"),
    "hill_hold": ("hill-hold assist", "हिल-होल्ड असिस्ट"),
    "rear_ac_vents": ("rear AC vents", "पीछे के एसी वेंट"),
    "rear_armrest": ("rear armrest", "पीछे का आर्मरेस्ट"),
    "split_rear_seat": ("split-folding rear seat", "मुड़ने वाली पिछली सीट"),
    "cruise_control": ("cruise control", "क्रूज़ कंट्रोल"),
    "keyless_entry": ("keyless entry", "कीलेस एंट्री"),
    "auto_climate": ("automatic climate control", "ऑटोमैटिक क्लाइमेट कंट्रोल"),
    "third_row_seats": ("third-row seats", "तीसरी पंक्ति की सीटें"),
}

FEATURE_ITEM: dict[str, str] = {
    "touchscreen": "R15", "sound_system": "R16", "bluetooth": "R17", "android_auto": "R18",
    "apple_carplay": "R18", "camera_360": "R19", "rear_camera": "R20", "front_sensors": "R20",
    "rear_sensors": "R20", "dashcam": "R21", "alloys": "R24", "leather_upholstery": "R25",
    "seat_covers": "R25", "sunroof": "R26", "headlamp_upgrade": "R27", "drl_upgrade": "R28",
    "airbags": "R37", "abs_ebd": "R37", "isofix": "R37", "esp": "R37", "hill_hold": "R37",
    "rear_ac_vents": "R38", "rear_armrest": "R38", "split_rear_seat": "R38", "cruise_control": "R38",
    "keyless_entry": "R38", "auto_climate": "R38", "third_row_seats": "R38",
}

FEATURE_TAGS: dict[str, tuple[str, ...]] = {
    "touchscreen": ("connectivity", "convenience"),
    "sound_system": ("comfort",),
    "bluetooth": ("connectivity", "commute"),
    "android_auto": ("connectivity", "commute"),
    "apple_carplay": ("connectivity", "commute"),
    "camera_360": ("parking_aid",),
    "rear_camera": ("parking_aid",),
    "front_sensors": ("parking_aid",),
    "rear_sensors": ("parking_aid",),
    "dashcam": ("convenience", "commute"),
    "alloys": ("style",),
    "leather_upholstery": ("comfort", "style"),
    "seat_covers": ("comfort",),
    "sunroof": ("comfort", "style"),
    "headlamp_upgrade": ("style",),
    "drl_upgrade": ("style",),
    "airbags": ("safety_equipment", "family_space"),
    "abs_ebd": ("safety_equipment",),
    "isofix": ("safety_equipment", "family_space"),
    "esp": ("safety_equipment",),
    "hill_hold": ("safety_equipment", "convenience"),
    "rear_ac_vents": ("rear_comfort", "family_space"),
    "rear_armrest": ("rear_comfort", "family_space"),
    "split_rear_seat": ("luggage", "family_space", "convenience"),
    "cruise_control": ("convenience", "commute"),
    "keyless_entry": ("convenience",),
    "auto_climate": ("comfort", "commute"),
    "third_row_seats": ("family_space", "rear_comfort"),
}

FEATURE_DEMO: dict[str, tuple[str, str]] = {
    "rear_camera": ("Select reverse with the engine on and watch the camera view together.",
                    "इंजन चालू करके रिवर्स लगाएँ और कैमरा व्यू साथ में देखें।"),
    "bluetooth": ("Pair the customer's phone and play a short track.",
                  "ग्राहक का फ़ोन जोड़कर एक छोटा गाना चलाकर देखें।"),
    "android_auto": ("Connect the customer's phone and open navigation on the car screen.",
                     "ग्राहक का फ़ोन जोड़कर कार की स्क्रीन पर नेविगेशन खोलें।"),
    "apple_carplay": ("Connect the customer's phone and open navigation on the car screen.",
                      "ग्राहक का फ़ोन जोड़कर कार की स्क्रीन पर नेविगेशन खोलें।"),
    "split_rear_seat": ("Fold one part of the rear seat and load the weekend bags.",
                        "पिछली सीट का एक हिस्सा मोड़कर सामान रखकर देखें।"),
    "rear_ac_vents": ("Sit in the rear seat and feel the airflow from the rear vents.",
                      "पीछे बैठकर पिछले वेंट से आती हवा महसूस करें।"),
    "third_row_seats": ("Set the middle row and try the third row together.",
                        "बीच की सीट ठीक करके तीसरी पंक्ति में बैठकर देखें।"),
    "touchscreen": ("Switch on the screen and open the main menu.",
                    "स्क्रीन चालू करके मेन मेन्यू खोलकर देखें।"),
    "front_sensors": ("Move slowly towards a marker and listen to the sensor alert.",
                      "धीरे-धीरे आगे बढ़कर सेंसर की आवाज़ सुनें।"),
}

POSITIONS: dict[str, tuple[str, str]] = {
    "front_left": ("front left", "आगे बायाँ"),
    "front_right": ("front right", "आगे दायाँ"),
    "rear_left": ("rear left", "पीछे बायाँ"),
    "rear_right": ("rear right", "पीछे दायाँ"),
    "spare": ("spare", "स्पेयर"),
}


def positions_phrase(positions: list[str], noun_en: str = "tyres", noun_hi: str = "टायर") -> tuple[str, str]:
    """Exact scope phrase. Never generalises beyond the listed positions."""
    ps = sorted(set(positions))
    if ps == ["front_left", "front_right"]:
        return f"both front {noun_en}", f"आगे के दोनों {noun_hi}"
    if ps == ["rear_left", "rear_right"]:
        return f"both rear {noun_en}", f"पीछे के दोनों {noun_hi}"
    if ps == sorted(["front_left", "front_right", "rear_left", "rear_right"]):
        return f"all four road {noun_en}", f"चारों {noun_hi}"
    if len(ps) == 1:
        en, hi = POSITIONS.get(ps[0], (ps[0].replace("_", " "), ps[0]))
        return f"the {en} {noun_en.removesuffix('s')}", f"{hi} {noun_hi}"
    en = ", ".join(POSITIONS.get(p, (p, p))[0] for p in ps)
    hi = ", ".join(POSITIONS.get(p, (p, p))[1] for p in ps)
    return f"{noun_en} at {en}", f"{hi} के {noun_hi}"


def component(name: str) -> tuple[str, str]:
    return COMPONENTS.get(name, (name.replace("_", " "), name.replace("_", " ")))


def feature(name: str) -> tuple[str, str]:
    return FEATURES.get(name, (name.replace("_", " "), name.replace("_", " ")))
