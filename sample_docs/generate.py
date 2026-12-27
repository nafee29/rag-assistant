"""Write the look-alike documents that make the search test hard.

Eight robot manuals, six country supplements and fourteen service bulletins say nearly the
same things with different numbers, as real company documents do. The output never changes
unless this file does.

Run from the backend folder, then rebuild the PDFs:
    uv run python ../sample_docs/generate.py && uv run python ../sample_docs/build.py
"""

import random
from pathlib import Path

SRC = Path(__file__).parent / "src"

# model: payload kg, reach mm, weight kg, repeatability mm, speed m/s, power kW, noise dB, rating
MODELS = {
    "LR-210": (6, 910, 48, 0.03, 1.8, 0.9, 58, "IP54"),
    "LR-215": (8, 1020, 55, 0.03, 1.7, 1.1, 59, "IP54"),
    "LR-250": (12, 1300, 96, 0.04, 2.1, 1.8, 62, "IP65"),
    "LR-310": (20, 1650, 240, 0.05, 2.4, 3.2, 66, "IP65"),
    "LR-315": (25, 1810, 265, 0.05, 2.3, 3.6, 67, "IP65"),
    "LR-350": (45, 2050, 410, 0.06, 2.2, 5.5, 70, "IP67"),
    "LR-420": (80, 2400, 690, 0.08, 1.9, 8.0, 73, "IP67"),
    "LR-425": (110, 2650, 780, 0.08, 1.8, 9.4, 74, "IP67"),
}
FAULTS = [
    ("Gripper pressure too low", "Check the air supply and replace the seal on the gripper valve"),
    ("Joint 2 motor over temperature", "Let the arm cool for 30 minutes and clean the fan filter"),
    ("Joint 4 encoder signal lost", "Reseat the encoder cable at the elbow connector"),
    ("Emergency stop circuit open", "Release every stop button and press reset on the cabinet"),
    ("Brake release failed", "Do not move the arm; have the brake coil replaced"),
    ("Controller battery low", "Replace the battery with the cabinet switched on"),
    ("Collision detected", "Move the arm clear by hand guiding, then confirm on the pendant"),
    ("Tool centre point not calibrated", "Run the four-point calibration from the setup menu"),
    ("Safety scanner lens dirty", "Wipe the scanner window with a dry lint-free cloth"),
    ("Network connection to cell lost", "Check the switch port and restart the fieldbus module"),
    ("Drive supply voltage too high", "Measure the mains supply and fit the braking resistor"),
    ("Lubricant level low", "Refill the gearbox through the upper port"),
    ("Pendant not responding", "Unplug the pendant for 10 seconds and plug it in again"),
    ("Payload higher than configured", "Weigh the tool and part, then correct the load settings"),
    ("Program checksum mismatch", "Restore the program from the last backup"),
    ("Axis limit reached", "Jog the joint back inside its range at low speed"),
]
PARTS = {
    "Gripper seal kit": "GSK",
    "Cooling fan filter": "CFF",
    "Encoder cable": "ENC",
    "Controller battery": "BAT",
    "Brake coil": "BRK",
    "Teach pendant": "TPD",
    "Gearbox oil, 1 litre": "OIL",
    "Safety scanner window": "SSW",
    "Wrist flange": "WFL",
    "Main contactor": "MCT",
}
TASKS = [
    "Replace the cooling fan filter",
    "Change the gearbox oil",
    "Check the brake on every joint",
    "Tighten the base bolts",
    "Replace the controller battery",
    "Inspect the cable harness",
]
COUNTRIES = {
    "Germany": ("Berlin", "euros"),
    "Netherlands": ("Eindhoven", "euros"),
    "Spain": ("Valencia", "euros"),
    "Poland": ("Gdansk", "zloty"),
    "Ireland": ("Cork", "euros"),
    "Sweden": ("Malmo", "kronor"),
}
BULLETINS = [
    ("jerky movement at low speed", "a worn belt in joint 3", "replace the belt"),
    ("the arm drifting downwards when paused", "a weak brake spring", "fit the stronger spring"),
    ("a burning smell from the cabinet", "a loose terminal on the main contactor", "retighten it"),
    ("the pendant screen going dark", "a fault in the display cable", "replace the cable"),
    ("parts slipping out of the gripper", "hardened gripper pads", "fit the softer pads"),
    ("oil on the floor under the base", "a damaged base gasket", "replace the gasket"),
    ("false stops from the safety scanner", "reflections from polished floors", "update firmware"),
    ("a clicking noise when the wrist turns", "a cracked wrist bearing", "replace the bearing"),
    ("the arm losing its position after a power cut", "a memory fault", "update firmware"),
    ("slow start in cold rooms", "thick gearbox oil", "change to the winter grade oil"),
    ("the arm stopping short of its target", "a wrong gear ratio setting", "correct the setting"),
    ("water inside the wrist after cleaning", "a missing wrist seal", "fit the seal"),
    ("network drop-outs every few hours", "an address conflict", "update firmware"),
    ("fans running at full speed all the time", "a failed temperature sensor", "replace it"),
]


def table(head: str, rows: list[tuple]) -> str:
    columns = head.count("|") + 1
    lines = [f"| {head} |", "|" + "---|" * columns]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def write(name: str, title: str, effective: str, owner: str, sections: list[str]) -> None:
    front = f"---\ntitle: {title}\nversion: 1\neffective: {effective}\nowner: {owner}\n---\n"
    (SRC / f"{name}.md").write_text(front + "\n\n".join(sections) + "\n")


def manual(model: str, rng: random.Random) -> None:
    payload, reach, weight, repeat, speed, power, noise, rating = MODELS[model]
    series, number = model[3], model[3:]
    faults = rng.sample(FAULTS, len(FAULTS))
    hours = [rng.choice(range(1, 25)) * 500 for _ in TASKS]
    wait, torque = rng.randrange(3, 16), rng.randrange(45, 400, 5)
    sections = [
        "# Safety\n"
        "Only trained operators may enter the robot cell. After switching off, wait at least "
        f"{wait} minutes before opening the controller cabinet, because the capacitors stay "
        f"charged. In manual mode the arm moves no faster than {rng.randrange(150, 255, 5)} "
        "millimetres a second.",
        f"The safety fence must stand at least {reach + rng.randrange(300, 900, 50)} millimetres "
        "from the centre of the base. Never stand under a raised arm, even when it is paused.",
        "# Technical data\n"
        + table(
            "Property | Value",
            [
                ("Maximum payload", f"{payload} kg"),
                ("Reach", f"{reach} mm"),
                ("Weight without cabinet", f"{weight} kg"),
                ("Repeatability", f"{repeat} mm"),
                ("Maximum tool speed", f"{speed} m/s"),
                ("Power use at full load", f"{power} kW"),
                ("Noise level", f"{noise} dB"),
                ("Protection rating", rating),
                ("Storage temperature", f"-{rng.randrange(5, 30)} to {rng.randrange(50, 70)} C"),
            ],
        ),
        "# Installation\n"
        f"Bolt the base to a concrete floor at least {rng.randrange(120, 320, 10)} millimetres "
        f"thick. Tighten the base bolts to {torque} newton metres in a cross pattern. The floor "
        f"may slope by no more than {rng.randrange(2, 9)} millimetres per metre.",
        f"Leave {rng.randrange(20, 95, 5)} centimetres free behind the controller cabinet for "
        f"cooling air. The cable between arm and cabinet may be up to {rng.randrange(8, 40)} "
        "metres long. Connect the mains supply last.",
        "# First start\n"
        "Release the emergency stop, switch on the cabinet and wait for the green light. Move "
        "each joint by hand guiding to its zero mark. Run the warm-up program for "
        f"{rng.randrange(5, 40, 5)} minutes before the first production cycle, and for longer "
        "when the hall is below 10 degrees.",
        "# Error codes\nThe pendant shows the code and stores it in the event log.\n\n"
        + table(
            "Code | Meaning | What to do",
            [(f"E-{series}{i + 101}", *fault) for i, fault in enumerate(faults)],
        ),
        "# Maintenance\n"
        + table(
            "Task | Interval in operating hours",
            [(t, f"{h:,}") for t, h in zip(TASKS, hours, strict=True)],
        ),
        "Record every service in the log at the back of the cabinet door. Work on the brakes "
        "may only be done by Larkfield service staff.",
        "# Spare parts\n"
        + table(
            "Part | Order number",
            [(p, f"{number}-{c}-{rng.randrange(1000, 9999)}") for p, c in PARTS.items()],
        ),
        "# Moving and disposal\n"
        f"Lift the arm only at the two marked eyes, with slings rated for {weight * 2} kg or "
        f"more. Fold the arm into its transport position first. Return worn batteries and oil "
        f"to depot {rng.choice('ABCDEFGH')}{rng.randrange(10, 99)}.",
    ]
    write(f"manual-{model.lower()}", f"{model} Operator Manual", "2025-02-01", "Product", sections)


def supplement(country: str, rng: random.Random) -> None:
    city, money = COUNTRIES[country]
    sections = [
        f"# Who this covers\nThis supplement adds local rules for staff employed in {country}. "
        f"The local office is in {city}.",
        "# Pay\n"
        f"Salaries are paid on day {rng.randrange(20, 29)} of each month. The lunch allowance is "
        f"{rng.randrange(4, 48)} {money} for each day worked in the office. Overtime is paid at "
        f"{rng.randrange(125, 200, 5)} percent of the normal hourly rate.",
        "# Notice period\n"
        f"During probation, which lasts {rng.randrange(2, 7)} months, either side may end the "
        f"contract with {rng.randrange(1, 5)} weeks' notice. After probation the notice period "
        f"is {rng.randrange(5, 14)} weeks.",
        "# Travel to work\n"
        f"Larkfield refunds {rng.randrange(30, 100, 5)} percent of a public transport season "
        f"ticket. Cyclists can lease a bicycle for up to {rng.randrange(24, 60, 6)} months.",
        "# Local contacts\n"
        f"Questions about pay go to extension {rng.randrange(4000, 4999)}. The local works doctor "
        f"is on extension {rng.randrange(5000, 5999)}.",
        "# Office closing days\n"
        f"The {city} office is closed on public holidays and on {rng.randrange(2, 7)} extra days "
        "between Christmas and New Year, which do not count as annual leave.",
    ]
    write(
        f"supplement-{country.lower()}", f"Country Supplement {country}", "2025-01-01",
        "Human Resources", sections,
    )  # fmt: skip


def bulletin(number: int, rng: random.Random) -> None:
    symptom, cause, fix = BULLETINS[number - 1]
    model = rng.choice(list(MODELS))
    first = rng.randrange(1000, 8000)
    code = f"SB-{2024 + number // 8}-{number:02}"
    sections = [
        f"# Affected robots\nThis bulletin covers {model} robots with serial numbers "
        f"{first} to {first + rng.randrange(200, 900)}.",
        f"# Problem\nCustomers report {symptom}. The cause is {cause}.",
        f"# Solution\nService staff {fix}. The work takes about {rng.randrange(20, 180, 5)} "
        f"minutes. Robots with firmware {rng.randrange(3, 7)}.{rng.randrange(0, 10)}."
        f"{rng.randrange(0, 10)} or later already include the related software change.",
        f"# Cost\nThe repair is free until {rng.randrange(1, 28)} "
        f"{rng.choice(['March', 'June', 'September', 'November'])} 2026. Book the visit under "
        f"job code {rng.choice('KLMNPR')}{rng.randrange(100, 999)}.",
    ]
    write(code.lower(), f"Service Bulletin {code}", "2025-06-01", "Service", sections)


if __name__ == "__main__":
    # Each document has its own seed, so adding one does not change the others.
    for name in MODELS:
        manual(name, random.Random(name))  # noqa: S311
    for name in COUNTRIES:
        supplement(name, random.Random(name))  # noqa: S311
    for index in range(1, len(BULLETINS) + 1):
        bulletin(index, random.Random(index))  # noqa: S311
