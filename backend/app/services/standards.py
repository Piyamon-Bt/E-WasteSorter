"""Shared severity standard (0–4) used by the AI, the user and the price rules.

The same anchor texts are sent to the AI, shown to the user (GET /api/standards) and used to
explain grades, so a "2" means the same thing to everyone. Everything here is plain data and rules.
"""

from ..schemas.standards import (
    CheckLevelScale,
    ScriptOption,
    ScriptQuestion,
    GradeResult,
    Measure,
    MeasureBand,
    PartScale,
    StandardsResponse,
)

LEVEL_NAMES = ["None", "Minor", "Moderate", "Major", "Severe"]

# ---- Physical damage: one 0–4 scale per part category ----

PART_SCALES: list[PartScale] = [
    PartScale(id="screen", label="Screen / display glass", core=True, anchors=[
        "No marks on the screen.",
        "Light scratches visible only at an angle; nothing in the viewing area when the screen is on.",
        "Deep scratches or a small chip/crack at the edge, outside the main viewing area.",
        "Cracks across the viewing area, but the screen is still readable.",
        "Shattered glass, missing pieces, or the image is hard to read (lines, black areas, leaking).",
    ]),
    PartScale(id="back", label="Back panel", anchors=[
        "No marks.",
        "Light scuffs or fine scratches.",
        "Deep scratches, small dents, or a small crack in a corner.",
        "Crack across the panel or a large dent.",
        "Shattered or missing pieces, or the panel is lifting.",
    ]),
    PartScale(id="frame", label="Frame, edges and corners", anchors=[
        "No marks.",
        "Small scuffs or paint wear on edges.",
        "Visible dents or chips on one or two corners.",
        "Bent frame or several deep dents.",
        "Frame visibly deformed or split; the body no longer closes evenly.",
    ]),
    PartScale(id="camera_lens", label="Camera lens and cover", core=True, anchors=[
        "Lens covers clean and intact.",
        "Fine marks on a lens cover that do not reach the centre.",
        "Scratch or chip near the centre of a lens cover.",
        "Cracked lens cover.",
        "Lens cover missing or broken through.",
    ]),
    PartScale(id="ports_buttons", label="Ports and buttons", anchors=[
        "Ports and buttons look intact.",
        "Light wear or dirt around a port or button.",
        "Visibly worn, loose-looking or slightly bent port or button.",
        "Damaged or blocked port, or a sunken/missing-looking button.",
        "Port broken open or button missing.",
    ]),
    PartScale(id="keyboard", label="Keyboard and touchpad", core=True, anchors=[
        "No visible wear.",
        "Shiny or slightly worn keycaps.",
        "Worn-off key labels or a scratched touchpad.",
        "Missing, lifted or cracked keycaps, or a cracked touchpad surface.",
        "Several keys missing or the keyboard deck is broken.",
    ]),
    PartScale(id="hinge", label="Hinge", core=True, anchors=[
        "Hinge area intact.",
        "Light wear on the hinge cover.",
        "Visible gap or crack in the hinge cover.",
        "Hinge cover broken, or the lid looks misaligned.",
        "Hinge broken; the lid is detached or cannot be held up.",
    ]),
    PartScale(id="lid_body", label="Lid, base and body", anchors=[
        "No marks.",
        "Light scuffs or fine scratches.",
        "Dents, deep scratches or a small crack.",
        "Large crack, deformation or a corner broken off.",
        "Body split open or parts missing.",
    ]),
    PartScale(id="other", label="Other", anchors=[
        "No visible issue.",
        "Cosmetic only, barely noticeable.",
        "Clearly visible damage that does not look like it affects use.",
        "Damage that probably affects use.",
        "Part broken or missing.",
    ]),
]
PART_IDS = [p.id for p in PART_SCALES]

# ---- Functional checks: one 0–4 scale per check, plus optional standard measurements ----

# Step-by-step paths per platform, shown as numbered steps. Menu names follow current OS versions
# (iOS 17+, macOS 13+, Windows 10/11); older versions may name a menu slightly differently.
BATTERY_HOW_TO = {
    "iPhone": ["Open Settings", "Tap Battery", "Tap Battery Health & Charging", "Read Maximum Capacity (%)"],
    "Samsung": ["Open the Samsung Members app", "Tap Support", "Tap Phone diagnostics", "Tap Battery status",
                "Read the capacity or health shown"],
    "Other Android": ["Open Settings", "Tap Battery (or Device care → Battery)",
                      "Look for Battery health. Many phones do not show it: leave the box empty"],
    "MacBook": ["Click the Apple menu (top left)", "Open System Settings", "Click Battery",
                "Click the ⓘ next to Battery Health", "Read Maximum Capacity (%)"],
    "Windows": ["Press Start, type cmd, open Command Prompt", "Type powercfg /batteryreport and press Enter",
                "Open the battery-report.html file it names (in your user folder)",
                "Under Installed batteries: Full charge capacity ÷ Design capacity × 100"],
}
CYCLE_HOW_TO = {
    "MacBook": ["Click the Apple menu (top left)", "Open System Settings", "Click General, then About",
                "Scroll down and click System Report…", "In the left list, click Power",
                "Under Health Information, read Cycle Count"],
    "Windows": ["Press Start, type cmd, open Command Prompt", "Type powercfg /batteryreport and press Enter",
                "Open the battery-report.html file it names (in your user folder)",
                "Under Installed batteries, read Cycle count (some laptops leave it blank)"],
}
DEAD_PIXEL_HOW_TO = {
    "Any device": ["Set the screen to full brightness", "Open a full-screen pure white image",
                   "Then open a pure black one", "Count dots that stay black, white or coloured"],
}
DEAD_KEY_HOW_TO = {
    "Any device": ["Open Notes, Notepad or any text box", "Press every key once, row by row",
                   "Count keys that do not type or need extra force"],
}

BATTERY_HEALTH = Measure(
    id="battery_health_pct", label="Battery maximum capacity", unit="%", higher_is_better=True, how_to=BATTERY_HOW_TO,
    min_value=1, max_value=100,
    # Apple treats below 80% as a battery that needs service; shops use similar cut-offs.
    bands=[MeasureBand(at_least=85, level=0), MeasureBand(at_least=80, level=1), MeasureBand(at_least=70, level=2),
           MeasureBand(at_least=60, level=3), MeasureBand(at_least=0, level=4)],
)
CYCLE_COUNT = Measure(
    id="cycle_count", label="Battery cycle count", unit="cycles", higher_is_better=False, how_to=CYCLE_HOW_TO,
    min_value=0, max_value=5000, integer=True,
    bands=[MeasureBand(at_most=300, level=0), MeasureBand(at_most=600, level=1), MeasureBand(at_most=1000, level=2),
           MeasureBand(at_most=1500, level=3), MeasureBand(at_most=1e9, level=4)],
)
DEAD_PIXELS = Measure(
    id="dead_pixels", label="Dead or stuck pixels", unit="dots", higher_is_better=False, how_to=DEAD_PIXEL_HOW_TO,
    min_value=0, max_value=10000, integer=True,
    bands=[MeasureBand(at_most=0, level=0), MeasureBand(at_most=2, level=1), MeasureBand(at_most=5, level=2),
           MeasureBand(at_most=20, level=3), MeasureBand(at_most=1e9, level=4)],
)
DEAD_KEYS = Measure(
    id="dead_keys", label="Keys that do not work", unit="keys", higher_is_better=False, how_to=DEAD_KEY_HOW_TO,
    min_value=0, max_value=150, integer=True,
    bands=[MeasureBand(at_most=0, level=0), MeasureBand(at_most=1, level=2), MeasureBand(at_most=3, level=3),
           MeasureBand(at_most=1e9, level=4)],
)
MEASURES = {m.id: m for m in (BATTERY_HEALTH, CYCLE_COUNT, DEAD_PIXELS, DEAD_KEYS)}

CHECK_SCALES: list[CheckLevelScale] = [
    CheckLevelScale(check_id="power_on", core=True, anchors=[
        "Starts normally every time.",
        "Starts, but slowly or only on the second try.",
        "Starts only with the charger connected, or restarts by itself sometimes.",
        "Starts rarely, or shuts down soon after starting.",
        "Does not start at all.",
    ]),
    # From buyback practice: a device locked to an account (iCloud / Google / Samsung, Activation Lock) cannot be
    # resold, so shops pay only parts or scrap value. Level 4 therefore means grade D.
    CheckLevelScale(check_id="account_lock", core=True, anchors=[
        "Signed out of every account; Find My is off.",
        "Still signed in, but you know the password and can sign out.",
        "Signed in to an old account; you need to recover the password first.",
        "A work or school management profile is installed that you cannot remove.",
        "Locked to an account you cannot access, or reported lost or stolen.",
    ]),
    CheckLevelScale(check_id="charging", core=True, anchors=[
        "Charges normally.",
        "Charges, but noticeably slower than expected.",
        "Charges only at a certain cable angle or with some chargers.",
        "Charges very rarely or stops charging after a short time.",
        "Does not charge at all.",
    ]),
    CheckLevelScale(check_id="battery", core=True, measures=["battery_health_pct", "cycle_count"], anchors=[
        "Lasts as expected for its age.",
        "Lasts a bit shorter than when new.",
        "Needs charging more than once a day of normal use.",
        "Drains in a few hours or the percentage jumps.",
        "Dies immediately without the charger.",
    ]),
    CheckLevelScale(check_id="display", core=True, measures=["dead_pixels"], anchors=[
        "Clear image everywhere.",
        "A few stuck/dead dots or slight uneven brightness.",
        "Visible lines, spots or discoloured areas, but everything is readable.",
        "Large dead areas, heavy flicker or lines that hide content.",
        "No image.",
    ]),
    CheckLevelScale(check_id="touch", core=True, anchors=[
        "Responds everywhere.",
        "Occasionally misses a tap.",
        "One area does not respond reliably.",
        "Large areas do not respond, or ghost touches happen.",
        "No touch response.",
    ]),
    CheckLevelScale(check_id="keyboard", core=True, measures=["dead_keys"], anchors=[
        "All keys work.",
        "A key feels sticky but works.",
        "One key does not work.",
        "Two or three keys do not work.",
        "Many keys or the whole keyboard do not work.",
    ]),
    CheckLevelScale(check_id="touchpad", anchors=[
        "Pointer and clicks work.",
        "Click feels stiff or occasionally misses.",
        "Clicking or gestures fail often.",
        "Pointer jumps or barely responds.",
        "No response.",
    ]),
    CheckLevelScale(check_id="sound", anchors=[
        "Clear sound.",
        "Slightly quieter than expected.",
        "Crackling or distorted at higher volume.",
        "Very quiet or distorted at any volume.",
        "No sound.",
    ]),
    CheckLevelScale(check_id="microphone_camera", core=True, anchors=[
        "Picture and sound record clearly with every camera.",
        "Slight blur or noise in some conditions.",
        "One camera is blurry or has spots, or the microphone is faint.",
        "One camera or the microphone does not work.",
        "No camera or microphone works.",
    ]),
    # Shop practice (no manufacturer source): dark spots that stay in the same place on a plain white
    # photo are dust or fungus inside the camera, which cleaning the outside does not remove.
    CheckLevelScale(check_id="camera_spots", anchors=[
        "No spots: the photo of a white wall is evenly white.",
        "One faint spot you only see when you look for it.",
        "A few dark spots or a hazy patch that stay in the same place in every photo.",
        "Many spots or a large hazy area that shows in normal photos.",
        "Spots or haze cover most of the picture.",
    ]),
    CheckLevelScale(check_id="ports", anchors=[
        "Every port works.",
        "A port is loose but works.",
        "A port works only at a certain angle.",
        "One port does not work.",
        "Several ports do not work.",
    ]),
]
CHECK_SCALE = {s.check_id: s for s in CHECK_SCALES}


def _q(question: str, *options: tuple[str, int]) -> ScriptQuestion:
    return ScriptQuestion(question=question, options=[ScriptOption(text=t, level=lvl) for t, lvl in options])


def _ctx(question: str, *options: tuple[str, str | None]) -> ScriptQuestion:
    """A context question: answers add details and possible causes, never a level."""
    return ScriptQuestion(question=question, role="context",
                          options=[ScriptOption(text=t, level=0, cause=cause) for t, cause in options])


# Scripted chat per check: 2–3 short questions, every answer mapped to the shared 0–4 scale.
# The first question is the one asked after a Pass (looking for small flaws); all are asked otherwise.
CHAT_SCRIPTS: dict[str, list[ScriptQuestion]] = {
    "power_on": [
        _q("How does it start when you press the power button?", ("Every time, normally", 0), ("Slowly or on the second try", 1),
           ("Only with the charger connected", 2), ("Rarely, or it shuts down soon after", 3), ("It does not start", 4)),
        _ctx("Did this start after a drop or contact with liquid?", ("No", None), ("After a drop", "Impact damage from the drop"),
             ("After liquid", "Liquid damage"), ("Not sure", None)),
    ],
    "account_lock": [
        _q("Which account is the device signed in to?", ("None, it is signed out", 0), ("Mine, and I know the password", 1),
           ("An old account of mine, password forgotten", 2), ("A work or school account", 3), ("Someone else's, or I don't know", 4)),
        _q("Is Find My (iPhone/Mac) or Find My Device (Android) turned on?", ("No, it's off", 0), ("Yes, but I can turn it off", 1),
           ("Yes, and I can't turn it off", 4), ("Not sure", 2)),
    ],
    "charging": [
        _q("What happens when you connect the charger?", ("Charges normally", 0), ("Charges, but slowly", 1),
           ("Only at a certain cable angle", 2), ("Starts, then stops", 3), ("Nothing happens", 4)),
        _ctx("Is the charging port loose, dirty or damaged?", ("Looks fine", None),
             ("A bit dirty or loose", "Dirt in the charging port (a careful clean may help)"),
             ("Visibly loose or bent", "Worn or damaged charging port"), ("Not sure", None)),
    ],
    "battery": [
        _q("How long does a full charge last with normal use?", ("A full day or more", 0), ("Most of the day", 1),
           ("Half a day", 2), ("A few hours", 3), ("It dies without the charger", 4)),
        _q("Does the percentage jump, or does it shut down with charge left?", ("Never", 0), ("Rarely", 1),
           ("Sometimes", 2), ("Often", 3)),
    ],
    "display": [
        _q("What do you see on the screen?", ("A clear image everywhere", 0), ("A few dots or slightly uneven brightness", 1),
           ("Lines or spots, but readable", 2), ("Large dead areas or heavy flicker", 3), ("No image", 4)),
        # Where it is does not say how bad it is (a few dots can be anywhere), so this never sets the level.
        _ctx("Where is the problem?", ("Nowhere", None), ("At an edge or corner", None), ("In the middle", None),
             ("Across the whole screen", None)),
    ],
    "touch": [
        _q("How does the touchscreen respond?", ("Everywhere, every time", 0), ("Sometimes misses a tap", 1),
           ("One area doesn't respond well", 2), ("Large areas don't respond, or it taps by itself", 3), ("No response", 4)),
    ],
    "keyboard": [
        _q("How do the keys work?", ("All keys work", 0), ("A key feels sticky but works", 1), ("One key doesn't work", 2),
           ("Two or three keys don't work", 3), ("Many keys or the whole keyboard fail", 4)),
        _ctx("Did liquid get on the keyboard?", ("No", None), ("Yes, a little", "Liquid under the keys"),
             ("Yes, a lot", "Liquid damage to the keyboard or board"), ("Not sure", None)),
    ],
    "touchpad": [
        _q("How does the touchpad respond?", ("Pointer and clicks work", 0), ("Click feels stiff or misses sometimes", 1),
           ("Clicks or gestures often fail", 2), ("The pointer jumps or barely moves", 3), ("No response", 4)),
    ],
    "sound": [
        _q("How does the sound from the speaker sound?", ("Clear", 0), ("A bit quieter than it should be", 1),
           ("Crackles when the volume is high", 2), ("Very quiet or distorted at any volume", 3), ("No sound", 4)),
        _ctx("Is it the same with headphones?", ("Headphones sound fine", "The speaker itself"),
             ("Headphones have the same problem", "Audio circuit or software, not the speaker"), ("No headphones to test", None)),
    ],
    "microphone_camera": [
        _q("How do photos and videos look?", ("Sharp with every camera", 0), ("Slightly soft in low light", 1),
           ("One camera is blurry or has spots", 2), ("One camera doesn't open", 3), ("No camera works", 4)),
        _q("How does your voice sound in a recording?", ("Clear", 0), ("Faint", 2), ("No sound recorded", 3)),
    ],
    "camera_spots": [
        _q("What does a photo of a plain white wall look like with the back camera?", ("Evenly white", 0),
           ("One faint spot", 1), ("A few dark spots or a hazy patch", 2), ("Many spots or a large hazy area", 3),
           ("Spots or haze over most of it", 4)),
        _ctx("Do the spots stay after you wipe the lens with a soft cloth?", ("They are gone", None),
             ("They stay in the same place", "Dust or fungus inside the camera"), ("Not tried", None)),
    ],
    "ports": [
        _q("How do the ports work?", ("All work", 0), ("One is loose but works", 1), ("One works only at an angle", 2),
           ("One doesn't work", 3), ("Several don't work", 4)),
    ],
}


def level_from_measure(measure_id: str, value: float) -> int | None:
    m = MEASURES.get(measure_id)
    if m is None:
        return None
    for band in m.bands:
        if band.at_least is not None and value >= band.at_least:
            return band.level
        if band.at_most is not None and value <= band.at_most:
            return band.level
    return None


def part_scale(part_id: str | None) -> PartScale:
    return next((p for p in PART_SCALES if p.id == part_id), PART_SCALES[-1])


def anchor_text(part_id: str | None, level: int | None) -> str:
    if level is None:
        return "Not rated."
    return part_scale(part_id).anchors[level]


# ---- Device grade: the most severe issue sets the grade, as most buyback shops do ----

GRADE_MEANING = {
    "A": "Every issue is at level 1 or below.",
    "B": "At least one level-2 issue, but the screen and core functions are at level 1 or below.",
    "C": "A level-3 issue, or a level-2 issue on the screen or a core function.",
    "D": "A level-4 issue, or the device does not power on.",
}


def grade(items: list[tuple[str, int, bool]], power_failed: bool, provisional_reasons: list[str]) -> GradeResult:
    """items: (label, level, is_core). Returns the grade with the issue that decided it."""
    def worst(pred):
        hits = [(label, lvl) for label, lvl, core in items if pred(lvl, core)]
        return max(hits, key=lambda h: h[1]) if hits else None

    if power_failed:
        g, why = "D", ["The device does not power on."]
    elif hit := worst(lambda lvl, core: lvl >= 4):
        g, why = "D", [f"{hit[0]} is at level 4 ({LEVEL_NAMES[4]})."]
    elif hit := worst(lambda lvl, core: lvl >= 3 or (core and lvl >= 2)):
        g, why = "C", [f"{hit[0]} is at level {hit[1]} ({LEVEL_NAMES[hit[1]]})" + (", and it is an important part, so it counts more." if hit[1] == 2 else ".")]
    elif hit := worst(lambda lvl, core: lvl >= 2):
        g, why = "B", [f"{hit[0]} is at level 2 ({LEVEL_NAMES[2]})."]
    else:
        g, why = "A", ["Every recorded issue is at level 1 or below."]
    return GradeResult(grade=g, meaning=GRADE_MEANING[g], reasons=why, provisional=bool(provisional_reasons),
                       provisional_reasons=provisional_reasons)


def standards() -> StandardsResponse:
    return StandardsResponse(level_names=LEVEL_NAMES, parts=PART_SCALES, checks=CHECK_SCALES,
                             measures=list(MEASURES.values()), grades=GRADE_MEANING)
